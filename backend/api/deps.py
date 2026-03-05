"""
Chordy - API Dependencies
FastAPI dependency injection utilities.
"""

from config import get_settings, Settings
from services.asr_service import asr_service, ASRService
from services.speaker_id_service import speaker_id_service, SpeakerIDService
from services.llm_service import llm_service, LLMService
from services.embedding_service import embedding_store, EmbeddingStore


def get_asr_service() -> ASRService:
    """Dependency: ASR service singleton."""
    return asr_service


def get_speaker_id_service() -> SpeakerIDService:
    """Dependency: Speaker ID service singleton."""
    return speaker_id_service


def get_llm_service() -> LLMService:
    """Dependency: LLM service singleton."""
    return llm_service


def get_embedding_store() -> EmbeddingStore:
    """Dependency: Embedding store singleton."""
    return embedding_store


def get_config() -> Settings:
    """Dependency: Application settings."""
    return get_settings()
