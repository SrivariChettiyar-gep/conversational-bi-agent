"""Generate natural language insights from query results."""

from __future__ import annotations

from loguru import logger
from openai import AsyncOpenAI


class InsightGenerator:
    """Generates natural language insights from query results."""

    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        self.client = client
        self.model = model

    async def generate_insight(
        self,
        question: str,
        sql: str,
        columns: list[str],
        rows: list[list],
        row_count: int,
        chart_type: str,
    ) -> str:
        """Generate a brief, data-driven insight from the query result.

        Returns a 1-2 sentence insight string, or empty string if skipped/failed.
        """
        # Skip single-number results and empty results — the number speaks for itself
        if chart_type == "number" or not rows or row_count == 0:
            return ""

        prompt = (
            "You are a data analyst. Given the user's question and query result, "
            "write ONE insightful observation (1-2 sentences max). "
            "Be specific with numbers. Compare, highlight outliers, or note patterns. "
            "Do NOT repeat what the user asked. Add NEW insight they didn't explicitly ask for.\n\n"
            f"Question: {question}\n"
            f"Result columns: {columns}\n"
            f"First 10 rows: {rows[:10]}\n"
            f"Total rows: {row_count}\n\n"
            "Respond with ONLY the insight text. No preamble, no quotes."
        )

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=150,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning("Insight generation failed (non-blocking): {}", e)
            return ""
