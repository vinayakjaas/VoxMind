"""
Chordy - SQLAlchemy Database Models
SQLite-compatible (works with both SQLite and PostgreSQL).
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    LargeBinary,
    JSON,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from db.session import Base


def _new_uuid() -> str:
    """Generate UUID as string (compatible with both SQLite and PostgreSQL)."""
    return str(uuid.uuid4())


class Conversation(Base):
    """A single uploaded audio conversation."""
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    title = Column(String(512), nullable=True)
    audio_file_path = Column(Text, nullable=False)
    audio_file_name = Column(String(512), nullable=False)
    duration = Column(Float, nullable=True)
    language = Column(String(10), default="en")
    speakers_count = Column(Integer, default=0)
    status = Column(String(50), default="uploaded")
    # Status values: uploaded | transcribing | analyzing | completed | failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    segments = relationship(
        "Segment", back_populates="conversation", cascade="all, delete-orphan"
    )
    analysis = relationship(
        "AnalysisResult",
        back_populates="conversation",
        cascade="all, delete-orphan",
        uselist=False,
    )

    def __repr__(self):
        return f"<Conversation id={self.id} title={self.title!r} status={self.status}>"


class Speaker(Base):
    """A recognized speaker with stored voice fingerprint."""
    __tablename__ = "speakers"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    name = Column(String(255), nullable=False, default="Unknown")
    embedding_centroid = Column(LargeBinary, nullable=True)  # FAISS embedding bytes
    conversations_count = Column(Integer, default=0)
    total_speaking_time = Column(Float, default=0.0)
    first_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_seen = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    segments = relationship("Segment", back_populates="speaker")

    def __repr__(self):
        return f"<Speaker id={self.id} name={self.name!r}>"


class Segment(Base):
    """A single transcript segment with speaker info."""
    __tablename__ = "segments"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    conversation_id = Column(
        String(36),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_id = Column(
        String(36),
        ForeignKey("speakers.id", ondelete="SET NULL"),
        nullable=True,
    )
    speaker_label = Column(String(100), nullable=True)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    text = Column(Text, nullable=False)
    confidence = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    conversation = relationship("Conversation", back_populates="segments")
    speaker = relationship("Speaker", back_populates="segments")

    def __repr__(self):
        return f"<Segment id={self.id} speaker={self.speaker_label!r} text={self.text[:40]!r}>"


class AnalysisResult(Base):
    """LLM-generated analysis of a conversation."""
    __tablename__ = "analysis_results"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    conversation_id = Column(
        String(36),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    summary = Column(Text, nullable=True)
    topics = Column(JSON, nullable=True)         # list[str]
    intents = Column(JSON, nullable=True)        # list[dict]
    emotions = Column(JSON, nullable=True)       # list[dict]
    pain_points = Column(JSON, nullable=True)    # list[dict]
    action_items = Column(JSON, nullable=True)   # list[dict]
    speaker_stats = Column(JSON, nullable=True)  # list[dict]
    model_used = Column(String(100), nullable=True)
    processing_time_sec = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    conversation = relationship("Conversation", back_populates="analysis")

    def __repr__(self):
        return f"<AnalysisResult id={self.id} conversation_id={self.conversation_id}>"
