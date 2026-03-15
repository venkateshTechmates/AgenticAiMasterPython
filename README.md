# AgenticRagMultiAgent

> **Ecommerce Domain · Agentic RAG · Multi-Agent System**  
> Production-ready skeleton — LangGraph + Anthropic Claude + Hybrid RAG Pipeline

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](#)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](#)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2-orange)](#)
[![Claude](https://img.shields.io/badge/Anthropic-Claude-purple)](#)

---

## Table of Contents

1. [Overview](#overview)
2. [Features](#features)
3. [Architecture](#architecture)
4. [Specialist Agents](#specialist-agents)
5. [RAG Pipeline](#rag-pipeline)
6. [LangGraph Workflow](#langgraph-workflow)
7. [API Reference](#api-reference)
8. [Session Management](#session-management)
9. [Middleware & Security](#middleware--security)
10. [Knowledge Base](#knowledge-base)
11. [Frontend](#frontend)
12. [Project Structure](#project-structure)
13. [Getting Started](#getting-started)
14. [Configuration](#configuration)
15. [Environment Variables](#environment-variables)
16. [Feature Flags](#feature-flags)
17. [Swapping to Production Backends](#swapping-to-production-backends)
18. [Tech Stack](#tech-stack)
19. [Example Scenarios](#example-scenarios)

---

## Overview

AgenticRagMultiAgent is a fully wired multi-agent AI system for the ecommerce domain. A central **Orchestrator** classifies the user's intent, routes the query to one or more **specialist agents** (in parallel or sequentially), each agent retrieves grounded context from a **hybrid RAG pipeline**, calls Claude with tools, and the Orchestrator **synthesizes** all responses into a single coherent reply.

The entire request lifecycle is driven by a typed **LangGraph StateGraph** and exposed over a **FastAPI** backend with both JSON and **SSE streaming** endpoints. A **React + Vite** frontend provides a live chat UI, agent-invocation badges, source citations, and an interactive graph visualisation of the LangGraph topology.

---

## Features

| # | Feature | Details |
|---|---------|---------|
| 1 | **Multi-Agent Orchestration** | Intent classification fans out to the right specialist agents; independent intents run in parallel via `asyncio.gather` |
| 2 | **Hybrid RAG Pipeline** | 4-stage: Query Rewriter → Dense + BM25 Retrieval (RRF fusion) → Keyword Reranker → Context Assembler |
| 3 | **LangGraph StateGraph** | 3-node deterministic graph (`classify_intent → invoke_agents → synthesize_response`) with typed `GraphState` |
| 4 | **Streaming SSE** | Token-by-token streaming via Server-Sent Events + standard JSON endpoint |
| 5 | **In-Memory Session Store** | 2-hour TTL, full conversation history, context key/value store — swappable to Redis with zero code changes |
| 6 | **Fraud Agent (Shadow Mode)** | Runs silently on every request; flags suspicious transactions without blocking the user response |
| 7 | **Tiered Rate Limiting** | Token-bucket middleware per-IP / per-key: free (10/min) → shopper (60) → merchant (200) → internal (1 000) |
| 8 | **Graph Visualisation** | `GET /v1/graph/topology` returns enriched JSON + Mermaid string; React Flow renders it interactively |
| 9 | **KB Hot-Reload** | `POST /v1/kb/ingest` reloads seed data into the vector store in the background without server restart |
| 10 | **LangSmith Tracing** | Optional end-to-end trace collection via `LANGCHAIN_TRACING_V2=true` |
| 11 | **React Frontend** | Chat UI with live streaming, agent badges, source citations, Mermaid/React Flow graph panel |
| 12 | **Structured Logging** | Timestamped levelled logs on every request, agent invocation, and RAG stage |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        React Frontend                           │
│   Chat UI · Agent Badges · Source Citations · Graph Viz         │
└─────────────────────┬───────────────────────────────────────────┘
                      │  POST /v1/chat  or  SSE /v1/chat/stream
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI  (main.py)                           │
│   RateLimitMiddleware · LoggingMiddleware · AuthMiddleware       │
│   Routes: /v1/chat  /v1/sessions  /v1/health                   │
│           /v1/feedback  /v1/kb  /v1/graph/topology              │
└─────────────────────┬───────────────────────────────────────────┘
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                LangGraph  StateGraph                            │
│                                                                 │
│  START                                                          │
│    ▼                                                            │
│  classify_intent ──▶ OrchestratorAgent  (claude-sonnet-4-5)    │
│    │                   intent → RoutingDecision                 │
│    ▼                                                            │
│  invoke_agents   ──▶ asyncio.gather(agent_a, agent_b, …)       │
│    │                 FraudAgent always runs in background       │
│    │   Each agent:                                              │
│    │     ├─ run_rag_pipeline(query)                             │
│    │     │     Query Rewriter → HybridRetriever (RRF)          │
│    │     │     Reranker → ContextAssembler                     │
│    │     └─ Claude (claude-haiku-4-5) + tools                  │
│    ▼                                                            │
│  synthesize_response ──▶ OrchestratorAgent merges responses     │
│    ▼                                                            │
│  END ──▶ ChatResponse / SSE stream                             │
└─────────────────────────────────────────────────────────────────┘
```

### Core Data Models (`core/models.py`)

| Model | Purpose |
|-------|---------|
| `GraphState` | Full LangGraph state passed between all three nodes |
| `ChatRequest` | Incoming API request (`message`, `session_id`, `user_id`, `context`) |
| `ChatResponse` | Final API response (answer, agents invoked, sources, timing) |
| `RoutingDecision` | List of `IntentClassification` + routing plan (parallel/sequential) |
| `AgentRequest` | Message dispatched from Orchestrator to a specialist agent |
| `AgentResponse` | Structured result from a specialist agent |
| `Document` | Single RAG chunk with score, `agent_scope`, and metadata |

---

## Specialist Agents

Eight agents live in `agents/`. Each extends `BaseAgent` (`agents/base.py`) which provides:
- `run(request)` — main entry point called by Orchestrator
- `_run_rag(query)` — calls `run_rag_pipeline()` scoped to this agent's `agent_scope`
- `_call_llm(prompt, context)` — calls Claude with the agent's system prompt + RAG context
- `_dispatch_tool(name, args)` — delegates to the appropriate module under `tools/`

| Agent | Intent Scope | Key Tools |
|-------|-------------|-----------|
| **SearchAgent** | `product_search`, `add_to_cart`, `trending_products` | `semantic_search`, `filter_products`, `get_trending` |
| **CatalogAgent** | `product_detail_question`, `availability_check`, `product_comparison`, `warranty_inquiry` | `get_product_details`, `check_inventory`, `compare_products` |
| **RecommendationAgent** | `personalized_rec`, `complementary_item` | `get_personalized_recs`, `get_similar_products`, `get_bundle_suggestions` |
| **OrderAgent** | `order_tracking`, `order_modification`, `return_initiation`, `refund_status` | `get_order_status`, `get_tracking_info`, `initiate_return`, `cancel_order` |
| **SupportAgent** | `checkout_help`, `payment_issue`, `account_access`, `general_support`, `return_policy`, `shipping_policy` | `create_support_ticket`, `escalate_to_human`, `send_notification` |
| **PricingAgent** | `price_inquiry`, `price_history`, `coupon_validation` | `get_current_price`, `validate_coupon`, `apply_loyalty_points` |
| **FraudAgent** | *(always runs — shadow mode)* | `score_transaction_risk`, `flag_order_for_review` |
| **AnalyticsAgent** | `sales_report`, `inventory_status`, `conversion_analysis` | `run_analytics_query`, `get_sales_summary`, `get_inventory_health` |

### Intent → Agent Map (27 intents, `orchestrator.py`)

Routing plan is **`parallel`** when intents are independent, **`sequential`** when one depends on another (e.g. order lookup before return initiation). Minimum confidence threshold: **0.6** — intents below this are discarded.

---

## RAG Pipeline

Every specialist agent calls `run_rag_pipeline(query, agent_scope)` before generating a response (`rag/pipeline.py`).

```
1. Query Rewriter
   ├─ Lowercase + strip punctuation
   ├─ Remove 50 common stop words
   ├─ Expand abbreviations (waterproof, rec, promo, …)
   └─ Returns cleaned query string

2. HybridRetriever  (rag/retriever.py)
   ├─ Dense path: cosine similarity via InMemoryVectorStore (numpy)
   │   Embedder: deterministic hash-based → swap for OpenAI/Cohere
   ├─ Sparse path: BM25Okapi (rank-bm25)
   ├─ Both paths filtered by agent_scope tag on each chunk
   └─ RRF fusion: score(d) = Σ 1/(k + rank_i(d)), k=60

3. Reranker  (rag/reranker.py)
   ├─ Keyword-overlap scorer against rewritten query
   └─ Returns top-N docs (RERANK_TOP_N, default 5)

4. Context Assembler  (rag/context_assembler.py)
   ├─ Deduplication by chunk_id
   ├─ Citation labels [1], [2] … appended to each chunk
   ├─ Token budget enforcement (truncates lowest-score chunks)
   └─ Returns assembled context string + source list
```

---

## LangGraph Workflow

`graph/workflow.py` builds a `StateGraph` with three nodes and one conditional edge:

```
START → classify_intent → invoke_agents → synthesize_response → END
                                │ (error?)
                                └──────────────────────────────→ END
```

State is a plain `dict` at the LangGraph boundary, cast to/from `GraphState` (Pydantic) inside each node wrapper. The compiled graph is exposed as `graph` for the topology endpoint and imported by `run_graph()` used by the chat routes.

---

## API Reference

### `POST /v1/chat` — Standard JSON

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Do you have waterproof hiking boots under $150?",
    "session_id": "ses_abc123",
    "user_id": "u_12345",
    "context": {"page_context": "category:footwear"}
  }'
```

**Response `200 OK`:**
```json
{
  "response": "We have the Osprey Ultralight Boots at $129.99 — waterproof, ⭐ 4.7 …",
  "session_id": "ses_abc123",
  "message_id": "msg_1a2b3c",
  "agents_invoked": ["search_agent"],
  "sources": [{"title": "Product: Osprey Ultralight Boots", "chunk_id": "prod_007_0"}],
  "routing_plan": "parallel",
  "processing_time_ms": 1380
}
```

### `POST /v1/chat/stream` — Server-Sent Events

```bash
curl -N -X POST http://localhost:8000/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Where is order #8892?", "user_id": "u_12345"}'
```

**Stream events:**
```
event: start          data: {"session_id":"ses_xyz","message_id":"msg_001"}
event: agent_routing  data: {"agents":["order_agent"],"routing_plan":"parallel"}
event: token          data: {"text":"Your order "}
event: token          data: {"text":"#8892 shipped on March 10 via FedEx…"}
event: sources        data: [{"title":"Order #8892","chunk_id":"order_8892_0"}]
event: done           data: {"processing_time_ms":950}
```

### Sessions

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/v1/sessions/{id}` | Session metadata + message count |
| `PATCH` | `/v1/sessions/{id}` | Update context key/values |
| `DELETE` | `/v1/sessions/{id}` | Delete session and history |

### Health

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/v1/health` | System health (uptime, KB size, session count) |
| `GET` | `/v1/agents/health` | All 8 agents + RAG pipeline status |

### Feedback — `POST /v1/feedback`

```json
{"session_id": "ses_abc", "message_id": "msg_001", "rating": 5, "helpful": true, "comment": "Great!"}
```

### Knowledge Base (Admin — `X-Internal-Key` header required)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/v1/kb/ingest` | Hot-reload KB from seed data |
| `GET` | `/v1/kb/status` | Chunks indexed + last ingestion info |
| `POST` | `/v1/kb/query` | Debug retrieval for a raw query |

### Graph Topology — `GET /v1/graph/topology`

Returns nodes with `{id, emoji, label, group}`, edge list, and a full **Mermaid** diagram string.

---

## Session Management

`core/session.py` — `BaseSessionStore` ABC with two implementations:

| Backend | `SESSION_BACKEND` | Notes |
|---------|------------------|-------|
| `InMemorySessionStore` | `memory` (default) | Single-process; no persistence across restarts |
| `RedisSessionStore` | `redis` | Implement the ABC; factory auto-selects |

Sessions expire after `SESSION_TTL_SECONDS` from `last_activity` and are lazily evicted on next access.

---

## Middleware & Security

### RateLimitMiddleware
In-memory token-bucket per `(client_ip, tier)`. Tier read from `X-API-Tier` header.

| Tier | Req / 60 s |
|------|-----------|
| `free` | 10 |
| `shopper` | 60 |
| `merchant` | 200 |
| `internal` | 1 000 |

Returns `429 Too Many Requests` with `Retry-After` header. Disable: `RATE_LIMIT_ENABLED=false`.

### LoggingMiddleware
Structured log line per request: method, path, status code, latency.

### AuthMiddleware (stub)
JWT validation hook — passthrough until `SECRET_KEY` is configured. KB admin routes enforce `X-Internal-Key` header.

### CORS
`CORSMiddleware` with allow-all origins in development (configure `CORS_ORIGINS` for production).

---

## Knowledge Base

Seed data at `knowledge_base/seed_data/`, loaded at startup by `knowledge_base/loader.py`.

| File | Contents |
|------|----------|
| `products.json` | 8 products (SKU, price, category, rating, description) |
| `policies.json` | 6 policies (returns, shipping, warranty, privacy, …) |
| `faqs.json` | 8 FAQs (common customer questions + answers) |
| `orders.json` | 3 mock orders for user `u_12345` |
| `promotions.json` | 4 promo codes with conditions and discount values |

**Loading pipeline:**
```
JSON files → loader.py (parse) → chunker.py (sliding-window, agent_scope tags)
  → embedder.py (hash embeddings → numpy) → InMemoryVectorStore
  → BM25Index (built from same chunks)
```

---

## Frontend

`frontend/` — React 18 + Vite SPA.

| Component | Purpose |
|-----------|---------|
| `App.jsx` | Root layout, Chat / Graph view routing |
| `Chat.jsx` | Chat interface — sends requests, renders SSE stream token-by-token |
| `MessageBubble.jsx` | Markdown messages (`react-markdown` + `remark-gfm`) |
| `AgentBadge.jsx` | Colour-coded badge for each invoked agent |
| `SourcesList.jsx` | Expandable RAG source citations |
| `FlowTrace.jsx` | LangGraph execution path for the last request |
| `ReactFlowGraph.jsx` | Interactive React Flow canvas of the graph topology |
| `MermaidGraph.jsx` | Static Mermaid fallback diagram |
| `FlowNodes.jsx` | Custom React Flow node renderers per agent group |
| `GraphNode.jsx` | Single node with emoji + label |
| `hooks/useGraphTopology.js` | Fetches `/v1/graph/topology` and reformats for React Flow |
| `utils/sse.js` | SSE client — parses `event:` / `data:` lines, exposes typed callbacks |
| `utils/layoutGraph.js` | Dagre auto-layout for React Flow nodes |

Vite proxies all `/v1/*` requests to `http://localhost:8000` (see `vite.config.js`).

---

## Project Structure

```
AgenticRagMultiAgent/
│
├── main.py                          # FastAPI app — startup, routers, middleware
├── requirements.txt
├── .env.example
├── .gitignore
│
├── config/
│   └── settings.py                  # Pydantic-settings — all env vars + feature flags
│
├── core/
│   ├── models.py                    # Pydantic models (GraphState, ChatRequest, …)
│   ├── session.py                   # InMemorySessionStore + BaseSessionStore ABC
│   └── llm.py                       # Anthropic client wrapper
│
├── rag/
│   ├── pipeline.py                  # run_rag_pipeline() — main RAG entry point
│   ├── embedder.py                  # Hash-based embeddings (swap for OpenAI/Cohere)
│   ├── vector_store.py              # InMemoryVectorStore — numpy cosine similarity
│   ├── retriever.py                 # HybridRetriever — dense + BM25 + RRF
│   ├── reranker.py                  # Keyword-overlap reranker
│   ├── context_assembler.py         # Dedup, citations, token budget
│   └── chunker.py                   # Sliding-window text chunker
│
├── knowledge_base/
│   ├── loader.py                    # JSON → chunks → vector store at startup
│   └── seed_data/
│       ├── products.json
│       ├── policies.json
│       ├── faqs.json
│       ├── orders.json
│       └── promotions.json
│
├── agents/
│   ├── base.py                      # BaseAgent (run, RAG, LLM call, tool dispatch)
│   ├── orchestrator.py              # classify_intent, invoke_agents, synthesize
│   ├── search_agent.py
│   ├── catalog_agent.py
│   ├── recommendation_agent.py
│   ├── order_agent.py
│   ├── support_agent.py
│   ├── pricing_agent.py
│   ├── fraud_agent.py
│   └── analytics_agent.py
│
├── tools/
│   ├── search_tools.py
│   ├── catalog_tools.py
│   ├── order_tools.py
│   ├── support_tools.py
│   ├── pricing_tools.py
│   ├── recommendation_tools.py
│   ├── fraud_tools.py
│   └── analytics_tools.py
│
├── graph/
│   └── workflow.py                  # LangGraph StateGraph (build_graph, run_graph)
│
├── api/
│   ├── middleware.py                # RateLimitMiddleware, LoggingMiddleware, AuthMiddleware
│   └── routes/
│       ├── chat.py                  # POST /v1/chat  +  POST /v1/chat/stream (SSE)
│       ├── sessions.py              # GET / PATCH / DELETE /v1/sessions/{id}
│       ├── health.py                # GET /v1/health  +  GET /v1/agents/health
│       ├── feedback.py              # POST /v1/feedback
│       ├── kb.py                    # POST /v1/kb/ingest  +  GET /v1/kb/status
│       └── graph_viz.py             # GET /v1/graph/topology
│
└── frontend/
    ├── package.json
    ├── vite.config.js               # Dev proxy /v1 → localhost:8000
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── components/              # Chat, MessageBubble, AgentBadge, SourcesList,
        │                            # FlowTrace, ReactFlowGraph, MermaidGraph, …
        ├── hooks/
        │   └── useGraphTopology.js
        └── utils/
            ├── sse.js
            └── layoutGraph.js
```

---

## Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- An [Anthropic API key](https://console.anthropic.com/)

### 1 — Clone & virtualenv

```bash
git clone https://github.com/your-org/AgenticRagMultiAgent.git
cd AgenticRagMultiAgent

python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 2 — Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3 — Configure `.env`

```bash
cp .env.example .env
# Set ANTHROPIC_API_KEY=sk-ant-...
```

### 4 — Start the backend

```bash
uvicorn main:app --reload --port 8000
# or: python main.py
```

Interactive docs → **http://localhost:8000/docs**

### 5 — Start the frontend

```bash
cd frontend
npm install
npm run dev     # http://localhost:3000
```

### Smoke test

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me your best running shoes", "user_id": "u_test"}'
```

---

## Configuration

All settings managed by `config/settings.py` (Pydantic-settings). Reads from `.env` file or real environment variables.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | *(required)* | Anthropic API key |
| `ORCHESTRATOR_MODEL` | `claude-sonnet-4-5` | Model for intent classification & synthesis |
| `AGENT_MODEL` | `claude-haiku-4-5` | Model for specialist agents |
| `RETRIEVAL_TOP_K` | `20` | Candidate docs from dense + sparse retrieval each |
| `RERANK_TOP_N` | `5` | Final docs passed to LLM after reranking |
| `EMBEDDING_DIM` | `384` | Vector dimension |
| `SESSION_BACKEND` | `memory` | `memory` or `redis` |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection (when backend=redis) |
| `SESSION_TTL_SECONDS` | `7200` | Session expiry from last activity |
| `API_HOST` | `0.0.0.0` | Bind address |
| `API_PORT` | `8000` | HTTP port |
| `API_LOG_LEVEL` | `info` | `debug` / `info` / `warning` / `error` |
| `SECRET_KEY` | `change-me-in-production` | KB admin endpoint auth (`X-Internal-Key`) |
| `RATE_LIMIT_ENABLED` | `true` | Toggle rate limiting |
| `LANGCHAIN_TRACING_V2` | `false` | Enable LangSmith tracing |
| `LANGCHAIN_API_KEY` | `` | LangSmith API key |
| `LANGCHAIN_PROJECT` | `agentic-rag-multi-agent` | LangSmith project name |
| `LANGCHAIN_ENDPOINT` | `https://api.smith.langchain.com` | LangSmith endpoint |

---

## Feature Flags

| Flag | Default | Effect |
|------|---------|--------|
| `FRAUD_AGENT_SHADOW_MODE` | `true` | Fraud agent results logged but never surfaced to the user |
| `MULTIMODAL_SEARCH_ENABLED` | `false` | Reserved for image-based product search |
| `LONG_TERM_MEMORY_ENABLED` | `false` | Reserved for cross-session user memory |
| `RATE_LIMIT_ENABLED` | `true` | Set `false` to disable for local development |

---

## Swapping to Production Backends

### Vector Store → Pinecone / Weaviate / pgvector
Implement `add_documents(chunks)` + `search(query_vec, top_k, agent_scope)` in a new class and update `get_vector_store()` in `rag/vector_store.py` to branch on a `VECTOR_BACKEND` env var.

### Embeddings → OpenAI / Cohere / local model
Replace `_hash_embed()` in `rag/embedder.py`. Signature: `embed(text: str) → np.ndarray` remains the same.

### Session Store → Redis
Set `SESSION_BACKEND=redis` + `REDIS_URL`. Implement `RedisSessionStore(BaseSessionStore)` in `core/session.py` — zero agent code changes.

### Reranker → Cohere / cross-encoder
Replace keyword scorer in `rag/reranker.py` with `cohere.rerank()` or `CrossEncoder`. Public signature `rerank(query, documents, top_n) → List[Document]` is unchanged.

### LLM → OpenAI / Gemini / other
`core/llm.py` wraps the Anthropic client. Swap for any provider implementing `complete(prompt, system, model) → str`.

---

## Tech Stack

### Backend

| Package | Version | Role |
|---------|---------|------|
| `fastapi` | ≥0.115 | REST API + SSE streaming |
| `uvicorn[standard]` | ≥0.32 | ASGI server |
| `langgraph` | ≥0.2 | Multi-agent StateGraph orchestration |
| `langchain-anthropic` | ≥0.3 | LangChain ↔ Anthropic bridge |
| `anthropic` | ≥0.40 | Claude SDK |
| `pydantic` | ≥2.10 | Data validation |
| `pydantic-settings` | ≥2.7 | Env-based configuration |
| `numpy` | ≥1.26 | Dense vector ops |
| `rank-bm25` | ≥0.2.2 | BM25 sparse retrieval |
| `sse-starlette` | ≥2.1 | Server-Sent Events |
| `tenacity` | ≥9.0 | LLM call retry logic |
| `structlog` | ≥24.4 | Structured logging |
| `httpx` | ≥0.28 | Async HTTP client |

### Frontend

| Package | Version | Role |
|---------|---------|------|
| `react` | ^18.3 | UI library |
| `vite` | ^6.4 | Build tool + dev server |
| `@xyflow/react` | ^12.10 | Interactive graph canvas |
| `dagre` | ^0.8.5 | Graph auto-layout |
| `mermaid` | ^11.12 | Static diagram rendering |
| `react-markdown` | ^9.0 | Markdown in chat messages |
| `remark-gfm` | ^4.0 | GitHub Flavoured Markdown |

---

## Example Scenarios

### Product Discovery
```
User    → "Show me winter jackets under $200 with 4+ stars"
Routing → SearchAgent (parallel)
Tools   → semantic_search + filter_products(price_max=200, min_rating=4)
Answer  → "Patagonia R1 Air Full-Zip Fleece — $149 · ⭐ 4.8 · In stock [1]"
```

### Order Tracking + Support Escalation
```
User          → "My order #8892 is a week late, I need help"
Routing       → OrderAgent → SupportAgent (sequential)
OrderAgent    → get_order_status(#8892) + get_tracking_info(#8892)
SupportAgent  → create_support_ticket(priority=high)
FraudAgent    → (shadow) risk_score=0.12, no flag
Answer        → "Your order is delayed due to weather. Ticket #T-4421 opened…"
```

### Coupon Validation
```
User    → "Does SAVE20 work on the NutriBullet?"
Routing → PricingAgent (parallel)
Tools   → validate_coupon("SAVE20") + get_current_price("SKU-1002")
Answer  → "SAVE20 gives 20% off → $63.99 (sale price $59.99 is better — we'll apply that)"
```

### Personalised Recommendations
```
User    → "Based on my orders, what else might I like?"
Routing → RecommendationAgent
RAG     → orders.json + products.json chunks
Tools   → get_personalized_recs(user_id="u_12345")
Answer  → "Given your Osprey bag purchase, you might like the HydroFlask 32oz…"
```

---

## License

MIT — see [LICENSE](LICENSE) for details.
