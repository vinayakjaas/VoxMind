"""
Chordy - Analysis API Routes
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.session import get_db
from models.database import Conversation, Segment, AnalysisResult
from models.schemas import (
    AnalysisResponse,
    AnalysisRequest,
    MessageResponse,
    SpeakerSegment,
)
from services.llm_service import llm_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/conversations/{conversation_id}/analysis",
    response_model=AnalysisResponse,
    summary="Get conversation analysis",
)
async def get_analysis(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the LLM analysis results for a conversation."""

    result = await db.execute(
        select(AnalysisResult).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    analysis = result.scalar_one_or_none()

    if not analysis:
        raise HTTPException(
            status_code=404,
            detail="Analysis not found. The conversation may still be processing.",
        )

    return AnalysisResponse.model_validate(analysis)


@router.post(
    "/conversations/{conversation_id}/analyze",
    response_model=MessageResponse,
    summary="Run or re-run analysis",
)
async def run_analysis(
    conversation_id: str,
    request: AnalysisRequest = AnalysisRequest(),
    background_tasks: BackgroundTasks = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Run LLM analysis on a conversation.
    If analysis exists, use reanalyze=true to force re-run.
    """
    # Check conversation exists
    conv_result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.segments))
        .where(Conversation.id == conversation_id)
    )
    conversation = conv_result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if conversation.status not in ("completed", "failed"):
        raise HTTPException(
            status_code=400,
            detail=f"Conversation is still {conversation.status}. Wait for transcription to complete.",
        )

    if not conversation.segments:
        raise HTTPException(
            status_code=400,
            detail="No transcript segments found. Transcription may have failed.",
        )

    # Check existing analysis
    existing = await db.execute(
        select(AnalysisResult).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    existing_analysis = existing.scalar_one_or_none()

    if existing_analysis and not request.reanalyze:
        raise HTTPException(
            status_code=409,
            detail="Analysis already exists. Set reanalyze=true to re-run.",
        )

    # Delete existing analysis if re-running
    if existing_analysis:
        await db.execute(
            delete(AnalysisResult).where(
                AnalysisResult.conversation_id == conversation_id
            )
        )
        await db.commit()

    # Prepare speaker segments
    speaker_segments = [
        SpeakerSegment(
            speaker_label=s.speaker_label or "Unknown",
            start=s.start_time,
            end=s.end_time,
            text=s.text,
            confidence=s.confidence,
        )
        for s in sorted(conversation.segments, key=lambda x: x.start_time)
    ]

    # Run analysis (synchronously for now)
    try:
        model = request.model
        analysis_result = llm_service.full_analysis(speaker_segments, model=model)

        # Store results
        analysis_record = AnalysisResult(
            conversation_id=conversation_id,
            summary=analysis_result.get("summary"),
            topics=analysis_result.get("topics"),
            intents=analysis_result.get("intents"),
            emotions=analysis_result.get("emotions"),
            pain_points=analysis_result.get("pain_points"),
            action_items=analysis_result.get("action_items"),
            speaker_stats=analysis_result.get("speaker_stats"),
            model_used=analysis_result.get("model_used"),
            processing_time_sec=analysis_result.get("processing_time_sec"),
        )
        db.add(analysis_record)

        # Update status
        conversation.status = "completed"
        await db.commit()

        return MessageResponse(
            message="Analysis complete",
            detail=f"Processed with {analysis_result.get('model_used', 'unknown')} in {analysis_result.get('processing_time_sec', 0):.1f}s",
        )

    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.get(
    "/conversations/{conversation_id}/summary",
    summary="Get just the conversation summary",
)
async def get_summary(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get only the conversation summary."""

    result = await db.execute(
        select(AnalysisResult.summary).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    row = result.first()

    if not row or not row[0]:
        raise HTTPException(status_code=404, detail="Summary not found")

    return {"conversation_id": str(conversation_id), "summary": row[0]}


@router.get(
    "/conversations/{conversation_id}/topics",
    summary="Get conversation topics",
)
async def get_topics(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get only the extracted topics."""

    result = await db.execute(
        select(AnalysisResult.topics).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Topics not found")

    return {"conversation_id": str(conversation_id), "topics": row[0] or []}


@router.get(
    "/conversations/{conversation_id}/pain-points",
    summary="Get conversation pain points",
)
async def get_pain_points(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get only the extracted pain points."""

    result = await db.execute(
        select(AnalysisResult.pain_points).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Pain points not found")

    return {"conversation_id": str(conversation_id), "pain_points": row[0] or []}


@router.get(
    "/conversations/{conversation_id}/action-items",
    summary="Get conversation action items",
)
async def get_action_items(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get only the extracted action items."""

    result = await db.execute(
        select(AnalysisResult.action_items).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Action items not found")

    return {"conversation_id": str(conversation_id), "action_items": row[0] or []}


@router.get(
    "/conversations/{conversation_id}/speaker-stats",
    summary="Get speaker statistics",
)
async def get_speaker_stats(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get speaker statistics (talk time, word count, dominance ratio)."""

    result = await db.execute(
        select(AnalysisResult.speaker_stats).where(
            AnalysisResult.conversation_id == conversation_id
        )
    )
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Speaker stats not found")

    return {"conversation_id": str(conversation_id), "speaker_stats": row[0] or []}
