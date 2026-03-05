"""
Chordy - ASR (Automatic Speech Recognition) Service
Transcribes audio using faster-whisper.
"""

import logging
import time
from typing import Optional

from faster_whisper import WhisperModel

from config import get_settings
from models.schemas import TranscriptSegment, TranscriptionResult

logger = logging.getLogger(__name__)
settings = get_settings()


class ASRService:
    """Speech-to-text transcription using faster-whisper."""

    _instance: Optional["ASRService"] = None
    _model: Optional[WhisperModel] = None

    def __new__(cls):
        """Singleton pattern — load model only once."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _load_model(self) -> WhisperModel:
        """Load the Whisper model (lazy initialization)."""
        if self._model is None:
            logger.info(
                f"Loading Whisper model: {settings.whisper_model_size} "
                f"(device={settings.whisper_device}, "
                f"compute_type={settings.whisper_compute_type})"
            )
            start = time.time()

            self._model = WhisperModel(
                settings.whisper_model_size,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            )

            elapsed = time.time() - start
            logger.info(f"Whisper model loaded in {elapsed:.1f}s")

        return self._model

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        beam_size: Optional[int] = None,
        word_timestamps: bool = False,
    ) -> TranscriptionResult:
        """
        Transcribe an audio file.

        Args:
            audio_path: Path to the audio file (any format supported by ffmpeg).
            language: Language code (e.g., 'en'). None for auto-detection.
            beam_size: Beam size for decoding. Higher = more accurate but slower.
            word_timestamps: Whether to include word-level timestamps.

        Returns:
            TranscriptionResult with segments and metadata.
        """
        model = self._load_model()
        lang = language or settings.whisper_language
        beam = beam_size or settings.whisper_beam_size

        logger.info(f"Transcribing: {audio_path} (language={lang}, beam_size={beam})")
        start_time = time.time()

        segments_gen, info = model.transcribe(
            audio_path,
            language=lang if lang != "auto" else None,
            beam_size=beam,
            word_timestamps=word_timestamps,
            vad_filter=True,  # Voice Activity Detection — skips silence
            vad_parameters=dict(
                min_silence_duration_ms=500,
                speech_pad_ms=200,
            ),
        )

        # Collect all segments
        transcript_segments = []
        for segment in segments_gen:
            transcript_segments.append(
                TranscriptSegment(
                    start=round(segment.start, 2),
                    end=round(segment.end, 2),
                    text=segment.text.strip(),
                    confidence=round(segment.avg_logprob, 4) if segment.avg_logprob else None,
                )
            )

        elapsed = time.time() - start_time
        detected_lang = info.language if info else lang
        duration = info.duration if info else 0.0

        logger.info(
            f"Transcription complete: {len(transcript_segments)} segments, "
            f"{duration:.1f}s audio, {elapsed:.1f}s processing, "
            f"language={detected_lang}"
        )

        return TranscriptionResult(
            language=detected_lang,
            duration=round(duration, 2),
            segments=transcript_segments,
        )

    def transcribe_chunks(
        self,
        audio_path: str,
        chunk_length_sec: int = 600,
        language: Optional[str] = None,
    ) -> TranscriptionResult:
        """
        Transcribe long audio by processing in chunks.
        Automatically splits audio longer than chunk_length_sec.

        For most files (< 10 min), this just calls transcribe() directly.
        """
        from services.audio_utils import AudioUtils

        duration = AudioUtils.get_duration(audio_path)

        if duration <= chunk_length_sec:
            return self.transcribe(audio_path, language=language)

        # For very long audio, process in chunks
        logger.info(
            f"Long audio detected ({duration:.0f}s). "
            f"Processing in {chunk_length_sec}s chunks."
        )

        audio_data, sr = AudioUtils.load_audio(audio_path)
        chunks = AudioUtils.chunk_audio(
            audio_data, sr,
            chunk_duration=float(chunk_length_sec),
            overlap=2.0,  # 2s overlap for long chunks
        )

        all_segments = []
        for i, chunk in enumerate(chunks):
            logger.info(f"Processing chunk {i+1}/{len(chunks)}...")

            # Save chunk to temp file
            import tempfile
            import soundfile as sf_write

            chunk_path = tempfile.mktemp(suffix=".wav")
            sf_write.write(chunk_path, chunk["audio"], sr)

            try:
                result = self.transcribe(chunk_path, language=language)

                # Offset timestamps by chunk start time
                for seg in result.segments:
                    all_segments.append(
                        TranscriptSegment(
                            start=round(seg.start + chunk["start"], 2),
                            end=round(seg.end + chunk["start"], 2),
                            text=seg.text,
                            confidence=seg.confidence,
                        )
                    )
            finally:
                import os
                if os.path.exists(chunk_path):
                    os.remove(chunk_path)

        # Deduplicate overlapping segments
        all_segments = self._deduplicate_segments(all_segments)

        return TranscriptionResult(
            language=language or "en",
            duration=round(duration, 2),
            segments=all_segments,
        )

    @staticmethod
    def _deduplicate_segments(
        segments: list[TranscriptSegment],
    ) -> list[TranscriptSegment]:
        """Remove duplicate segments from overlapping chunks."""
        if not segments:
            return segments

        # Sort by start time
        sorted_segs = sorted(segments, key=lambda s: s.start)
        deduped = [sorted_segs[0]]

        for seg in sorted_segs[1:]:
            last = deduped[-1]
            # If this segment overlaps significantly with the last one, skip it
            overlap = max(0, last.end - seg.start)
            seg_duration = seg.end - seg.start
            if seg_duration > 0 and overlap / seg_duration > 0.5:
                continue
            deduped.append(seg)

        return deduped

    @property
    def is_loaded(self) -> bool:
        """Check if the model is loaded."""
        return self._model is not None


# Singleton instance
asr_service = ASRService()
