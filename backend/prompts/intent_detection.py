"""
Chordy - Intent Detection Prompt
"""

INTENT_PROMPT = """You are an expert conversation analyst. Detect the primary intents expressed by each speaker in this conversation.

TRANSCRIPT:
{transcript}

Classify each significant statement into one of these intent categories:
- question: Asking for information
- request: Asking someone to do something
- complaint: Expressing dissatisfaction
- feedback: Providing positive or constructive feedback
- suggestion: Proposing an idea or alternative
- agreement: Expressing agreement or confirmation
- disagreement: Expressing disagreement or objection
- escalation: Raising urgency or importance
- information: Sharing facts or updates

Generate a JSON response with this exact format:
{{
  "intents": [
    {{
      "speaker": "Speaker_1",
      "intent": "question",
      "text": "The exact or paraphrased statement",
      "confidence": 0.85
    }},
    {{
      "speaker": "Speaker_2",
      "intent": "request",
      "text": "The exact or paraphrased statement",
      "confidence": 0.90
    }}
  ]
}}

Rules:
- Include the 5-10 most significant intents
- confidence should be between 0.0 and 1.0
- Use the exact speaker labels from the transcript
- Return ONLY valid JSON, no other text
"""
