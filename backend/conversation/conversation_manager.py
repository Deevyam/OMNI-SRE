"""
Omni-SRE — Conversation Manager
Maintains per-session multi-turn conversation history for contextual follow-ups.
Leverages Mistral Large 3's 256k context window for deep incident analysis.
"""
import json
from datetime import datetime
from mistralai import Mistral
from backend.engine.prompts import SYSTEM_PROMPT_CONVERSATION


MAX_HISTORY = 20  # Keep last N messages to balance context vs token cost


class ConversationManager:
    """Manages a single conversation session with message history."""

    def __init__(self):
        self.history: list[dict] = []
        self.last_incident_id: str | None = None
        self.last_diagnosis: dict | None = None
        self.last_remediation: dict | None = None
        self.created_at: datetime = datetime.utcnow()

    def add_message(self, role: str, content: str):
        """Add a message to the conversation history."""
        self.history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
        })
        # Trim to keep within limit
        if len(self.history) > MAX_HISTORY:
            self.history = self.history[-MAX_HISTORY:]

    def set_incident_context(self, incident_id: str, diagnosis: dict, remediation: dict = None):
        """Update the current incident context for follow-up questions."""
        self.last_incident_id = incident_id
        self.last_diagnosis = diagnosis
        self.last_remediation = remediation

    def get_history(self) -> list[dict]:
        """Return the current conversation history."""
        return self.history.copy()

    def build_context_summary(self) -> str:
        """Build a context summary string from the current incident and conversation."""
        parts = []

        if self.last_diagnosis:
            d = self.last_diagnosis
            parts.append(f"## Current Incident Context (ID: {self.last_incident_id})")
            parts.append(f"- **Root Cause**: {d.get('root_cause', 'Unknown')}")
            parts.append(f"- **Severity**: {d.get('severity', 'Unknown')}")
            parts.append(f"- **Affected Services**: {', '.join(d.get('affected_services', []))}")
            parts.append(f"- **Confidence**: {d.get('confidence', 0):.0%}")
            parts.append(f"- **Summary**: {d.get('summary', '')}")

            evidence = d.get('evidence', [])
            if evidence:
                parts.append(f"- **Evidence**: {'; '.join(evidence[:5])}")

        if self.last_remediation:
            r = self.last_remediation
            steps = r.get('steps', [])
            if steps:
                parts.append("\n## Current Remediation Plan")
                for i, step in enumerate(steps, 1):
                    desc = step.get('description', '')
                    cmd = step.get('command', '')
                    destructive = " ⚠️ DESTRUCTIVE" if step.get('is_destructive') else ""
                    parts.append(f"{i}. {desc}{destructive}")
                    if cmd:
                        parts.append(f"   Command: `{cmd}`")
                if r.get('rollback_plan'):
                    parts.append(f"\nRollback: {r['rollback_plan']}")

        return "\n".join(parts) if parts else "No active incident context."

    def get_messages_for_llm(self) -> list[dict]:
        """Format conversation history as Mistral chat messages."""
        messages = []
        for msg in self.history:
            messages.append({
                "role": msg["role"],
                "content": msg["content"],
            })
        return messages

    async def follow_up(self, client: Mistral, model: str, user_question: str) -> dict:
        """
        Process a follow-up question using conversation history + incident context.
        Returns structured response with optional updated diagnosis.
        """
        if not client:
            return {
                "response_text": "Follow-up unavailable — no API key configured.",
                "action": None,
                "updated_diagnosis": None,
            }

        # Add user message to history
        self.add_message("user", user_question)

        # Build the user prompt with context
        context = self.build_context_summary()
        user_prompt = f"""## CONVERSATION CONTEXT
{context}

## CONVERSATION HISTORY
{self._format_history_for_prompt()}

## CURRENT FOLLOW-UP QUESTION
{user_question}

Respond to the user's follow-up question using the incident context and conversation history.
"""

        try:
            response = await client.chat.complete_async(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_CONVERSATION},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
            )

            result = json.loads(response.choices[0].message.content)

            response_text = result.get("response_text", "I can help with that.")
            self.add_message("assistant", response_text)

            token_usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

            return {
                "response_text": response_text,
                "action": result.get("action"),
                "updated_diagnosis": result.get("updated_diagnosis"),
                "suggested_commands": result.get("suggested_commands", []),
                "memory_references": result.get("memory_references", []),
                "token_usage": token_usage,
            }

        except Exception as e:
            error_msg = f"Follow-up processing error: {str(e)}"
            self.add_message("assistant", error_msg)
            return {
                "response_text": error_msg,
                "action": None,
                "updated_diagnosis": None,
                "token_usage": {},
            }

    def _format_history_for_prompt(self) -> str:
        """Format recent history as readable text for the LLM prompt."""
        if not self.history:
            return "No previous messages."

        lines = []
        # Only include last 10 messages to avoid overwhelming the prompt
        recent = self.history[-10:]
        for msg in recent:
            role_label = "User" if msg["role"] == "user" else "Omni-SRE"
            lines.append(f"**{role_label}**: {msg['content']}")
        return "\n".join(lines)

    def clear(self):
        """Reset the conversation."""
        self.history.clear()
        self.last_incident_id = None
        self.last_diagnosis = None
        self.last_remediation = None
