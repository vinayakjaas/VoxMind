"""
Chordy - Pydantic Schemas
Request/response models for the API.
Using str IDs for cross-DB compatibility (SQLite + PostgreSQL).
"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# ============================================================
# Segment Schemas
# ============================================================

class SegmentBase(BaseModel):
    speaker_label: Optional[str] = None
    start_time: float
    end_time: float
    text: str
    confidence: Optional[float] = None


class SegmentCreate(SegmentBase):
    conversation_id: str
    speaker_id: Optional[str] = None


class SegmentResponse(SegmentBase):
    id: str
    conversation_id: str
    speaker_id: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================
# Speaker Schemas
# ============================================================

class SpeakerBase(BaseModel):
    name: str = "Unknown"


class SpeakerCreate(SpeakerBase):
    pass


class SpeakerUpdate(BaseModel):
    name: Optional[str] = None


class SpeakerResponse(SpeakerBase):
    id: str
    conversations_count: int = 0
    total_speaking_time: float = 0.0
    first_seen: datetime
    last_seen: datetime

    model_config = {"from_attributes": True}


class SpeakerListResponse(BaseModel):
    speakers: list[SpeakerResponse]
    total: int


# ============================================================
# Conversation Schemas
# ============================================================

class ConversationBase(BaseModel):
    title: Optional[str] = None


class ConversationCreate(ConversationBase):
    audio_file_path: str
    audio_file_name: str


class ConversationUpdate(BaseModel):
    title: Optional[str] = None


class ConversationResponse(ConversationBase):
    id: str
    audio_file_name: str
    duration: Optional[float] = None
    language: Optional[str] = "en"
    speakers_count: int = 0
    status: str = "uploaded"
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailResponse(ConversationResponse):
    segments: list[SegmentResponse] = []
    analysis: Optional["AnalysisResponse"] = None


class ConversationListResponse(BaseModel):
    conversations: list[ConversationResponse]
    total: int
    page: int = 1
    page_size: int = 20


# ============================================================
# Analysis Schemas
# ============================================================

class IntentItem(BaseModel):
    speaker: Optional[str] = None
    intent: str = "unknown"
    text: str = ""
    confidence: Optional[float] = None


class EmotionItem(BaseModel):
    speaker: Optional[str] = None
    emotion: str = "neutral"
    sentiment: str = "neutral"
    confidence: Optional[float] = None


class PainPointItem(BaseModel):
    speaker: Optional[str] = None
    issue: str = ""
    severity: str = "medium"
    context: Optional[str] = None


class ActionItemResponse(BaseModel):
    assignee: Optional[str] = None
    task: str = ""
    priority: str = "medium"
    deadline: Optional[str] = None


class SpeakerStats(BaseModel):
    speaker: str
    total_speaking_time: float = 0.0
    word_count: int = 0
    dominance_ratio: float = 0.0
    segment_count: int = 0


class AnalysisResponse(BaseModel):
    id: str
    conversation_id: str
    summary: Optional[str] = None
    topics: Optional[list[str]] = None
    intents: Optional[list[Any]] = None
    emotions: Optional[list[Any]] = None
    pain_points: Optional[list[Any]] = None
    action_items: Optional[list[Any]] = None
    speaker_stats: Optional[list[Any]] = None
    model_used: Optional[str] = None
    processing_time_sec: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnalysisRequest(BaseModel):
    model: Optional[str] = None
    reanalyze: bool = False


# ============================================================
# Internal Processing Schemas (no DB mapping)
# ============================================================

class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    confidence: Optional[float] = None


class TranscriptionResult(BaseModel):
    language: str = "en"
    duration: float = 0.0
    segments: list[TranscriptSegment] = []


class SpeakerSegment(BaseModel):
    speaker_label: str
    speaker_id: Optional[str] = None
    start: float
    end: float
    text: str
    confidence: Optional[float] = None


class ProcessingResult(BaseModel):
    conversation_id: str
    transcription: TranscriptionResult
    speaker_segments: list[SpeakerSegment] = []
    speakers_detected: int = 0


# ============================================================
# Generic API Response Schemas
# ============================================================

class HealthResponse(BaseModel):
    status: str
    services: dict[str, Any]


class MessageResponse(BaseModel):
    message: str
    detail: Optional[str] = None


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None


# Resolve forward references
ConversationDetailResponse.model_rebuild()
