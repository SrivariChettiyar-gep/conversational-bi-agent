from __future__ import annotations

import json
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Provider
    llm_api_key: str = "your_api_key_here"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "llama-3.3-70b-versatile"

    # Database
    db_path: str = "./data/instacart.duckdb"
    db_memory_limit: str = "4GB"
    db_threads: int = 4

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = '["http://localhost:5173"]'
    query_timeout_seconds: int = 30
    max_result_rows: int = 500
    log_level: str = "INFO"

    # Session
    max_conversation_turns: int = 10

    # Security
    max_query_length: int = 1000

    @property
    def cors_origins_list(self) -> list[str]:
        return json.loads(self.cors_origins)

    @property
    def data_dir(self) -> str:
        return str(Path(self.db_path).parent)


settings = Settings()
