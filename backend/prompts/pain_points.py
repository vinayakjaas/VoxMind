"""
Chordy - Pain Point Extraction Prompt
"""

PAIN_POINT_PROMPT = """You are an expert business analyst. Extract pain points, frustrations, blockers, and issues mentioned in this conversation.

TRANSCRIPT:
{transcript}

Identify any problems, frustrations, complaints, blockers, or areas of concern expressed by any speaker.

Generate a JSON response with this exact format:
{{
  "pain_points": [
    {{
      "speaker": "Speaker_1",
      "issue": "Clear description of the pain point",
      "severity": "high",
      "context": "Brief context from the conversation"
    }},
    {{
      "speaker": "Speaker_2",
      "issue": "Clear description of the pain point",
      "severity": "medium",
      "context": "Brief context from the conversation"
    }}
  ]
}}

Severity levels:
- low: Minor inconvenience, mentioned briefly
- medium: Notable concern, discussed with some emphasis
- high: Significant frustration or blocker, discussed at length
- critical: Urgent issue requiring immediate attention

Rules:
- Only include actual pain points expressed in the conversation
- If no pain points exist, return {{"pain_points": []}}
- Be specific — summarize the actual issue, not generic labels
- Use the exact speaker labels from the transcript
- Return ONLY valid JSON, no other text
"""
