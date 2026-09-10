"""
LangGraph Assembly, Routing & Compilation for KrushiVerse-AI.

Wired with:
1. Entry turn-reset & P0 sanitizer routing.
2. Send() map-reduce fan-out from planner to DECG and specialist tool workers.
3. Static edge from node_clarify -> node_planner for resume loop.
4. Bounded cyclic constraint arbitration (replan_count < 2, recursion_limit=25).
5. Post-synthesis output firewall guardrail.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Union
from uuid import uuid4

from langgraph.graph import END, StateGraph
from langgraph.types import Send

from core.agents.langgraph_orchestrator.checkpointer import (
    CheckpointerFactory,
    DEFAULT_DB_PATH as CHECKPOINT_DB_PATH,
)
from core.agents.langgraph_orchestrator.constraint import (
    node_constraint_solver,
    route_after_solver,
)
from core.agents.langgraph_orchestrator.nodes import (
    node_agent_dispatch,
    node_clarify,
    node_conflict_arbiter,
    node_constraint_loop,
    node_decg_retrieval,
    node_intent_decompose,
    node_join_tools,
    node_output_guard,
    node_safety_firewall,
    node_sanitize,
    node_synthesizer,
    node_telemetry_audit,
    node_tool_worker,
    node_turn_reset,
    node_vernacular_entity,
)
from core.agents.langgraph_orchestrator.planner_node import node_planner
from core.agents.langgraph_orchestrator.runner import GraphOutcome, run_agri_graph
from core.agents.langgraph_orchestrator.state import (
    AgriState,
    DecgInput,
    GraphPrincipal,
    GraphRunContext,
    RequestOptions,
    ToolWorkerInput,
)

logger = logging.getLogger("AgriGraph")


def route_after_sanitize(state: AgriState) -> str:
    """If critical prompt injection or lethal misuse is detected, jump to synthesis."""
    violations = state.get("safety_violations") or []
    for v in violations:
        if isinstance(v, dict) and v.get("severity") == "CRITICAL":
            return "node_synthesizer"
    return "node_vernacular_entity"


def _decg_packet(state: AgriState) -> DecgInput:
    """Creates a scoped DecgInput packet for node_decg_retrieval."""
    opts = state.get("options") or {}
    return {
        "sanitized_query": state.get("sanitized_query") or state.get("raw_query") or "",
        "farm_profile": state.get("farm_profile") or {"known": False},
        "enable_web": opts.get("enable_web") is not False,
        "deadline_monotonic": opts.get("deadline_monotonic"),
        "language": state.get("language") or "mr",
        "token_budget": 1200,
        "decg_route_hint": (state.get("extra_metadata") or {}).get("decg_route_hint"),
    }


def route_after_planner(state: AgriState) -> Union[str, List[Send]]:
    """
    Evaluates planner decisions:
    1. Returns 'node_clarify' if clarification is required.
    2. Otherwise returns list[Send] fanning out to node_decg_retrieval and selected tools.
    """
    if state.get("clarification_prompt") or (state.get("extra_metadata") or {}).get("need_clarification"):
        return "node_clarify"

    sends: List[Send] = [Send("node_decg_retrieval", _decg_packet(state))]
    opts = state.get("options") or {}
    selected = state.get("selected_tools") or []

    for name in selected:
        worker_input: ToolWorkerInput = {
            "tool": name,
            "payload": {
                "query": state.get("sanitized_query") or state.get("raw_query") or "",
                "entities": state.get("entities") or {},
                "intents": list(state.get("intents") or []),
            },
            "constraints": state.get("conflicts") or [],
            "deadline_monotonic": opts.get("deadline_monotonic"),
            "language": state.get("language") or "mr",
            "farm_profile": state.get("farm_profile") or {"known": False},
            "enable_live_feeds": bool(opts.get("enable_live_feeds", True)),
            "enable_web": opts.get("enable_web") is not False,
        }
        sends.append(Send("node_tool_worker", worker_input))

    return sends


def route_after_conflict(state: AgriState) -> str:
    """Cyclic edge: if agronomic conflict exists and budget permits, enter constraint loop."""
    conflicts = state.get("conflicts") or []
    replan_count = state.get("replan_count")
    if replan_count is None:
        replan_count = state.get("hop_count", 0)

    max_replans = state.get("max_replans")
    if max_replans is None:
        max_replans = state.get("max_hops", 2)

    if conflicts and replan_count < max_replans:
        return "node_constraint_loop"
    return "node_safety_firewall"


def build_agri_graph(checkpointer: Optional[Any] = None) -> Any:
    """Builds and compiles the full cyclic AgriStateGraph."""
    workflow = StateGraph(AgriState, context_schema=GraphRunContext)

    # 1. Add Nodes
    workflow.add_node("node_turn_reset", node_turn_reset)
    workflow.add_node("node_sanitize", node_sanitize)
    workflow.add_node("node_vernacular_entity", node_vernacular_entity)
    workflow.add_node("node_planner", node_planner)
    workflow.add_node("node_clarify", node_clarify)
    workflow.add_node("node_decg_retrieval", node_decg_retrieval)
    workflow.add_node("node_tool_worker", node_tool_worker)
    workflow.add_node("node_join_tools", node_join_tools)
    workflow.add_node("node_conflict_arbiter", node_conflict_arbiter)
    workflow.add_node("node_constraint_loop", node_constraint_loop)
    workflow.add_node("node_safety_firewall", node_safety_firewall)
    workflow.add_node("node_synthesizer", node_synthesizer)
    workflow.add_node("node_output_guard", node_output_guard)
    workflow.add_node("node_telemetry_audit", node_telemetry_audit)

    # 2. Set Entry Point
    workflow.set_entry_point("node_turn_reset")
    workflow.add_edge("node_turn_reset", "node_sanitize")

    # 3. Conditional Edges from Sanitize
    workflow.add_conditional_edges(
        "node_sanitize",
        route_after_sanitize,
        {
            "node_synthesizer": "node_synthesizer",
            "node_vernacular_entity": "node_vernacular_entity",
        },
    )

    workflow.add_edge("node_vernacular_entity", "node_planner")

    # 4. Fan-out / Clarify Conditional Edge
    workflow.add_conditional_edges(
        "node_planner",
        route_after_planner,
        ["node_clarify", "node_decg_retrieval", "node_tool_worker"],
    )

    # Static edge: After clarification interrupt resumes, loop back to node_planner
    workflow.add_edge("node_clarify", "node_planner")

    # Convergence edges
    workflow.add_edge("node_decg_retrieval", "node_join_tools")
    workflow.add_edge("node_tool_worker", "node_join_tools")
    workflow.add_edge("node_join_tools", "node_conflict_arbiter")

    # 5. Cyclic Conflict & Constraint Loop
    workflow.add_conditional_edges(
        "node_conflict_arbiter",
        route_after_conflict,
        {
            "node_constraint_loop": "node_constraint_loop",
            "node_safety_firewall": "node_safety_firewall",
        },
    )

    workflow.add_conditional_edges(
        "node_constraint_loop",
        route_after_solver,
        {
            "node_conflict_arbiter": "node_conflict_arbiter",
            "node_safety_firewall": "node_safety_firewall",
        },
    )

    # 6. Safety & Synthesis Pipeline
    workflow.add_edge("node_safety_firewall", "node_synthesizer")
    workflow.add_edge("node_synthesizer", "node_output_guard")
    workflow.add_edge("node_output_guard", "node_telemetry_audit")
    workflow.add_edge("node_telemetry_audit", END)

    # 7. Compile with Checkpointer
    if checkpointer is None:
        checkpointer = CheckpointerFactory.create_memory_saver()

    return workflow.compile(checkpointer=checkpointer)


_compiled_app: Optional[Any] = None


def get_agri_graph_app(checkpointer: Optional[Any] = None) -> Any:
    """Returns or compiles singleton AgriGraph application."""
    global _compiled_app
    if checkpointer is not None:
        return build_agri_graph(checkpointer=checkpointer)
    if _compiled_app is None:
        _compiled_app = build_agri_graph()
    return _compiled_app
