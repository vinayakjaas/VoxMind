"""
Chordy - Conversation CRUD API Routes
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.session import get_db
from models.database import Conversation, Segment, AnalysisResult
from models.schemas import (
    ConversationResponse,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationUpdate,
    SegmentResponse,
    AnalysisResponse,
    MessageResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    summary="List all conversations",
)
async def list_conversations(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status"),
    search: Optional[str] = Query(None, description="Search in titles"),
    db: AsyncSession = Depends(get_db),
):
    """List all conversations with pagination and filtering."""

    # Build query
    query = select(Conversation).order_by(Conversation.created_at.desc())

    if status:
        query = query.where(Conversation.status == status)
    if search:
        query = query.where(Conversation.title.ilike(f"%{search}%"))

    # Count total
    count_query = select(func.count()).select_from(Conversation)
    if status:
        count_query = count_query.where(Conversation.status == status)
    if search:
        count_query = count_query.where(Conversation.title.ilike(f"%{search}%"))
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Paginate
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    result = await db.execute(query)
    conversations = result.scalars().all()

    return ConversationListResponse(
        conversations=[ConversationResponse.model_validate(c) for c in conversations],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get conversation detail with segments and analysis",
)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get full conversation details including transcript segments and analysis."""

    result = await db.execute(
        select(Conversation)
        .options(
            selectinload(Conversation.segments),
            selectinload(Conversation.analysis),
        )
        .where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Build response
    response = ConversationDetailResponse(
        id=conversation.id,
        title=conversation.title,
        audio_file_name=conversation.audio_file_name,
        duration=conversation.duration,
        language=conversation.language,
        speakers_count=conversation.speakers_count,
        status=conversation.status,
        error_message=conversation.error_message,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        segments=[
            SegmentResponse(
                id=s.id,
                conversation_id=s.conversation_id,
                speaker_id=s.speaker_id,
                speaker_label=s.speaker_label,
                start_time=s.start_time,
                end_time=s.end_time,
                text=s.text,
                confidence=s.confidence,
                created_at=s.created_at,
            )
            for s in sorted(conversation.segments, key=lambda x: x.start_time)
        ],
        analysis=AnalysisResponse(
            id=conversation.analysis.id,
            conversation_id=conversation.analysis.conversation_id,
            summary=conversation.analysis.summary,
            topics=conversation.analysis.topics,
            intents=conversation.analysis.intents,
            emotions=conversation.analysis.emotions,
            pain_points=conversation.analysis.pain_points,
            action_items=conversation.analysis.action_items,
            speaker_stats=conversation.analysis.speaker_stats,
            model_used=conversation.analysis.model_used,
            processing_time_sec=conversation.analysis.processing_time_sec,
            created_at=conversation.analysis.created_at,
            updated_at=conversation.analysis.updated_at,
        ) if conversation.analysis else None,
    )

    return response


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Update conversation title",
)
async def update_conversation(
    conversation_id: str,
    data: ConversationUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update conversation metadata (e.g., title)."""

    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if data.title is not None:
        conversation.title = data.title

    await db.commit()
    await db.refresh(conversation)

    return ConversationResponse.model_validate(conversation)


@router.delete(
    "/conversations/{conversation_id}",
    response_model=MessageResponse,
    summary="Delete a conversation",
)
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a conversation and all associated data (segments, analysis, audio file)."""

    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Delete audio file
    if conversation.audio_file_path and os.path.exists(conversation.audio_file_path):
        try:
            os.remove(conversation.audio_file_path)
            logger.info(f"Deleted audio file: {conversation.audio_file_path}")
        except Exception as e:
            logger.warning(f"Failed to delete audio file: {e}")

    # Delete conversation (cascades to segments and analysis)
    await db.delete(conversation)
    await db.commit()

    return MessageResponse(
        message="Conversation deleted",
        detail=f"Conversation {conversation_id} and all associated data have been removed.",
    )


@router.get(
    "/conversations/{conversation_id}/transcript",
    summary="Get formatted transcript",
)
async def get_transcript(
    conversation_id: str,
    format: str = Query("json", description="Output format: json, text, srt"),
    db: AsyncSession = Depends(get_db),
):
    """Get conversation transcript in various formats."""

    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.segments))
        .where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    segments = sorted(conversation.segments, key=lambda x: x.start_time)

    if format == "text":
        lines = []
        for s in segments:
            lines.append(f"[{s.start_time:.1f}s - {s.end_time:.1f}s] {s.speaker_label}: {s.text}")
        return {"format": "text", "transcript": "\n".join(lines)}

    elif format == "srt":
        srt_lines = []
        for i, s in enumerate(segments, 1):
            start_ts = _seconds_to_srt_timestamp(s.start_time)
            end_ts = _seconds_to_srt_timestamp(s.end_time)
            srt_lines.append(f"{i}")
            srt_lines.append(f"{start_ts} --> {end_ts}")
            srt_lines.append(f"{s.speaker_label}: {s.text}")
            srt_lines.append("")
        return {"format": "srt", "transcript": "\n".join(srt_lines)}

    else:  # json
        return {
            "format": "json",
            "conversation_id": str(conversation_id),
            "segments": [
                {
                    "speaker": s.speaker_label,
                    "start": s.start_time,
                    "end": s.end_time,
                    "text": s.text,
                }
                for s in segments
            ],
        }


def _seconds_to_srt_timestamp(seconds: float) -> str:
    """Convert seconds to SRT timestamp format: HH:MM:SS,mmm"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
