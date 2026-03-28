"""Tests for the query generator (mocked LLM — no real API calls)."""

import json
from unittest.mock import MagicMock, AsyncMock

import pytest

from app.prompts.system_prompt import build_system_prompt, build_user_message
from app.services.query_generator import QueryGenerator


class TestSystemPrompt:
    def test_contains_security_rules(self, test_schema: str) -> None:
        prompt = build_system_prompt(test_schema)
        assert "<security_rules>" in prompt
        assert "SELECT" in prompt
        assert "NEVER generate" in prompt

    def test_contains_schema(self, test_schema: str) -> None:
        prompt = build_system_prompt(test_schema)
        assert "<schema>" in prompt
        assert "departments" in prompt
        assert "orders" in prompt

    def test_contains_examples(self, test_schema: str) -> None:
        prompt = build_system_prompt(test_schema)
        assert "<examples>" in prompt
        assert "How many orders" in prompt
        assert "is_answerable" in prompt

    def test_user_message_wrapped_in_xml(self) -> None:
        msg = build_user_message("How many orders?")
        assert "<user_question>" in msg
        assert "How many orders?" in msg
        assert "DATA" in msg

    def test_user_message_includes_context(self) -> None:
        msg = build_user_message("Filter by produce", "Previous query context")
        assert "<conversation_context>" in msg
        assert "Previous query context" in msg


class TestQueryGenerator:
    @pytest.mark.asyncio
    async def test_generate_sql_returns_valid_structure(
        self, mock_llm_client, test_schema
    ) -> None:
        client, _ = mock_llm_client
        gen = QueryGenerator(client, "test-model", test_schema)

        result = await gen.generate_sql("How many orders?")

        assert "sql" in result
        assert "is_answerable" in result
        assert result["is_answerable"] is True

    @pytest.mark.asyncio
    async def test_generate_sql_limits_history(
        self, mock_llm_client, test_schema
    ) -> None:
        client, _ = mock_llm_client
        gen = QueryGenerator(client, "test-model", test_schema)

        # 10 turns of history — should be trimmed to 5
        history = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": f"turn {i}"}
            for i in range(10)
        ]

        await gen.generate_sql("Test question", history)

        call_args = client.chat.completions.create.call_args
        messages = call_args.kwargs["messages"]
        # system + 5 history turns + user message
        history_msgs = [m for m in messages if m["role"] in ("user", "assistant") and "turn" in m.get("content", "")]
        assert len(history_msgs) <= 5

    @pytest.mark.asyncio
    async def test_handles_invalid_json(self, test_schema) -> None:
        client = AsyncMock()
        choice = MagicMock()
        choice.message.content = "not valid json {{"
        response = MagicMock()
        response.choices = [choice]
        client.chat.completions.create = AsyncMock(return_value=response)

        gen = QueryGenerator(client, "test-model", test_schema)
        result = await gen.generate_sql("Test")

        assert result["is_answerable"] is False
        assert "parse" in result["error_message"].lower()
