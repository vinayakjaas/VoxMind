"""
Chordy - LLM Service Unit Tests
"""

import pytest
from unittest.mock import patch, MagicMock

from models.schemas import (
    SpeakerSegment,
    IntentItem,
    EmotionItem,
    PainPointItem,
    ActionItemResponse,
    SpeakerStats,
)


class TestSpeakerStats:
    """Test speaker statistics computation (no LLM needed)."""

    def setup_method(self):
        from services.llm_service import LLMService
        self.service = LLMService()

    def test_compute_stats_basic(self):
        """Test basic speaker stats computation."""
        segments = [
            SpeakerSegment(
                speaker_label="Alice", start=0.0, end=5.0, text="Hello how are you doing today"
            ),
            SpeakerSegment(
                speaker_label="Bob", start=5.0, end=8.0, text="I am fine thanks"
            ),
            SpeakerSegment(
                speaker_label="Alice", start=8.0, end=12.0, text="Great let us begin the meeting"
            ),
        ]

        stats = self.service.compute_speaker_stats(segments)

        assert len(stats) == 2
        alice_stat = next(s for s in stats if s.speaker == "Alice")
        bob_stat = next(s for s in stats if s.speaker == "Bob")

        assert alice_stat.total_speaking_time == pytest.approx(9.0, abs=0.1)
        assert bob_stat.total_speaking_time == pytest.approx(3.0, abs=0.1)
        assert alice_stat.segment_count == 2
        assert bob_stat.segment_count == 1
        assert alice_stat.dominance_ratio > bob_stat.dominance_ratio

    def test_compute_stats_single_speaker(self):
        """Test stats with only one speaker."""
        segments = [
            SpeakerSegment(speaker_label="Solo", start=0.0, end=10.0, text="Monologue here"),
        ]

        stats = self.service.compute_speaker_stats(segments)
        assert len(stats) == 1
        assert stats[0].dominance_ratio == pytest.approx(100.0, abs=0.1)

    def test_compute_stats_empty(self):
        """Test stats with no segments."""
        stats = self.service.compute_speaker_stats([])
        assert stats == []


class TestJSONParsing:
    """Test LLM JSON response parsing."""

    def setup_method(self):
        from services.llm_service import LLMService
        self.service = LLMService()

    def test_parse_clean_json(self):
        """Test parsing clean JSON response."""
        response = '{"topics": ["AI", "ML"]}'
        result = self.service._parse_json_response(response)
        assert result == {"topics": ["AI", "ML"]}

    def test_parse_json_with_markdown(self):
        """Test parsing JSON wrapped in markdown code blocks."""
        response = '```json\n{"topics": ["AI"]}\n```'
        result = self.service._parse_json_response(response)
        assert result == {"topics": ["AI"]}

    def test_parse_json_with_extra_text(self):
        """Test parsing JSON with surrounding text."""
        response = 'Here is the result:\n{"summary": "A meeting"}\nEnd.'
        result = self.service._parse_json_response(response)
        assert result == {"summary": "A meeting"}

    def test_parse_invalid_json(self):
        """Test parsing invalid JSON returns empty dict."""
        response = "This is not JSON at all"
        result = self.service._parse_json_response(response)
        assert result == {}


class TestTranscriptFormatting:
    """Test transcript formatting for LLM input."""

    def setup_method(self):
        from services.llm_service import LLMService
        self.service = LLMService()

    def test_format_transcript(self):
        """Test formatting speaker segments into text."""
        segments = [
            SpeakerSegment(speaker_label="Alice", start=0.0, end=3.5, text="Hello"),
            SpeakerSegment(speaker_label="Bob", start=3.5, end=7.0, text="Hi there"),
        ]

        formatted = self.service._format_transcript(segments)
        assert "[0.0s - 3.5s] Alice: Hello" in formatted
        assert "[3.5s - 7.0s] Bob: Hi there" in formatted

    def test_format_empty_transcript(self):
        """Test formatting empty segments list."""
        formatted = self.service._format_transcript([])
        assert formatted == ""
