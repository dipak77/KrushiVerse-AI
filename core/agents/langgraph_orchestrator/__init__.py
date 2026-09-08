"""
KrushiVerse-AI Stateful LangGraph Orchestration Package.

Exposes:
- run_agri_graph: Main async execution API (MemorySaver checkpointer by
  default; pass an explicit checkpointer such as SqliteSaver to build_agri_graph
  for durable sessions)
- build_agri_graph: Graph compiler
- AgriState: Typed state definition
- AgronomicConflictArbiter: Cross-agent conflict engine
"""

from core.agents.langgraph_orchestrator.arbitration import AgronomicConflictArbiter
from core.agents.langgraph_orchestrator.graph import (
    build_agri_graph,
    get_agri_graph_app,
    run_agri_graph,
)
from core.agents.langgraph_orchestrator.state import AgriState

__all__ = [
    "run_agri_graph",
    "build_agri_graph",
    "get_agri_graph_app",
    "AgriState",
    "AgronomicConflictArbiter",
]
