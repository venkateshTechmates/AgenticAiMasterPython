"""Shared Pydantic models used across agents, RAG, and API layers."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────────────────────

class AgentName(str, Enum):
    ORCHESTRATOR = "orchestrator"
    SEARCH = "search_agent"
    CATALOG = "catalog_agent"
    RECOMMENDATION = "recommendation_agent"
    ORDER = "order_agent"
    SUPPORT = "support_agent"
    PRICING = "pricing_agent"
    FRAUD = "fraud_agent"
    ANALYTICS = "analytics_agent"


class RoutingPlan(str, Enum):
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"


class AgentStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"


# ── RAG Models ────────────────────────────────────────────────────────────────

class Document(BaseModel):
    """A single retrieved chunk from the knowledge base."""
    chunk_id: str
    source_type: str          # product_catalog | policy | faq | order | ...
    source_id: str
    agent_scope: List[str]    # which agents can use this chunk
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    score: float = 0.0        # relevance score after reranking


class RetrievalResult(BaseModel):
    query: str
    documents: List[Document]
    retrieval_latency_ms: float = 0.0


# ── Intent & Routing ──────────────────────────────────────────────────────────

class IntentClassification(BaseModel):
    intent: str
    confidence: float
    agent: AgentName
    slots: Dict[str, Any] = Field(default_factory=dict)


class RoutingDecision(BaseModel):
    classified_intents: List[IntentClassification]
    routing_plan: RoutingPlan
    primary_agents: List[AgentName]
    context_keys: List[str] = Field(default_factory=list)


# ── Agent Communication ───────────────────────────────────────────────────────

class AgentRequest(BaseModel):
    message_id: str = Field(default_factory=lambda: f"msg_{uuid4().hex[:8]}")
    session_id: str
    from_agent: AgentName = AgentName.ORCHESTRATOR
    to_agent: AgentName
    query: str
    context: Dict[str, Any] = Field(default_factory=dict)
    constraints: Dict[str, Any] = Field(default_factory=dict)


class AgentResponse(BaseModel):
    message_id: str
    agent: AgentName
    status: AgentStatus = AgentStatus.SUCCESS
    confidence: float = 1.0
    answer: str = ""
    retrieved_chunks: List[str] = Field(default_factory=list)
    tool_calls: List[str] = Field(default_factory=list)
    reasoning_trace: str = ""
    latency_ms: float = 0.0
    error: Optional[str] = None


# ── Chat API ──────────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str           # user | assistant | system
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str
    user_id: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict)
    stream: bool = True


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    agents_invoked: List[str] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)
    routing_plan: str = ""
    latency_ms: float = 0.0


# ── Feedback ──────────────────────────────────────────────────────────────────

class FeedbackRequest(BaseModel):
    message_id: str
    rating: int = Field(ge=1, le=5)
    helpful: bool = True
    correction: Optional[str] = None


# ── LangGraph State ───────────────────────────────────────────────────────────

class GraphState(BaseModel):
    """State passed between LangGraph nodes."""
    session_id: str = ""
    user_message: str = ""
    user_id: Optional[str] = None
    page_context: str = ""
    chat_history: List[ChatMessage] = Field(default_factory=list)
    routing_decision: Optional[RoutingDecision] = None
    agent_responses: Dict[str, AgentResponse] = Field(default_factory=dict)
    final_answer: str = ""
    sources: List[str] = Field(default_factory=list)
    message_id: str = Field(default_factory=lambda: f"msg_{uuid4().hex[:8]}")
    error: Optional[str] = None
    # Fraud result (always runs, never exposed to user directly)
    fraud_result: Optional[AgentResponse] = None
