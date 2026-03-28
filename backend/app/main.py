"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from openai import AsyncOpenAI

from app.api.routes import router
from app.config import settings
from app.db.connection import ConnectionManager
from app.db.loader import init_database
from app.db.schema import get_schema_ddl
from app.services.conversation import ConversationManager
from app.services.insight_generator import InsightGenerator
from app.services.query_cache import QueryCache
from app.services.query_executor import QueryExecutor
from app.services.query_generator import QueryGenerator


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application lifecycle: startup and shutdown."""
    # Startup
    logger.info("Starting Conversational BI Agent...")

    # Initialize database if needed
    init_database(settings.db_path, settings.data_dir)

    # Open read-only connection
    cm = ConnectionManager.get_instance()
    cm.open()
    conn = cm.get_connection()

    # Build schema DDL for LLM prompt
    schema_ddl = get_schema_ddl(conn)
    logger.info("Schema DDL built ({} chars)", len(schema_ddl))

    # Create LLM client (SSL verify disabled for corporate environments)
    client = AsyncOpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        http_client=httpx.AsyncClient(verify=False),
    )

    # Store shared state
    app.state.settings = settings
    app.state.db_connection = conn
    app.state.schema_ddl = schema_ddl
    app.state.query_generator = QueryGenerator(client, settings.llm_model, schema_ddl)
    app.state.query_executor = QueryExecutor(conn)
    app.state.conversation_manager = ConversationManager()
    app.state.insight_generator = InsightGenerator(client, settings.llm_model)
    app.state.query_cache = QueryCache()

    logger.info("Application ready! Model: {}", settings.llm_model)

    yield

    # Shutdown
    logger.info("Shutting down...")
    cm.close()


app = FastAPI(
    title="Conversational BI Agent",
    description="AI-powered analytics for Instacart data",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
