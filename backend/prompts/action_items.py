"""
Chordy - Action Items Extraction Prompt
"""

ACTION_ITEMS_PROMPT = """You are an expert meeting analyst. Extract all action items, tasks, deliverables, and follow-ups from this conversation.

TRANSCRIPT:
{transcript}

Identify any commitments, tasks, or follow-up actions mentioned by any speaker — whether explicitly stated ("I'll do X") or implied ("We should X").

Generate a JSON response with this exact format:
{{
  "action_items": [
    {{
      "assignee": "Speaker_1",
      "task": "Clear description of what needs to be done",
      "priority": "high",
      "deadline": "mentioned deadline or null"
    }},
    {{
      "assignee": "Speaker_2",
      "task": "Clear description of what needs to be done",
      "priority": "medium",
      "deadline": null
    }}
  ]
}}

Priority levels:
- low: Nice-to-have, no urgency mentioned
- medium: Should be done, moderate importance
- high: Explicitly prioritized or time-sensitive

Rules:
- Only include genuine action items from the conversation
- If no action items exist, return {{"action_items": []}}
- Be specific about what needs to be done
- Use the exact speaker labels for assignees
- Set deadline to null if not mentioned
- Return ONLY valid JSON, no other text
"""
