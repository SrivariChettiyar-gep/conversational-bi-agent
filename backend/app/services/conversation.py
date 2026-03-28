"""In-memory conversation session manager."""

from __future__ import annotations

import uuid

from loguru import logger

from app.config import settings


class ConversationManager:
    """Manages per-session conversation history in memory."""

    def __init__(self) -> None:
        self._sessions: dict[str, list[dict]] = {}

    def create_session(self) -> str:
        """Create a new session and return its ID."""
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = []
        logger.debug("Created session {}", session_id)
        return session_id

    def add_turn(
        self,
        session_id: str,
        question: str,
        sql: str | None,
        result_summary: str,
    ) -> None:
        """Append a turn to the session and trim to max turns."""
        if session_id not in self._sessions:
            self._sessions[session_id] = []

        self._sessions[session_id].append({
            "question": question,
            "sql": sql,
            "result_summary": result_summary,
        })

        # Trim to max conversation turns
        max_turns = settings.max_conversation_turns
        if len(self._sessions[session_id]) > max_turns:
            self._sessions[session_id] = self._sessions[session_id][-max_turns:]

    def get_history(self, session_id: str) -> list[dict]:
        """Return conversation history formatted for LLM context.

        Returns alternating user/assistant messages.
        """
        turns = self._sessions.get(session_id, [])
        messages: list[dict] = []

        for turn in turns:
            messages.append({"role": "user", "content": turn["question"]})
            assistant_content = f"SQL: {turn['sql']}\nResult: {turn['result_summary']}"
            messages.append({"role": "assistant", "content": assistant_content})

        return messages

    def get_full_history(self, session_id: str) -> list[dict]:
        """Return full history for API response."""
        return list(self._sessions.get(session_id, []))

    def clear_session(self, session_id: str) -> None:
        """Clear history for a session."""
        if session_id in self._sessions:
            self._sessions[session_id] = []
            logger.debug("Cleared session {}", session_id)

    def has_session(self, session_id: str) -> bool:
        """Check if a session exists."""
        return session_id in self._sessions
