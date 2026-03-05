"""
Chordy - LLM Service
Local LLM-powered conversation analysis using Ollama + LangChain.
"""

import json
import logging
import time
from typing import Optional

import httpx
from langchain_community.llms import Ollama
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate

from config import get_settings
from models.schemas import (
    SpeakerSegment,
    IntentItem,
    EmotionItem,
    PainPointItem,
    ActionItemResponse,
    SpeakerStats,
)
from prompts.intent_detection import INTENT_PROMPT
from prompts.emotion_analysis import EMOTION_PROMPT
from prompts.topic_modeling import TOPIC_PROMPT
from prompts.pain_points import PAIN_POINT_PROMPT
from prompts.summarization import SUMMARY_PROMPT
from prompts.action_items import ACTION_ITEMS_PROMPT

logger = logging.getLogger(__name__)
settings = get_settings()


class LLMService:
    """
    Conversation analysis engine using local LLM via Ollama.

    Runs a chain of prompts to extract:
    - Summary
    - Topics
    - Intents
    - Emotions/Sentiment
    - Pain Points
    - Action Items
    - Speaker Statistics
    """

    _instance: Optional["LLMService"] = None
    _llm = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _get_llm(self, model: Optional[str] = None) -> Ollama:
        """Get or create the Ollama LLM instance."""
        model_name = model or settings.ollama_model

        if self._llm is None or (model and model != settings.ollama_model):
            logger.info(f"Connecting to Ollama: {model_name} at {settings.ollama_base_url}")
            self._llm = Ollama(
                model=model_name,
                base_url=settings.ollama_base_url,
                temperature=settings.ollama_temperature,
                timeout=settings.ollama_timeout,
            )

        return self._llm

    async def check_health(self) -> bool:
        """Check if Ollama is running and the model is available."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{settings.ollama_base_url}/api/tags")
                if response.status_code == 200:
                    models = response.json().get("models", [])
                    model_names = [m.get("name", "") for m in models]
                    return any(settings.ollama_model in name for name in model_names)
            return False
        except Exception:
            return False

    def _format_transcript(self, segments: list[SpeakerSegment]) -> str:
        """Format speaker segments into a readable transcript string."""
        lines = []
        for seg in segments:
            timestamp = f"[{seg.start:.1f}s - {seg.end:.1f}s]"
            lines.append(f"{timestamp} {seg.speaker_label}: {seg.text}")
        return "\n".join(lines)

    def _invoke_llm(self, prompt_template: str, transcript: str, model: Optional[str] = None) -> str:
        """Invoke the LLM with a prompt and return the raw response."""
        llm = self._get_llm(model)
        prompt = ChatPromptTemplate.from_template(prompt_template)
        chain = prompt | llm
        return chain.invoke({"transcript": transcript})

    def _parse_json_response(self, response: str) -> dict:
        """Parse JSON from LLM response, handling common formatting issues."""
        # Try to extract JSON from the response
        response = response.strip()

        # Try parsing directly
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass

        # Try extracting JSON from markdown code blocks
        if "```json" in response:
            start = response.index("```json") + 7
            end = response.index("```", start)
            try:
                return json.loads(response[start:end].strip())
            except (json.JSONDecodeError, ValueError):
                pass

        if "```" in response:
            start = response.index("```") + 3
            end = response.index("```", start)
            try:
                return json.loads(response[start:end].strip())
            except (json.JSONDecodeError, ValueError):
                pass

        # Try finding JSON object/array
        for start_char, end_char in [("{", "}"), ("[", "]")]:
            start_idx = response.find(start_char)
            end_idx = response.rfind(end_char)
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                try:
                    return json.loads(response[start_idx:end_idx + 1])
                except json.JSONDecodeError:
                    pass

        logger.warning(f"Failed to parse JSON from LLM response: {response[:200]}...")
        return {}

    def analyze_summary(
        self, segments: list[SpeakerSegment], model: Optional[str] = None
    ) -> str:
        """Generate a conversation summary."""
        transcript = self._format_transcript(segments)
        response = self._invoke_llm(SUMMARY_PROMPT, transcript, model)

        # Summary might be plain text or JSON
        parsed = self._parse_json_response(response)
        if isinstance(parsed, dict) and "summary" in parsed:
            return parsed["summary"]
        return response.strip()

    def analyze_topics(
        self, segments: list[SpeakerSegment], model: Optional[str] = None
    ) -> list[str]:
        """Extract main topics from the conversation."""
        transcript = self._format_transcript(segments)
        response = self._invoke_llm(TOPIC_PROMPT, transcript, model)

        parsed = self._parse_json_response(response)
        if isinstance(parsed, dict) and "topics" in parsed:
            return parsed["topics"]
        if isinstance(parsed, list):
            return parsed
        return []

    def analyze_intents(
        self, segments: list[SpeakerSegment], model: Optional[str] = None
    ) -> list[IntentItem]:
        """Detect intents from the conversation."""
        transcript = self._format_transcript(segments)
        response = self._invoke_llm(INTENT_PROMPT, transcript, model)

        parsed = self._parse_json_response(response)
        items = parsed.get("intents", []) if isinstance(parsed, dict) else parsed if isinstance(parsed, list) else []

        results = []
        for item in items:
            try:
                results.append(IntentItem(**item))
            except Exception:
                continue
        return results

    def analyze_emotions(
        self, segments: list[SpeakerSegment], model: Optional[str] = None
    ) -> list[EmotionItem]:
        """Detect emotions and sentiment per speaker."""
        transcript = self._format_transcript(segments)
        response = self._invoke_llm(EMOTION_PROMPT, transcript, model)

        parsed = self._parse_json_response(response)
        items = parsed.get("emotions", []) if isinstance(parsed, dict) else parsed if isinstance(parsed, list) else []

        results = []
        for item in items:
            try:
                results.append(EmotionItem(**item))
            except Exception:
                continue
        return results

    def analyze_pain_points(
        self, segments: list[SpeakerSegment], model: Optional[str] = None
    ) -> list[PainPointItem]:
        """Extract pain points and frustrations."""
        transcript = self._format_transcript(segments)
        response = self._invoke_llm(PAIN_POINT_PROMPT, transcript, model)

        parsed = self._parse_json_response(response)
        items = parsed.get("pain_points", []) if isinstance(parsed, dict) else parsed if isinstance(parsed, list) else []

        results = []
        for item in items:
            try:
                results.append(PainPointItem(**item))
            except Exception:
                continue
        return results

    def analyze_action_items(
        self, segments: list[SpeakerSegment], model: Optional[str] = None
    ) -> list[ActionItemResponse]:
        """Extract action items and follow-ups."""
        transcript = self._format_transcript(segments)
        response = self._invoke_llm(ACTION_ITEMS_PROMPT, transcript, model)

        parsed = self._parse_json_response(response)
        items = parsed.get("action_items", []) if isinstance(parsed, dict) else parsed if isinstance(parsed, list) else []

        results = []
        for item in items:
            try:
                results.append(ActionItemResponse(**item))
            except Exception:
                continue
        return results

    def compute_speaker_stats(
        self, segments: list[SpeakerSegment]
    ) -> list[SpeakerStats]:
        """Compute speaking statistics per speaker (no LLM needed)."""
        stats_map: dict[str, dict] = {}

        total_time = 0.0
        for seg in segments:
            speaker = seg.speaker_label
            duration = seg.end - seg.start
            word_count = len(seg.text.split())
            total_time += duration

            if speaker not in stats_map:
                stats_map[speaker] = {
                    "total_speaking_time": 0.0,
                    "word_count": 0,
                    "segment_count": 0,
                }

            stats_map[speaker]["total_speaking_time"] += duration
            stats_map[speaker]["word_count"] += word_count
            stats_map[speaker]["segment_count"] += 1

        results = []
        for speaker, data in stats_map.items():
            dominance = (data["total_speaking_time"] / total_time * 100) if total_time > 0 else 0
            results.append(
                SpeakerStats(
                    speaker=speaker,
                    total_speaking_time=round(data["total_speaking_time"], 2),
                    word_count=data["word_count"],
                    dominance_ratio=round(dominance, 1),
                    segment_count=data["segment_count"],
                )
            )

        return sorted(results, key=lambda x: x.total_speaking_time, reverse=True)

    def full_analysis(
        self,
        segments: list[SpeakerSegment],
        model: Optional[str] = None,
    ) -> dict:
        """
        Run the complete analysis pipeline.
        Returns a dict with all analysis results.
        """
        start_time = time.time()
        model_used = model or settings.ollama_model

        logger.info(f"Starting full analysis ({len(segments)} segments, model={model_used})")

        results = {
            "summary": None,
            "topics": [],
            "intents": [],
            "emotions": [],
            "pain_points": [],
            "action_items": [],
            "speaker_stats": [],
            "model_used": model_used,
            "processing_time_sec": 0,
        }

        # Speaker stats (no LLM needed)
        try:
            results["speaker_stats"] = [s.model_dump() for s in self.compute_speaker_stats(segments)]
        except Exception as e:
            logger.error(f"Speaker stats failed: {e}")

        # Summary
        try:
            logger.info("Generating summary...")
            results["summary"] = self.analyze_summary(segments, model)
        except Exception as e:
            logger.error(f"Summary failed: {e}")

        # Topics
        try:
            logger.info("Extracting topics...")
            results["topics"] = self.analyze_topics(segments, model)
        except Exception as e:
            logger.error(f"Topics failed: {e}")

        # Intents
        try:
            logger.info("Detecting intents...")
            results["intents"] = [i.model_dump() for i in self.analyze_intents(segments, model)]
        except Exception as e:
            logger.error(f"Intents failed: {e}")

        # Emotions
        try:
            logger.info("Analyzing emotions...")
            results["emotions"] = [e.model_dump() for e in self.analyze_emotions(segments, model)]
        except Exception as e:
            logger.error(f"Emotions failed: {e}")

        # Pain Points
        try:
            logger.info("Extracting pain points...")
            results["pain_points"] = [p.model_dump() for p in self.analyze_pain_points(segments, model)]
        except Exception as e:
            logger.error(f"Pain points failed: {e}")

        # Action Items
        try:
            logger.info("Extracting action items...")
            results["action_items"] = [a.model_dump() for a in self.analyze_action_items(segments, model)]
        except Exception as e:
            logger.error(f"Action items failed: {e}")

        elapsed = time.time() - start_time
        results["processing_time_sec"] = round(elapsed, 2)

        logger.info(f"Full analysis complete in {elapsed:.1f}s")
        return results

    @property
    def is_available(self) -> bool:
        """Check if LLM is configured."""
        return bool(settings.ollama_base_url and settings.ollama_model)


# Singleton instance
llm_service = LLMService()
