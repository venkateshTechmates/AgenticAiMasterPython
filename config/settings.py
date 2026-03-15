from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application configuration loaded from env / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── LLM ──────────────────────────────────────────────────────────────────
    anthropic_api_key: str = ""
    orchestrator_model: str = "claude-sonnet-4-5"
    agent_model: str = "claude-haiku-4-5"

    # ── RAG ──────────────────────────────────────────────────────────────────
    retrieval_top_k: int = 20
    rerank_top_n: int = 5
    embedding_dim: int = 384

    # ── Session ───────────────────────────────────────────────────────────────
    session_backend: str = "memory"
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 7200

    # ── API ───────────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_log_level: str = "info"
    secret_key: str = "change-me-in-production"

    # ── LangSmith (optional tracing) ────────────────────────────────────────
    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "agentic-rag-multi-agent"
    langchain_endpoint: str = "https://api.smith.langchain.com"

    # ── Feature flags ─────────────────────────────────────────────────────────
    fraud_agent_shadow_mode: bool = True
    multimodal_search_enabled: bool = False
    long_term_memory_enabled: bool = False
    rate_limit_enabled: bool = True


settings = Settings()
