"""
LangGraph Assembly & Compilation for KrushiVerse-AI.

Wired with cyclic arbitration, conditional safety guardrails,
state checkpointing, and async execution.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph

from core.agents.langgraph_orchestrator.checkpointer import (
    CheckpointerFactory,
    SessionIdentityMismatchError,
    make_thread_id,
    verify_session_identity,
)
from core.agents.langgraph_orchestrator.nodes import (
    node_agent_dispatch,
    node_clarify,
    node_conflict_arbiter,
    node_constraint_loop,
    node_decg_retrieval,
    node_intent_decompose,
    node_output_guard,
    node_safety_firewall,
    node_sanitize,
    node_synthesizer,
    node_telemetry_audit,
    node_vernacular_entity,
)
from core.agents.langgraph_orchestrator.state import AgriState

logger = logging.getLogger("AgriGraph")

DB_DIR = Path("data/checkpoints")
DB_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_DB_PATH = DB_DIR / "agent_state.db"


def route_after_sanitize(state: AgriState) -> str:
    """If critical prompt injection or lethal misuse is detected, jump to synthesis."""
    violations = state.get("safety_violations") or []
    for v in violations:
        if isinstance(v, dict) and v.get("severity") == "CRITICAL":
            return "node_synthesizer"
    return "node_vernacular_entity"


def route_after_intent(state: AgriState) -> str:
    """Route to clarification if ambiguous, or proceed to DECG retrieval."""
    if state.get("clarification_prompt"):
        return "node_clarify"
    return "node_decg_retrieval"


def route_after_conflict(state: AgriState) -> str:
    """Cyclic edge: if agronomic conflict exists and budget permits, enter constraint loop."""
    conflicts = state.get("conflicts") or []
    hop_count = state.get("hop_count", 0)
    max_hops = state.get("max_hops", 3)

    if conflicts and hop_count < max_hops:
        return "node_constraint_loop"
    return "node_safety_firewall"


def build_agri_graph(checkpointer: Optional[Any] = None) -> Any:
    """Builds and compiles the full cyclic AgriStateGraph with post-synthesis firewall."""
    workflow = StateGraph(AgriState)

    # 1. Add Nodes
    workflow.add_node("node_sanitize", node_sanitize)
    workflow.add_node("node_vernacular_entity", node_vernacular_entity)
    workflow.add_node("node_intent_decompose", node_intent_decompose)
    workflow.add_node("node_clarify", node_clarify)
    workflow.add_node("node_decg_retrieval", node_decg_retrieval)
    workflow.add_node("node_agent_dispatch", node_agent_dispatch)
    workflow.add_node("node_conflict_arbiter", node_conflict_arbiter)
    workflow.add_node("node_constraint_loop", node_constraint_loop)
    workflow.add_node("node_safety_firewall", node_safety_firewall)
    workflow.add_node("node_synthesizer", node_synthesizer)
    workflow.add_node("node_output_guard", node_output_guard)
    workflow.add_node("node_telemetry_audit", node_telemetry_audit)

    # 2. Set Entry Point
    workflow.set_entry_point("node_sanitize")

    # 3. Add Conditional & Direct Edges
    workflow.add_conditional_edges(
        "node_sanitize",
        route_after_sanitize,
        {
            "node_synthesizer": "node_synthesizer",
            "node_vernacular_entity": "node_vernacular_entity",
        },
    )

    workflow.add_edge("node_vernacular_entity", "node_intent_decompose")

    workflow.add_conditional_edges(
        "node_intent_decompose",
        route_after_intent,
        {
            "node_clarify": "node_clarify",
            "node_decg_retrieval": "node_decg_retrieval",
        },
    )

    workflow.add_edge("node_clarify", "node_telemetry_audit")
    workflow.add_edge("node_decg_retrieval", "node_agent_dispatch")
    workflow.add_edge("node_agent_dispatch", "node_conflict_arbiter")

    workflow.add_conditional_edges(
        "node_conflict_arbiter",
        route_after_conflict,
        {
            "node_constraint_loop": "node_constraint_loop",
            "node_safety_firewall": "node_safety_firewall",
        },
    )

    workflow.add_edge("node_constraint_loop", "node_safety_firewall")
    workflow.add_edge("node_safety_firewall", "node_synthesizer")
    workflow.add_edge("node_synthesizer", "node_output_guard")
    workflow.add_edge("node_output_guard", "node_telemetry_audit")
    workflow.add_edge("node_telemetry_audit", END)

    # 4. Compile with Checkpointer (MemorySaver provides fully async-compatible checkpointing)
    if checkpointer is None:
        checkpointer = CheckpointerFactory.create_memory_saver()

    app = workflow.compile(checkpointer=checkpointer)
    return app


# Global compiled instance
_compiled_app: Optional[Any] = None


def get_agri_graph_app() -> Any:
    global _compiled_app
    if _compiled_app is None:
        _compiled_app = build_agri_graph()
    return _compiled_app


async def run_agri_graph(
    query: str,
    session_id: Optional[str] = None,
    language: Optional[str] = None,
    farm_profile: Optional[Dict[str, Any]] = None,
    farmer_id: str = "FARM_101",
    tenant_id: str = "default",
    run_timeout_sec: float = 120.0,
    options: Optional[Dict[str, Any]] = None,
    checkpointer: Optional[Any] = None,
) -> Dict[str, Any]:
    """Primary asynchronous runner for the LangGraph orchestrator.

    The whole-graph timeout bounds pathological stalls on top of per-node timeouts.
    Enforces multi-tenant session isolation and post-synthesis safety validation.
    """
    if checkpointer is not None:
        app = build_agri_graph(checkpointer=checkpointer)
    else:
        app = get_agri_graph_app()

    sid = session_id or f"sess_{uuid4().hex[:10]}"
    thread_id = make_thread_id(tenant_id, farmer_id, sid)

    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 15,
    }

    # Verify session identity if checkpointer has existing state for this thread
    if hasattr(app, "get_state"):
        try:
            prior_snapshot = app.get_state(config)
            if prior_snapshot and prior_snapshot.values:
                verify_session_identity(
                    prior_snapshot.values,
                    requested_farmer_id=farmer_id,
                    requested_tenant_id=tenant_id,
                )
        except SessionIdentityMismatchError:
            raise
        except Exception as e:
            logger.debug("Checkpointer prior state inspection skipped: %s", e)

    safe_query = str(query) if query is not None else ""
    opts = dict(options or {})
    opts.setdefault("deadline_monotonic", time.monotonic() + run_timeout_sec)

    initial_state: AgriState = {
        "session_id": sid,
        "tenant_id": tenant_id,
        "farmer_id": farmer_id,
        "language": language or "mr",
        "farm_profile": farm_profile or {},
        "options": opts,
        "raw_query": safe_query,
        "sanitized_query": safe_query,
        "entities": {},
        "intents": [],
        "subtasks": [],
        "retrieved_context": {},
        "citations": [],
        "agent_outputs": {},
        "conflicts": [],
        "actions": [],
        "clarification_prompt": None,
        "safety_violations": [],
        "hop_count": 0,
        "max_hops": 3,
        "final_answer": "",
        "grounded": False,
        "execution_status": "SUCCESS",
        "trace_events": [],
        "latency_ms": 0.0,
        "extra_metadata": {},
    }

    try:
        final_state = await asyncio.wait_for(
            app.ainvoke(initial_state, config=config),
            timeout=run_timeout_sec,
        )
        return final_state
    except SessionIdentityMismatchError:
        raise
    except Exception as e:
        logger.error("LangGraph execution encountered critical failure: %s", e, exc_info=True)
        fallback_msg = (
            "प्रणालीमध्ये तांत्रिक अडचण आली आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा."
            if (language or "mr") == "mr"
            else "सिस्टम में तकनीकी त्रुटि आई है। कृपया कुछ समय बाद पुनः प्रयास करें।"
            if language == "hi"
            else "A system error occurred. Please try again shortly."
        )
        return {
            "session_id": sid,
            "tenant_id": tenant_id,
            "farmer_id": farmer_id,
            "final_answer": fallback_msg,
            "grounded": False,
            "execution_status": "ERROR",
            "trace_events": [{"node": "ERROR_HANDLER", "error": str(e)}],
            "latency_ms": 0.0,
            "agent_outputs": {},
            "conflicts": [],
            "actions": [],
            "safety_violations": [],
            "hop_count": 0,
            "citations": [],
        }
