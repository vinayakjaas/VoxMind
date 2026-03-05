"""
Chordy - Summary Generation Prompt
"""

SUMMARY_PROMPT = """You are an expert conversation analyst. Analyze the following conversation transcript and generate a clear, concise summary.

The transcript includes speaker labels and timestamps.

TRANSCRIPT:
{transcript}

Generate a JSON response with this exact format:
{{
  "summary": "A comprehensive 3-5 sentence summary of the conversation covering: who participated, what was discussed, key decisions made, and the overall tone/outcome."
}}

Rules:
- Be specific and factual — reference actual topics discussed
- Mention all speakers by their labels
- Note any decisions, agreements, or disagreements
- Keep it under 200 words
- Return ONLY valid JSON, no other text
"""
