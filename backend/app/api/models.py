"""Pydantic request/response schemas for the API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None


class HealthResponse(BaseModel):
    status: str
    db_connected: bool
    table_count: int
    total_rows: int


class SchemaTable(BaseModel):
    table_name: str
    columns: list[dict]
    row_count: int | None
    sample_rows: list[dict] = []
    is_view: bool = False


class SchemaResponse(BaseModel):
    tables: list[SchemaTable]
    relationships: list[dict]
