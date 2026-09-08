"""
Typed State and Reducer definitions for KrushiVerse-AI LangGraph Orchestrator.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict


def merge_dicts(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """Reducer that merges two dictionaries without overwriting with None."""
    res = dict(a)
    for k, v in b.items():
        if v is not None:
            res[k] = v
    return res


def merge_lists(a: List[Any], b: List[Any]) -> List[Any]:
    """Reducer that appends unique elements or combines lists."""
    return (a or []) + (b or [])


class AgriState(TypedDict, total=False):
    # Session, Context & Identity
    session_id: str
    turn_id: int
    language: str  # "mr", "hi", "en"
    farmer_id: str
    farm_profile: Dict[str, Any]

    # Query Understanding & Vernacular Entities
    raw_query: str
    sanitized_query: str
    entities: Dict[str, List[str]]  # crops, diseases, pests, locations
    intents: List[str]             # weather, disease, fertilizer, market, etc.
    subtasks: List[Dict[str, Any]]

    # Context & Citations (from DECG 2.0)
    retrieved_context: Dict[str, Any]
    citations: List[Dict[str, Any]]

    # Multi-Agent Structured Results (merged across parallel agent nodes)
    agent_outputs: Annotated[Dict[str, Any], merge_dicts]

    # Reasoning, Cross-Agent Conflict & Safety
    conflicts: List[Dict[str, Any]]
    clarification_prompt: Optional[str]
    safety_violations: List[Dict[str, Any]]
    hop_count: int
    max_hops: int

    # Final Output & Observability
    final_answer: str
    grounded: bool
    trace_events: Annotated[List[Dict[str, Any]], merge_lists]
    latency_ms: float
    extra_metadata: Dict[str, Any]
