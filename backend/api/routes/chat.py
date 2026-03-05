"""
Chordy - Chat API Routes
RAG-based chatbot for querying conversation transcripts.
"""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.session import get_db
from models.database import Conversation, Segment
from services.rag_service import rag_service
from prompts.chat_rag import CHAT_RAG_PROMPT, CHAT_GREETING
from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter()


# ── Request / Response Schemas ──────────────────────────────────

class ChatMessage(BaseModel):
    role: str = Field(..., description="Role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="User question")
    conversation_id: Optional[str] = Field(
        None, description="Optional: scope to a specific conversation"
    )
    chat_history: list[ChatMessage] = Field(
        default_factory=list, description="Previous chat messages for context"
    )


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict] = []
    conversation_id: Optional[str] = None


class RAGStatusResponse(BaseModel):
    total_chunks: int
    indexed_conversations: int
    conversation_ids: list[str]


# ── Endpoints ───────────────────────────────────────────────────

@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Chat with your conversations",
)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Ask a question about your conversation transcripts.
    Uses RAG to find relevant segments and generates an answer via the local LLM.
    """
    # Auto-index if no data is indexed yet
    if rag_service.total_chunks == 0:
        await _index_all_conversations(db)

    # Build chat history string
    history_parts = []
    for msg in request.chat_history[-6:]:  # Keep last 6 messages for context
        role = "User" if msg.role == "user" else "Chordy"
        history_parts.append(f"{role}: {msg.content}")
    chat_history_str = "\n".join(history_parts) if history_parts else "No previous messages."

    # Retrieve relevant context from RAG
    context = rag_service.build_rag_context(
        query=request.message,
        top_k=5,
        conversation_id=request.conversation_id,
    )

    # Get source chunks for the response
    sources = rag_service.search(
        query=request.message,
        top_k=3,
        conversation_id=request.conversation_id,
    )

    # Format the prompt
    prompt = CHAT_RAG_PROMPT.format(
        context=context,
        question=request.message,
        chat_history=chat_history_str,
    )

    # Call LLM via Ollama
    try:
        from langchain_community.llms import Ollama

        llm = Ollama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0.3,  # Slightly creative but mostly factual
            timeout=settings.ollama_timeout,
        )

        answer = llm.invoke(prompt)
        answer = answer.strip()

    except Exception as e:
        logger.error(f"LLM inference failed: {e}")
        # Provide a fallback response based on retrieved sources
        if sources:
            answer = _build_fallback_answer(request.message, sources)
        else:
            raise HTTPException(
                status_code=503,
                detail=f"LLM service unavailable and no fallback possible: {str(e)}",
            )

    # Build source references
    source_refs = []
    for s in sources:
        source_refs.append({
            "conversation_id": s["conversation_id"],
            "conversation_title": s["conversation_title"],
            "speaker": s["speaker"],
            "text_preview": s["text"][:150] + "..." if len(s["text"]) > 150 else s["text"],
            "start_time": s["start_time"],
            "end_time": s["end_time"],
            "similarity": round(s["similarity"], 3),
        })

    return ChatResponse(
        answer=answer,
        sources=source_refs,
        conversation_id=request.conversation_id,
    )


@router.get(
    "/chat/greeting",
    summary="Get chatbot greeting message",
)
async def chat_greeting():
    """Return the chatbot's greeting message."""
    return {"greeting": CHAT_GREETING}


@router.post(
    "/chat/index",
    response_model=RAGStatusResponse,
    summary="Re-index all conversations for RAG",
)
async def reindex_conversations(
    db: AsyncSession = Depends(get_db),
):
    """Re-index all completed conversations into the RAG vector store."""
    rag_service.clear()
    await _index_all_conversations(db)

    return RAGStatusResponse(
        total_chunks=rag_service.total_chunks,
        indexed_conversations=len(rag_service.indexed_conversations),
        conversation_ids=rag_service.indexed_conversations,
    )


@router.post(
    "/chat/index/{conversation_id}",
    response_model=RAGStatusResponse,
    summary="Index a specific conversation for RAG",
)
async def index_single_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Index or re-index a specific conversation into the RAG store."""
    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.segments))
        .where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation.segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments")

    segments = [
        {
            "speaker_label": s.speaker_label,
            "text": s.text,
            "start_time": s.start_time,
            "end_time": s.end_time,
        }
        for s in sorted(conversation.segments, key=lambda x: x.start_time)
    ]

    rag_service.index_conversation(
        conversation_id=str(conversation.id),
        segments=segments,
        conversation_title=conversation.title or conversation.audio_file_name,
    )

    return RAGStatusResponse(
        total_chunks=rag_service.total_chunks,
        indexed_conversations=len(rag_service.indexed_conversations),
        conversation_ids=rag_service.indexed_conversations,
    )


@router.get(
    "/chat/status",
    response_model=RAGStatusResponse,
    summary="Get RAG index status",
)
async def rag_status():
    """Return the current state of the RAG vector store."""
    return RAGStatusResponse(
        total_chunks=rag_service.total_chunks,
        indexed_conversations=len(rag_service.indexed_conversations),
        conversation_ids=rag_service.indexed_conversations,
    )


# ── Helpers ─────────────────────────────────────────────────────

async def _index_all_conversations(db: AsyncSession):
    """Index all completed conversations into the RAG store."""
    result = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.segments))
        .where(Conversation.status == "completed")
    )
    conversations = result.scalars().all()

    for conv in conversations:
        if conv.segments:
            segments = [
                {
                    "speaker_label": s.speaker_label,
                    "text": s.text,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                }
                for s in sorted(conv.segments, key=lambda x: x.start_time)
            ]

            rag_service.index_conversation(
                conversation_id=str(conv.id),
                segments=segments,
                conversation_title=conv.title or conv.audio_file_name,
            )

    logger.info(
        f"RAG auto-index complete: {len(conversations)} conversations, "
        f"{rag_service.total_chunks} total chunks"
    )


def _build_fallback_answer(question: str, sources: list[dict]) -> str:
    """Build a simple fallback answer when LLM is unavailable."""
    parts = [
        "⚠️ *LLM is currently unavailable, but I found relevant transcript excerpts:*\n"
    ]
    for i, s in enumerate(sources[:3], 1):
        title = s.get("conversation_title", "Unknown")
        parts.append(
            f"**Source {i}** (from \"{title}\"):\n"
            f"> {s['speaker']}: {s['text'][:200]}\n"
        )
    parts.append("\n*Start Ollama (`ollama serve`) for full AI-powered answers.*")
    return "\n".join(parts)
