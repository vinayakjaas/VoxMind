"""
Chordy - Application Configuration
Centralized settings management using Pydantic.
"""

import os
from pathlib import Path
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- Server ---
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    app_env: str = Field(default="development")
    debug: bool = Field(default=True)

    # --- Database ---
    database_url: str = Field(
        default="postgresql+asyncpg://chordy:chordy_password@localhost:5432/chordy_db"
    )
    database_sync_url: str = Field(
        default="postgresql://chordy:chordy_password@localhost:5432/chordy_db"
    )

    # --- Ollama ---
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="mistral:7b-instruct-q4_K_M")
    ollama_temperature: float = Field(default=0.1)
    ollama_timeout: int = Field(default=120)

    # --- Whisper ---
    whisper_model_size: str = Field(default="medium")
    whisper_device: str = Field(default="cpu")
    whisper_compute_type: str = Field(default="int8")
    whisper_language: str = Field(default="en")
    whisper_beam_size: int = Field(default=5)

    # --- Speaker ID ---
    speaker_embedding_model: str = Field(
        default="speechbrain/spkrec-ecapa-voxceleb"
    )
    speaker_similarity_threshold: float = Field(default=0.75)
    speaker_chunk_duration: float = Field(default=5.0)
    speaker_sample_rate: int = Field(default=16000)
    max_speakers: int = Field(default=10)

    # --- FAISS ---
    faiss_index_path: str = Field(default="./embeddings/speaker_index.faiss")
    faiss_metadata_path: str = Field(default="./embeddings/speaker_metadata.pkl")
    faiss_embedding_dim: int = Field(default=192)

    # --- File Storage ---
    upload_dir: str = Field(default="./uploads")
    max_upload_size_mb: int = Field(default=500)
    allowed_audio_extensions: str = Field(
        default=".wav,.mp3,.m4a,.webm,.ogg,.flac,.aac,.wma"
    )

    # --- Audio Processing ---
    audio_chunk_length_sec: int = Field(default=600)  # 10 minutes
    audio_target_sample_rate: int = Field(default=16000)

    # --- Logging ---
    log_level: str = Field(default="INFO")

    @property
    def allowed_extensions_list(self) -> list[str]:
        return [ext.strip() for ext in self.allowed_audio_extensions.split(",")]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


@lru_cache
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()
