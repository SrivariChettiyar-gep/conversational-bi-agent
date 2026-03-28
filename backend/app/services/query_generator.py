"""NL → SQL generation via Groq/LLM (OpenAI-compatible API)."""

from __future__ import annotations

import json

from loguru import logger
from openai import AsyncOpenAI

from app.prompts.system_prompt import build_system_prompt, build_user_message


class QueryGenerator:
    """Generates SQL from natural language questions using an LLM."""

    def __init__(self, client: AsyncOpenAI, model: str, schema_ddl: str) -> None:
        self._client = client
        self._model = model
        self._system_prompt = build_system_prompt(schema_ddl)

    async def generate_sql(
        self,
        question: str,
        conversation_history: list[dict] | None = None,
    ) -> dict:
        """Generate SQL for a natural language question.

        Returns a dict with keys: sql, explanation, chart_type, chart_config,
        is_answerable, error_message.
        """
        messages: list[dict] = [{"role": "system", "content": self._system_prompt}]

        # Include last 5 turns of conversation history
        if conversation_history:
            for turn in conversation_history[-5:]:
                messages.append(turn)

        # Build user message with XML wrapping
        context = ""
        if conversation_history:
            context = "The user may be referencing previous results in the conversation."

        user_content = build_user_message(question, context)
        messages.append({"role": "user", "content": user_content})

        logger.info("Generating SQL for: {!r}", question[:200])

        response = await self._client.chat.completions.create(
            model=self._model,
            temperature=0,
            max_tokens=2048,
            response_format={"type": "json_object"},
            messages=messages,
        )

        raw = response.choices[0].message.content or "{}"

        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            logger.error("LLM returned invalid JSON: {!r}", raw[:500])
            return {
                "sql": None,
                "explanation": None,
                "chart_type": None,
                "chart_config": None,
                "is_answerable": False,
                "error_message": "Failed to parse LLM response as JSON.",
            }

        # Fill defaults for missing fields
        result.setdefault("sql", None)
        result.setdefault("explanation", None)
        result.setdefault("chart_type", "table")
        result.setdefault("chart_config", None)
        result.setdefault("is_answerable", True)
        result.setdefault("error_message", None)

        if result.get("sql"):
            logger.info("Generated SQL: {}", result["sql"][:300])

        return result

    async def generate_sql_with_retry(
        self,
        question: str,
        max_retries: int = 3,
        conversation_history: list[dict] | None = None,
        error_feedback: str | None = None,
    ) -> dict:
        """Generate SQL with automatic retry on failure.

        On each failure, feeds the error back as context for self-correction.
        """
        last_error = error_feedback
        history = list(conversation_history or [])

        for attempt in range(max_retries):
            if last_error and attempt > 0:
                # Feed error back for self-correction
                history.append({
                    "role": "user",
                    "content": (
                        f"The previous SQL failed with error: {last_error}\n"
                        "Please generate a corrected SQL query."
                    ),
                })
                logger.info("Retry {}/{} for: {!r}", attempt + 1, max_retries, question[:100])

            result = await self.generate_sql(question, history if history else None)

            if not result.get("is_answerable", True):
                return result

            if result.get("sql"):
                return result

            last_error = result.get("error_message", "No SQL was generated")

        logger.warning(
            "All {} retries exhausted for: {!r}",
            max_retries,
            question[:100],
        )
        return {
            "sql": None,
            "explanation": None,
            "chart_type": None,
            "chart_config": None,
            "is_answerable": False,
            "error_message": f"Failed to generate valid SQL after {max_retries} attempts. Last error: {last_error}",
        }
