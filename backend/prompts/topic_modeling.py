"""
Chordy - Topic Modeling Prompt
"""

TOPIC_PROMPT = """You are an expert conversation analyst. Extract the main topics discussed in this conversation.

TRANSCRIPT:
{transcript}

Generate a JSON response with this exact format:
{{
  "topics": [
    "topic 1",
    "topic 2",
    "topic 3"
  ]
}}

Rules:
- Extract 3-8 specific topics (not generic labels)
- Topics should be noun phrases (e.g., "Q4 product roadmap" not "discussing roadmap")
- Order by importance/time spent
- Be specific to the actual content discussed
- Return ONLY valid JSON, no other text
"""
