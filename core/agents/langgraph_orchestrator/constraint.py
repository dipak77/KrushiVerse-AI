"""
Constraint Solver & Re-Dispatch Logic for KrushiVerse-AI LangGraph Orchestrator.

Invariants:
1. Replan count is strictly bounded (max_replans = 2).
2. Unresolved conflicts after max_replans mark execution_status="DEGRADED".
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List

from core.agents.langgraph_orchestrator.state import AgriState

logger = logging.getLogger("ConstraintSolver")


def node_constraint_solver(state: AgriState) -> Dict[str, Any]:
    """Increments replan_count and evaluates whether to re-dispatch or degrade."""
    t0 = time.perf_counter()
    replan_count = int(state.get("replan_count") or 0) + 1
    conflicts = state.get("conflicts") or []

    status = state.get("execution_status", "SUCCESS")
    if replan_count >= 2 and conflicts:
        status = "DEGRADED"
        logger.warning("Max replans reached with unresolved conflicts; marking DEGRADED.")

    return {
        "replan_count": replan_count,
        "hop_count": replan_count,
        "execution_status": status,
        "trace_events": [{
            "node": "node_constraint_solver",
            "replan_count": replan_count,
            "conflicts_count": len(conflicts),
            "status": status,
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }],
    }


def route_after_solver(state: AgriState) -> str:
    """Determines next node after constraint solver: loops back or proceeds to safety firewall."""
    replan_count = int(state.get("replan_count") or 0)
    conflicts = state.get("conflicts") or []

    if replan_count >= 2 or not conflicts:
        return "node_safety_firewall"

    # Re-evaluate with modified constraints
    return "node_conflict_arbiter"
