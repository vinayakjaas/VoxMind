"""
Chordy - Pipeline Orchestrator
Coordinates the full audio processing pipeline:
  Audio → Transcription → (Speaker ID — disabled) → LLM Analysis → Storage
"""

import logging
import time
from typing import Optional

from config import get_settings
from models.schemas import (
    SpeakerSegment,
    TranscriptionResult,
)
from services.asr_service import asr_service
from services.audio_utils import AudioUtils
from services.llm_service import llm_service

logger = logging.getLogger(__name__)
settings = get_settings()


class Pipeline:
    """
    Full audio processing pipeline orchestrator.

    Steps:
    1. Validate & preprocess audio
    2. Transcribe with Whisper
    3. Extract speaker embeddings & cluster
    4. Match speakers against known voices
    5. Run LLM conversation analysis
    6. Return structured results
    """

    @staticmethod
    def run_transcription(audio_path: str, language: Optional[str] = None) -> TranscriptionResult:
        """
        Step 1-2: Validate audio and run transcription.
        """
        logger.info(f"Pipeline: Starting transcription for {audio_path}")
        start = time.time()

        # Validate audio file
        AudioUtils.validate_file(audio_path)

        # Transcribe
        result = asr_service.transcribe_chunks(
            audio_path,
            chunk_length_sec=settings.audio_chunk_length_sec,
            language=language,
        )

        elapsed = time.time() - start
        logger.info(
            f"Pipeline: Transcription complete — "
            f"{len(result.segments)} segments, {result.duration:.1f}s audio, "
            f"{elapsed:.1f}s processing"
        )
        return result

    @staticmethod
    def run_speaker_identification(
        audio_path: str,
        transcription: TranscriptionResult,
        num_speakers: Optional[int] = None,
    ) -> list[SpeakerSegment]:
        """
        Speaker identification is currently disabled (torchaudio incompatibility).
        Returns all segments labelled as Speaker_1 without loading any ML model.
        """
        logger.info("Pipeline: Speaker ID disabled — assigning default labels")
        return [
            SpeakerSegment(
                speaker_label="Speaker_1",
                start=seg.start,
                end=seg.end,
                text=seg.text,
                confidence=seg.confidence,
            )
            for seg in transcription.segments
        ]

    @staticmethod
    def run_analysis(
        speaker_segments: list[SpeakerSegment],
        model: Optional[str] = None,
    ) -> dict:
        """
        Step 5: Run LLM conversation analysis.
        """
        logger.info("Pipeline: Starting LLM analysis")
        start = time.time()

        results = llm_service.full_analysis(speaker_segments, model=model)

        elapsed = time.time() - start
        logger.info(f"Pipeline: LLM analysis complete in {elapsed:.1f}s")
        return results

    @staticmethod
    def run_full_pipeline(
        audio_path: str,
        language: Optional[str] = None,
        num_speakers: Optional[int] = None,
        model: Optional[str] = None,
        skip_speaker_id: bool = True,  # disabled — torchaudio incompatibility
        skip_analysis: bool = False,
    ) -> dict:
        """
        Run the complete pipeline end-to-end.

        Args:
            audio_path: Path to the audio file
            language: Language for transcription (None for auto-detect)
            num_speakers: Expected number of speakers (None for auto-detect)
            model: Override LLM model name
            skip_speaker_id: Skip speaker identification step
            skip_analysis: Skip LLM analysis step

        Returns:
            Dict with transcription, speaker_segments, and analysis results.
        """
        total_start = time.time()
        logger.info(f"Pipeline: Starting full pipeline for {audio_path}")

        result = {
            "transcription": None,
            "speaker_segments": [],
            "speakers_detected": 0,
            "analysis": None,
            "pipeline_time_sec": 0,
        }

        # Step 1-2: Transcription
        transcription = Pipeline.run_transcription(audio_path, language)
        result["transcription"] = transcription.model_dump()

        # Step 3-4: Speaker Identification
        if not skip_speaker_id:
            try:
                speaker_segments = Pipeline.run_speaker_identification(
                    audio_path, transcription, num_speakers
                )
                result["speaker_segments"] = [s.model_dump() for s in speaker_segments]
                result["speakers_detected"] = len(
                    set(s.speaker_label for s in speaker_segments)
                )
            except Exception as e:
                logger.error(f"Speaker identification failed: {e}. Continuing without speaker labels.")
                # Fallback: use segments without speaker labels
                speaker_segments = [
                    SpeakerSegment(
                        speaker_label="Speaker_1",
                        start=seg.start,
                        end=seg.end,
                        text=seg.text,
                        confidence=seg.confidence,
                    )
                    for seg in transcription.segments
                ]
                result["speaker_segments"] = [s.model_dump() for s in speaker_segments]
                result["speakers_detected"] = 1
        else:
            speaker_segments = [
                SpeakerSegment(
                    speaker_label="Speaker_1",
                    start=seg.start,
                    end=seg.end,
                    text=seg.text,
                    confidence=seg.confidence,
                )
                for seg in transcription.segments
            ]
            result["speaker_segments"] = [s.model_dump() for s in speaker_segments]

        # Step 5: LLM Analysis
        if not skip_analysis:
            try:
                analysis = Pipeline.run_analysis(speaker_segments, model)
                result["analysis"] = analysis
            except Exception as e:
                logger.error(f"LLM analysis failed: {e}")
                result["analysis"] = {"error": str(e)}

        total_elapsed = time.time() - total_start
        result["pipeline_time_sec"] = round(total_elapsed, 2)

        logger.info(
            f"Pipeline: Complete. "
            f"{result['speakers_detected']} speakers, "
            f"{len(transcription.segments)} segments, "
            f"{total_elapsed:.1f}s total"
        )

        return result


# Module-level instance
pipeline = Pipeline()
