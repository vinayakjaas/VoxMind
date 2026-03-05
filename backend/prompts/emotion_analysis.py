"""
Chordy - Emotion / Sentiment Analysis Prompt
"""

EMOTION_PROMPT = """You are an expert in emotional intelligence and sentiment analysis. Analyze the emotions expressed by each speaker in this conversation.

TRANSCRIPT:
{transcript}

For each speaker, detect their overall emotional state and sentiment.

Generate a JSON response with this exact format:
{{
  "emotions": [
    {{
      "speaker": "Speaker_1",
      "emotion": "enthusiastic",
      "sentiment": "positive",
      "confidence": 0.85
    }},
    {{
      "speaker": "Speaker_2",
      "emotion": "frustrated",
      "sentiment": "negative",
      "confidence": 0.72
    }}
  ]
}}

Emotion can be: enthusiastic, happy, satisfied, neutral, concerned, anxious, frustrated, angry, disappointed, confused, empathetic, defensive, confident, hesitant

Sentiment must be one of: positive, negative, neutral

Rules:
- Provide one entry per speaker
- confidence should be between 0.0 and 1.0
- Base your analysis on word choice, tone indicators, and context
- Use the exact speaker labels from the transcript
- Return ONLY valid JSON, no other text
"""
