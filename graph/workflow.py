"""
LangGraph StateGraph — the wiring that connects orchestration nodes.

Graph topology:
  START
    │
    ▼
classify_intent          ← OrchestratorAgent.classify_intent()
    │
    ▼
invoke_agents            ← OrchestratorAgent.invoke_agents()
    │
    ▼
synthesize_response      ← OrchestratorAgent.synthesize()
    │
    ▼
  END

State object: GraphState (core/models.py)
"""
from __future__ import annotations

from typing import Any, Dict

from langgraph.graph import END, START, StateGraph

from agents.orchestrator import OrchestratorAgent
from core.models import GraphState

# ── Node wrappers ─────────────────────────────────────────────────────────────
# LangGraph nodes receive a dict-like state and return an updated dict.
# We use GraphState as a Pydantic model and convert back and forth.

_orchestrator = OrchestratorAgent()


def _to_state(state_dict: Dict[str, Any]) -> GraphState:
    return GraphState(**state_dict)


def _to_dict(state: GraphState) -> Dict[str, Any]:
    return state.model_dump()


async def _classify_intent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    gs = _to_state(state)
    gs = await _orchestrator.classify_intent(gs)
    return _to_dict(gs)


async def _invoke_agents_node(state: Dict[str, Any]) -> Dict[str, Any]:
    gs = _to_state(state)
    gs = await _orchestrator.invoke_agents(gs)
    return _to_dict(gs)


async def _synthesize_node(state: Dict[str, Any]) -> Dict[str, Any]:
    gs = _to_state(state)
    gs = await _orchestrator.synthesize(gs)
    return _to_dict(gs)


# ── Conditional edge: skip synthesis if error ─────────────────────────────────

def _should_synthesize(state: Dict[str, Any]) -> str:
    gs = GraphState(**state)
    if gs.error:
        return "end_with_error"
    return "synthesize_response"


# ── Graph construction ────────────────────────────────────────────────────────

def build_graph() -> Any:
    """Build and compile the LangGraph StateGraph."""
    builder = StateGraph(dict)  # state type is plain dict for LangGraph compat

    # Register nodes
    builder.add_node("classify_intent", _classify_intent_node)
    builder.add_node("invoke_agents", _invoke_agents_node)
    builder.add_node("synthesize_response", _synthesize_node)

    # Edges
    builder.add_edge(START, "classify_intent")
    builder.add_edge("classify_intent", "invoke_agents")
    builder.add_conditional_edges(
        "invoke_agents",
        _should_synthesize,
        {
            "synthesize_response": "synthesize_response",
            "end_with_error": END,
        },
    )
    builder.add_edge("synthesize_response", END)

    return builder.compile()


# Module-level compiled graph (singleton)
graph = build_graph()


# ── Public entry point ────────────────────────────────────────────────────────

async def run_graph(initial_state: GraphState) -> GraphState:
    """
    Execute the full multi-agent pipeline.

    Parameters
    ----------
    initial_state : GraphState
        Must have at minimum: session_id, user_message, chat_history.

    Returns
    -------
    GraphState with final_answer, sources, agent_responses, and fraud_result populated.
    """
    input_dict = initial_state.model_dump()
    output_dict = await graph.ainvoke(input_dict)
    return GraphState(**output_dict)
