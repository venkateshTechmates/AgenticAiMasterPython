"""
AgenticRagMultiAgent — FastAPI Application Entry Point

Start the server:
    uvicorn main:app --reload --port 8000

Or via the helper script:
    python main.py
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes.chat import router as chat_router
from api.routes.feedback import router as feedback_router
from api.routes.graph_viz import router as graph_viz_router
from api.routes.health import router as health_router
from api.routes.kb import router as kb_router
from api.routes.sessions import router as sessions_router
from config.settings import settings

logging.basicConfig(
    level=getattr(logging, settings.api_log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    logger.info("=== AgenticRagMultiAgent starting up ===")

    # Load knowledge base into the in-memory vector store
    from knowledge_base.loader import load_knowledge_base
    try:
        load_knowledge_base()
        logger.info("Knowledge base loaded successfully.")
    except Exception as exc:
        logger.error("Failed to load knowledge base: %s", exc)

    # Pre-warm LLM client (creates the Anthropic async client)
    if settings.anthropic_api_key:
        from core.llm import get_llm_client
        get_llm_client()
        logger.info("LLM client initialised (model=%s / %s).",
                    settings.orchestrator_model, settings.agent_model)
    else:
        logger.warning(
            "ANTHROPIC_API_KEY not set — LLM calls will fail. "
            "Set the key in .env before making /v1/chat requests."
        )

    yield  # Application runs here

    logger.info("=== AgenticRagMultiAgent shutting down ===")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AgenticRagMultiAgent",
    description=(
        "Ecommerce Domain Agentic RAG AI System — "
        "8 specialist agents coordinated by an Orchestrator via LangGraph."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS — allow all origins in dev; restrict in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────

app.include_router(health_router)
app.include_router(chat_router)
app.include_router(sessions_router)
app.include_router(feedback_router)
app.include_router(kb_router)
app.include_router(graph_viz_router)


# ── Root ──────────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root():
    return JSONResponse({
        "service": "AgenticRagMultiAgent",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/v1/health",
    })


# ── Dev runner ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        log_level=settings.api_log_level.lower(),
    )
