"""
Chordy - Audio Utility Service
Handles audio file validation, conversion, preprocessing, and chunking.
"""

import os
import logging
import tempfile
import subprocess
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AudioUtils:
    """Audio file preprocessing and utility functions."""

    SUPPORTED_FORMATS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac", ".aac", ".wma"}

    @staticmethod
    def validate_file(file_path: str) -> bool:
        """Check if the audio file exists and has a supported extension."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {file_path}")
        if path.suffix.lower() not in AudioUtils.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported audio format: {path.suffix}. "
                f"Supported: {AudioUtils.SUPPORTED_FORMATS}"
            )
        file_size = path.stat().st_size
        if file_size > settings.max_upload_size_bytes:
            raise ValueError(
                f"File too large: {file_size / (1024*1024):.1f}MB. "
                f"Max: {settings.max_upload_size_mb}MB"
            )
        return True

    @staticmethod
    def convert_to_wav(
        input_path: str,
        output_path: Optional[str] = None,
        sample_rate: int = 16000,
        mono: bool = True,
    ) -> str:
        """
        Convert any audio file to WAV format (16kHz, mono) using ffmpeg.
        Returns the path to the converted WAV file.
        """
        if output_path is None:
            output_path = tempfile.mktemp(suffix=".wav")

        channels = "1" if mono else "2"

        cmd = [
            "ffmpeg", "-y",
            "-i", input_path,
            "-ar", str(sample_rate),
            "-ac", channels,
            "-sample_fmt", "s16",
            output_path,
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )
            if result.returncode != 0:
                logger.error(f"ffmpeg error: {result.stderr}")
                raise RuntimeError(f"Audio conversion failed: {result.stderr[:500]}")

            logger.info(f"Converted audio to WAV: {output_path}")
            return output_path

        except subprocess.TimeoutExpired:
            raise RuntimeError("Audio conversion timed out (>5 minutes)")
        except FileNotFoundError:
            raise RuntimeError(
                "ffmpeg not found. Install it: brew install ffmpeg"
            )

    @staticmethod
    def load_audio(file_path: str, sample_rate: int = 16000) -> tuple[np.ndarray, int]:
        """
        Load an audio file as a numpy array.
        Converts to WAV if necessary.
        Returns (audio_data, sample_rate).
        """
        path = Path(file_path)

        # If not WAV, convert first
        if path.suffix.lower() != ".wav":
            wav_path = AudioUtils.convert_to_wav(file_path, sample_rate=sample_rate)
        else:
            wav_path = file_path

        try:
            audio_data, sr = sf.read(wav_path)

            # Convert to mono if stereo
            if len(audio_data.shape) > 1:
                audio_data = np.mean(audio_data, axis=1)

            # Normalize to float32 in [-1, 1]
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32)

            max_val = np.max(np.abs(audio_data))
            if max_val > 0:
                audio_data = audio_data / max_val

            logger.info(
                f"Loaded audio: {len(audio_data)/sr:.1f}s, "
                f"sample_rate={sr}, shape={audio_data.shape}"
            )
            return audio_data, sr

        finally:
            # Clean up temporary WAV file
            if path.suffix.lower() != ".wav" and os.path.exists(wav_path):
                os.remove(wav_path)

    @staticmethod
    def get_duration(file_path: str) -> float:
        """Get audio file duration in seconds using ffprobe."""
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            file_path,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return float(result.stdout.strip())
        except (subprocess.TimeoutExpired, ValueError, FileNotFoundError):
            # Fallback: load audio and calculate
            try:
                audio_data, sr = sf.read(file_path)
                return len(audio_data) / sr
            except Exception:
                return 0.0

    @staticmethod
    def chunk_audio(
        audio_data: np.ndarray,
        sample_rate: int,
        chunk_duration: float = 5.0,
        overlap: float = 0.5,
    ) -> list[dict]:
        """
        Split audio into overlapping chunks.
        Returns list of dicts with 'audio', 'start', 'end' keys.
        """
        chunk_samples = int(chunk_duration * sample_rate)
        overlap_samples = int(overlap * sample_rate)
        step_samples = chunk_samples - overlap_samples

        chunks = []
        total_samples = len(audio_data)

        for start_sample in range(0, total_samples, step_samples):
            end_sample = min(start_sample + chunk_samples, total_samples)
            chunk_data = audio_data[start_sample:end_sample]

            # Skip very short chunks (< 1 second)
            if len(chunk_data) < sample_rate:
                continue

            chunks.append({
                "audio": chunk_data,
                "start": start_sample / sample_rate,
                "end": end_sample / sample_rate,
            })

        logger.info(
            f"Split audio into {len(chunks)} chunks "
            f"({chunk_duration}s each, {overlap}s overlap)"
        )
        return chunks

    @staticmethod
    def save_upload(file_content: bytes, filename: str) -> str:
        """
        Save uploaded audio file to the uploads directory.
        Returns the saved file path.
        """
        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)

        # Sanitize filename and make unique
        safe_name = "".join(
            c for c in filename if c.isalnum() or c in "._- "
        ).strip()
        if not safe_name:
            safe_name = "audio_upload"

        # Add timestamp to prevent overwrites
        import time
        timestamp = int(time.time())
        name, ext = os.path.splitext(safe_name)
        unique_name = f"{name}_{timestamp}{ext}"

        file_path = upload_dir / unique_name
        with open(file_path, "wb") as f:
            f.write(file_content)

        logger.info(f"Saved upload: {file_path} ({len(file_content)} bytes)")
        return str(file_path)
