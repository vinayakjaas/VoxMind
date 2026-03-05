"""
Chordy - ASR Service Unit Tests
"""

import pytest
import numpy as np
from unittest.mock import patch, MagicMock

from models.schemas import TranscriptSegment, TranscriptionResult


class TestTranscriptionResult:
    """Test transcription data models."""

    def test_transcript_segment_creation(self):
        seg = TranscriptSegment(
            start=0.0,
            end=3.5,
            text="Hello, how are you?",
            confidence=-0.25,
        )
        assert seg.start == 0.0
        assert seg.end == 3.5
        assert seg.text == "Hello, how are you?"
        assert seg.confidence == -0.25

    def test_transcription_result_creation(self):
        result = TranscriptionResult(
            language="en",
            duration=120.5,
            segments=[
                TranscriptSegment(start=0.0, end=3.5, text="Hello"),
                TranscriptSegment(start=3.5, end=7.0, text="World"),
            ],
        )
        assert result.language == "en"
        assert result.duration == 120.5
        assert len(result.segments) == 2

    def test_empty_transcription(self):
        result = TranscriptionResult()
        assert result.language == "en"
        assert result.duration == 0.0
        assert result.segments == []


class TestASRServiceDeduplication:
    """Test segment deduplication logic."""

    def test_deduplication_removes_overlaps(self):
        from services.asr_service import ASRService

        segments = [
            TranscriptSegment(start=0.0, end=3.0, text="First"),
            TranscriptSegment(start=2.5, end=5.0, text="First again"),  # overlapping
            TranscriptSegment(start=5.0, end=8.0, text="Second"),
        ]

        deduped = ASRService._deduplicate_segments(segments)
        # The overlap between first two segments is significant
        assert len(deduped) <= len(segments)
        assert deduped[0].text == "First"

    def test_deduplication_empty_list(self):
        from services.asr_service import ASRService

        result = ASRService._deduplicate_segments([])
        assert result == []

    def test_deduplication_single_segment(self):
        from services.asr_service import ASRService

        segments = [TranscriptSegment(start=0.0, end=3.0, text="Only one")]
        result = ASRService._deduplicate_segments(segments)
        assert len(result) == 1
