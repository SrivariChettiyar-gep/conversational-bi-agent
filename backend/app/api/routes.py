"""API endpoints: POST /chat (SSE), GET /schema, GET /health, GET /conversations."""

from __future__ import annotations

import json
from typing import AsyncGenerator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from loguru import logger

from app.api.models import ChatRequest, HealthResponse, SchemaResponse
from app.db.schema import get_schema_metadata, get_table_relationships
from app.services.input_guard import validate_user_input
from app.services.chart_recommender import build_chart_config, recommend_chart

router = APIRouter(prefix="/api/v1")


def _sse(event: str, data: dict) -> str:
    """Format a server-sent event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def _chat_event_generator(
    request: Request,
    chat_req: ChatRequest,
) -> AsyncGenerator[str, None]:
    """Stream SSE events for a chat request."""
    question = chat_req.question
    session_id = chat_req.session_id

    query_generator = request.app.state.query_generator
    query_executor = request.app.state.query_executor
    conversation_manager = request.app.state.conversation_manager
    insight_generator = request.app.state.insight_generator
    query_cache = request.app.state.query_cache

    try:
        # Layer 1: Input guard
        input_result = validate_user_input(question)
        if not input_result.is_safe:
            yield _sse("error", {
                "message": f"Input blocked: {'; '.join(input_result.warnings)}",
                "type": "input_blocked",
            })
            yield _sse("done", {"status": "blocked"})
            return

        # Create or retrieve session
        if not session_id or not conversation_manager.has_session(session_id):
            session_id = conversation_manager.create_session()

        # Get conversation history
        conversation_history = conversation_manager.get_history(session_id)

        # Check cache — only for fresh conversations (no follow-up context)
        if not conversation_history:
            cached = query_cache.get(question)
            if cached:
                yield _sse("status", {"stage": "cache_hit", "session_id": session_id})
                yield _sse("sql", {
                    "sql": cached["sql"],
                    "explanation": cached["explanation"],
                    "cached": True,
                    "is_answerable": True,
                })
                yield _sse("result", cached["result"])
                yield _sse("chart", {
                    "chart_type": cached["chart_type"],
                    "chart_config": cached["chart_config"],
                })
                if cached.get("insight"):
                    yield _sse("insight", {"text": cached["insight"]})
                yield _sse("done", {"status": "complete"})
                return

        yield _sse("status", {"stage": "generating_sql", "session_id": session_id})

        # Generate SQL via LLM
        llm_result = await query_generator.generate_sql(question, conversation_history or None)

        # Check if answerable
        if not llm_result.get("is_answerable", True):
            yield _sse("sql", {
                "sql": None,
                "explanation": llm_result.get("explanation"),
                "is_answerable": False,
                "error_message": llm_result.get("error_message"),
            })
            yield _sse("error", {
                "message": llm_result.get("error_message", "Cannot answer this question with the available data."),
                "type": "unanswerable",
            })
            yield _sse("done", {"status": "unanswerable"})
            return

        sql = llm_result.get("sql")
        if not sql:
            yield _sse("error", {"message": "No SQL generated.", "type": "execution_error"})
            yield _sse("done", {"status": "error"})
            return

        yield _sse("sql", {
            "sql": sql,
            "explanation": llm_result.get("explanation", ""),
            "chart_type": llm_result.get("chart_type"),
            "chart_config": llm_result.get("chart_config"),
            "is_answerable": True,
        })

        yield _sse("status", {"stage": "executing_query"})

        # Execute SQL (includes Layer 3 sql_guard validation) with self-correction retry
        max_retries = 2
        last_error = None
        data = None

        for attempt in range(max_retries + 1):
            try:
                data = await query_executor.execute(
                    sql,
                    timeout=request.app.state.settings.query_timeout_seconds,
                    max_rows=request.app.state.settings.max_result_rows,
                )
                break
            except ValueError as e:
                last_error = str(e)
                logger.warning("SQL execution error (attempt {}): {}", attempt + 1, last_error)

                if attempt < max_retries:
                    retry_result = await query_generator.generate_sql_with_retry(
                        question,
                        max_retries=1,
                        conversation_history=conversation_history,
                        error_feedback=last_error,
                    )
                    if retry_result.get("sql"):
                        sql = retry_result["sql"]
                        yield _sse("sql", {
                            "sql": sql,
                            "explanation": retry_result.get("explanation", ""),
                            "chart_type": retry_result.get("chart_type"),
                            "chart_config": retry_result.get("chart_config"),
                            "is_answerable": True,
                        })
                        continue

                yield _sse("error", {
                    "message": last_error,
                    "type": "sql_blocked" if "validation failed" in last_error.lower() else "execution_error",
                    "sql": sql,
                })
                yield _sse("done", {"status": "error"})
                return

            except TimeoutError as e:
                yield _sse("error", {"message": str(e), "type": "timeout", "sql": sql})
                yield _sse("done", {"status": "error"})
                return

            except PermissionError as e:
                yield _sse("error", {"message": str(e), "type": "permission_denied", "sql": sql})
                yield _sse("done", {"status": "error"})
                return

        if data is None:
            yield _sse("error", {"message": "Query execution failed.", "type": "execution_error"})
            yield _sse("done", {"status": "error"})
            return

        # Emit result (includes execution_time_ms)
        result_payload = {
            "columns": data["columns"],
            "rows": data["rows"],
            "row_count": data["row_count"],
            "truncated": data["truncated"],
            "execution_time_ms": data.get("execution_time_ms"),
        }
        yield _sse("result", result_payload)

        # Chart recommendation
        chart_type = recommend_chart(
            llm_result.get("chart_type"),
            data["columns"],
            data["rows"],
            data["row_count"],
        )
        chart_config = build_chart_config(
            chart_type,
            data["columns"],
            data["rows"],
            llm_result.get("chart_config"),
        )
        yield _sse("chart", {
            "chart_type": chart_type,
            "chart_config": chart_config,
        })

        # Insight generation (non-blocking — skip for numbers and empty results)
        insight_text = ""
        if chart_type != "number" and data["rows"] and data["row_count"] > 0:
            yield _sse("status", {"stage": "generating_insight"})
            insight_text = await insight_generator.generate_insight(
                question,
                sql,
                data["columns"],
                data["rows"],
                data["row_count"],
                chart_type,
            )
            if insight_text:
                yield _sse("insight", {"text": insight_text})

        # Save turn to conversation history
        result_summary = _build_result_summary(data)
        conversation_manager.add_turn(session_id, question, sql, result_summary)

        # Cache result (only for fresh conversations, not follow-ups)
        if not conversation_history:
            query_cache.set(question, {
                "sql": sql,
                "explanation": llm_result.get("explanation", ""),
                "chart_type": chart_type,
                "chart_config": chart_config,
                "result": result_payload,
                "insight": insight_text,
            })

        yield _sse("done", {"status": "complete"})

    except Exception as e:
        logger.exception("Unexpected error in chat endpoint: {}", e)
        yield _sse("error", {"message": "An unexpected error occurred.", "type": "execution_error"})
        yield _sse("done", {"status": "error"})


def _build_result_summary(data: dict) -> str:
    """Build a brief result summary for conversation history."""
    cols = data["columns"]
    rows = data["rows"]
    summary = f"Columns: {', '.join(cols)}. "
    summary += f"{data['row_count']} rows. "
    if rows:
        for row in rows[:3]:
            row_str = ", ".join(f"{cols[i]}={row[i]}" for i in range(min(len(cols), 3)))
            summary += f"[{row_str}] "
    return summary.strip()


@router.post("/chat")
async def chat(request: Request, chat_req: ChatRequest) -> StreamingResponse:
    """Handle a chat question. Returns SSE stream."""
    logger.info("Chat request: {!r} (session: {})", chat_req.question[:200], chat_req.session_id)
    return StreamingResponse(
        _chat_event_generator(request, chat_req),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/schema", response_model=SchemaResponse)
async def schema(request: Request) -> dict:
    """Return database schema metadata."""
    conn = request.app.state.db_connection
    metadata = get_schema_metadata(conn)
    relationships = get_table_relationships()
    return {"tables": metadata["tables"], "relationships": relationships}


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> dict:
    """Health check with database status."""
    try:
        conn = request.app.state.db_connection
        tables = conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_type = 'BASE TABLE'"
        ).fetchall()
        total_rows = 0
        for (table_name,) in tables:
            count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            total_rows += count
        return {
            "status": "healthy",
            "db_connected": True,
            "table_count": len(tables),
            "total_rows": total_rows,
        }
    except Exception as e:
        logger.error("Health check failed: {}", e)
        return {
            "status": "unhealthy",
            "db_connected": False,
            "table_count": 0,
            "total_rows": 0,
        }


@router.get("/conversations/{session_id}")
async def get_conversation(request: Request, session_id: str) -> dict:
    """Return conversation history for a session."""
    conversation_manager = request.app.state.conversation_manager
    if not conversation_manager.has_session(session_id):
        return {"session_id": session_id, "turns": []}
    return {
        "session_id": session_id,
        "turns": conversation_manager.get_full_history(session_id),
    }
