"""
Chordy - Speaker Management API Routes
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.session import get_db
from models.database import Speaker, Segment, Conversation
from models.schemas import (
    SpeakerResponse,
    SpeakerListResponse,
    SpeakerUpdate,
    MessageResponse,
)
from services.embedding_service import embedding_store

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/speakers",
    response_model=SpeakerListResponse,
    summary="List all known speakers",
)
async def list_speakers(
    db: AsyncSession = Depends(get_db),
):
    """List all registered speakers from the voice fingerprint database."""

    result = await db.execute(
        select(Speaker).order_by(Speaker.last_seen.desc())
    )
    speakers = result.scalars().all()

    return SpeakerListResponse(
        speakers=[SpeakerResponse.model_validate(s) for s in speakers],
        total=len(speakers),
    )


@router.get(
    "/speakers/embeddings",
    summary="List speakers from the embedding store (FAISS)",
)
async def list_embedding_speakers():
    """List all speakers stored in the FAISS embedding index."""
    speakers = embedding_store.get_all_speakers()
    return {
        "total": embedding_store.get_speaker_count(),
        "speakers": speakers,
    }


@router.get(
    "/speakers/{speaker_id}",
    response_model=SpeakerResponse,
    summary="Get speaker details",
)
async def get_speaker(
    speaker_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get details for a specific speaker."""

    result = await db.execute(
        select(Speaker).where(Speaker.id == speaker_id)
    )
    speaker = result.scalar_one_or_none()

    if not speaker:
        raise HTTPException(status_code=404, detail="Speaker not found")

    return SpeakerResponse.model_validate(speaker)


@router.patch(
    "/speakers/{speaker_id}",
    response_model=SpeakerResponse,
    summary="Update speaker name",
)
async def update_speaker(
    speaker_id: str,
    data: SpeakerUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update speaker metadata (e.g., assign a real name)."""

    result = await db.execute(
        select(Speaker).where(Speaker.id == speaker_id)
    )
    speaker = result.scalar_one_or_none()

    if not speaker:
        raise HTTPException(status_code=404, detail="Speaker not found")

    if data.name is not None:
        speaker.name = data.name

    await db.commit()
    await db.refresh(speaker)

    return SpeakerResponse.model_validate(speaker)


@router.get(
    "/speakers/{speaker_id}/conversations",
    summary="Get conversations for a speaker",
)
async def get_speaker_conversations(
    speaker_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get all conversations where this speaker participated."""

    # Find conversations through segments
    result = await db.execute(
        select(Segment.conversation_id)
        .where(Segment.speaker_id == speaker_id)
        .distinct()
    )
    conversation_ids = [row[0] for row in result.all()]

    if not conversation_ids:
        return {"speaker_id": str(speaker_id), "conversations": [], "total": 0}

    result = await db.execute(
        select(Conversation)
        .where(Conversation.id.in_(conversation_ids))
        .order_by(Conversation.created_at.desc())
    )
    conversations = result.scalars().all()

    return {
        "speaker_id": str(speaker_id),
        "conversations": [
            {
                "id": str(c.id),
                "title": c.title,
                "duration": c.duration,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in conversations
        ],
        "total": len(conversations),
    }


@router.delete(
    "/speakers/{speaker_id}",
    response_model=MessageResponse,
    summary="Delete a speaker",
)
async def delete_speaker(
    speaker_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a speaker profile (segments remain but lose speaker association)."""

    result = await db.execute(
        select(Speaker).where(Speaker.id == speaker_id)
    )
    speaker = result.scalar_one_or_none()

    if not speaker:
        raise HTTPException(status_code=404, detail="Speaker not found")

    await db.delete(speaker)
    await db.commit()

    return MessageResponse(
        message="Speaker deleted",
        detail=f"Speaker '{speaker.name}' has been removed.",
    )


@router.post(
    "/speakers/clear-embeddings",
    response_model=MessageResponse,
    summary="Clear all speaker embeddings from FAISS",
)
async def clear_embeddings():
    """Clear all speaker embeddings from the FAISS index."""
    embedding_store.clear()
    return MessageResponse(
        message="Embeddings cleared",
        detail="All speaker embeddings have been removed from the vector store.",
    )
