"""
Production-Grade Typed State and Data Contracts for KrushiVerse-AI LangGraph Orchestrator.

Key Invariants:
1. Strict Separation of Durable Session State vs. Ephemeral Turn State.
2. Annotated Reducers for explicit multi-worker and multi-turn merging.
3. Action lifecycle enforcement via merge_actions (never regress to PROPOSED).
4. Delta-only node emission semantics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict
from pydantic import BaseModel, Field

# Sentinel for resetting list channels in node_turn_reset
RESET_LIST: tuple = ("__RESET__",)


def overwrite(old: Any, new: Any) -> Any:
    """Last write wins reducer. Omit the key to keep the previous value. None is a real write."""
    return new


def add_list(old: Any, new: Any) -> list:
    """
    Delta-append reducer with turn reset support.
    node_turn_reset returns RESET_LIST to clear previous turn's entries.
    Used for citations, safety_violations, trace_events, evidence_used.
    Do NOT use for actions — arbiter status updates need merge_actions.
    """
    if new == RESET_LIST or (isinstance(new, (list, tuple)) and len(new) > 0 and new[0] == "__RESET__"):
        return list(new[1:]) if isinstance(new, (list, tuple)) and len(new) > 1 else []
    return list(old or []) + list(new or [])


_TERMINAL_ACTION_STATUS = frozenset({"POSTPONED", "SUPPRESSED", "APPROVED", "EXECUTED"})


def _pick_action_status(old_status: str | None, new_status: str | None) -> str | None:
    """
    Never regress to PROPOSED. Terminal statuses win over PROPOSED.
    Among terminals, the later write wins (replan may update POSTPONED -> SUPPRESSED).
    """
    if old_status in _TERMINAL_ACTION_STATUS and (not new_status or new_status == "PROPOSED"):
        return old_status
    if new_status in _TERMINAL_ACTION_STATUS:
        return new_status
    if old_status in _TERMINAL_ACTION_STATUS:
        return old_status
    return new_status or old_status


def _row_to_dict(row: Any) -> dict:
    """Converts a TreatmentAction model or dict to standard dict."""
    if hasattr(row, "model_dump"):
        return row.model_dump()
    if isinstance(row, dict):
        return dict(row)
    return {}


def merge_actions(old: Any, new: Any) -> list[dict]:
    """
    Upsert TreatmentAction rows by action_id.
    Reset on RESET_LIST or {"__reset__": True}.
    Upsert by action_id with status precedence:
      - POSTPONED / SUPPRESSED / APPROVED win over PROPOSED
      - Later high-status wins among terminals
      - Never regress to PROPOSED (a replan tool re-emitting PROPOSED must not clobber POSTPONED)
    Arbiter returns only the changed rows; tools return only new PROPOSED rows.
    """
    if new == RESET_LIST or (isinstance(new, dict) and new.get("__reset__")):
        if isinstance(new, (list, tuple)) and len(new) > 1:
            new = list(new[1:])
        else:
            return []

    out: dict[str, dict] = {}
    for row in old or []:
        d = _row_to_dict(row)
        aid = d.get("action_id")
        if aid:
            out[aid] = d

    for row in new or []:
        d = _row_to_dict(row)
        aid = d.get("action_id")
        if not aid:
            continue
        prev = out.get(aid)
        if prev is None:
            out[aid] = d
            continue
        old_status = prev.get("status")
        new_status = d.get("status")
        merged = dict(prev)
        merged.update(d)
        merged["status"] = _pick_action_status(old_status, new_status)
        out[aid] = merged

    return list(out.values())


def merge_agent_outputs(old: dict | None, new: dict | None) -> dict:
    """
    Union by tool key. Never overwrite status='ok' with empty/unavailable.
    Supports sentinel reset via {"__reset__": True}.
    """
    if new is None or (isinstance(new, dict) and new.get("__reset__")):
        return {}
    out = dict(old or {})
    for k, v in (new or {}).items():
        if k == "__reset__":
            continue
        prev = out.get(k)
        if (
            isinstance(prev, dict)
            and prev.get("status") == "ok"
            and (not v or (isinstance(v, dict) and v.get("status") != "ok"))
        ):
            continue
        out[k] = v
    return out


# Backward-compatibility aliases
merge_dicts = merge_agent_outputs
merge_lists = add_list


@dataclass(frozen=True)
class GraphPrincipal:
    """Principal identity context passed by the caller."""
    farmer_id: str
    session_id: str
    tenant_id: str = "default"
    source: Literal["caller", "gateway_header", "farm_id_hint"] = "caller"


class RequestOptions(BaseModel):
    """Execution controls passed per request."""
    model_config = {"extra": "allow"}

    enable_web: bool = True
    enable_live_feeds: bool = True
    use_local_llm: Optional[bool] = None
    image_filename: Optional[str] = None
    deadline_monotonic: Optional[float] = None
    model_version: Optional[str] = None


class TreatmentAction(BaseModel):
    """Structured agricultural recommendation action with verifiable lifecycle state."""
    model_config = {"extra": "allow"}

    action_id: str
    action_type: Literal["foliar_spray", "soil_application", "fertigation", "biological", "cultural"] = "foliar_spray"
    product_name: str
    dosage: Optional[str] = None
    timing: Optional[str] = None
    status: Literal["PROPOSED", "APPROVED", "POSTPONED", "SUPPRESSED"] = "PROPOSED"
    reason: Optional[str] = None
    evidence_class: Literal["live_api", "rag", "farm_profile", "guideline", "unavailable"] = "guideline"
    citations: list[dict] = Field(default_factory=list)


class PlannerDecision(BaseModel):
    """Deterministic routing decision emitted by node_planner."""
    model_config = {"extra": "allow"}

    intents: list[Literal["weather", "disease", "fertilizer", "soil", "market", "scheme", "finance", "crop", "vision"]]
    selected_tools: list[str]
    retrieve_only: bool = False
    need_clarification: bool = False
    clarification_type: Optional[Literal[
        "MISSING_CROP", "MISSING_STAGE", "MISSING_LOCATION", "MISSING_CHEMICAL", "MISSING_IMAGE"
    ]] = None
    decg_route_hint: Optional[str] = None


class ToolResult(BaseModel):
    """Structured execution output from a specialist tool."""
    model_config = {"extra": "allow"}

    status: Literal["ok", "unavailable", "refused"]
    data: dict = Field(default_factory=dict)
    evidence_class: Literal["live_api", "rag", "farm_profile", "guideline", "unavailable"] = "guideline"
    citations: list[dict] = Field(default_factory=list)
    actions: list[TreatmentAction] = Field(default_factory=list)
    error_code: Optional[str] = None


class ToolWorkerInput(TypedDict, total=False):
    """Input payload for a tool worker executed via Send()."""
    tool: Literal["weather", "disease", "fertilizer", "soil", "market", "schemes", "finance", "vision", "crop_guide", "web_search", "image_search"]
    payload: dict
    constraints: list
    deadline_monotonic: Optional[float]
    language: str
    farm_profile: dict
    enable_live_feeds: bool
    enable_web: bool
    image_bytes: Optional[bytes]


class GraphRunContext(TypedDict, total=False):
    """Per-invocation dependencies excluded from durable checkpoint state."""
    image_bytes: Optional[bytes]


class DecgInput(TypedDict, total=False):
    """Dedicated input packet for node_decg_retrieval."""
    sanitized_query: str
    farm_profile: dict
    enable_web: bool
    deadline_monotonic: Optional[float]
    language: str
    token_budget: int
    decg_route_hint: Optional[str]


class ClarificationContext(TypedDict, total=False):
    """Durable multi-turn context when the orchestrator is awaiting farmer clarification."""
    is_pending: bool
    clarification_type: str
    original_query: str
    original_intents: list[str]
    turn_id: int


class AgriState(TypedDict, total=False):
    # -------------------------------------------------------------------------
    # 1. Durable Session & Identity State (Persisted across turns)
    # -------------------------------------------------------------------------
    session_id: str
    tenant_id: str
    farmer_id: str
    turn_counter: Annotated[int, overwrite]
    farm_profile: Annotated[dict, overwrite]
    pending_clarification: Annotated[Optional[dict], overwrite]

    # -------------------------------------------------------------------------
    # 2. Ephemeral Turn Execution State (Reset fresh on every turn)
    # -------------------------------------------------------------------------
    turn_id: Annotated[int, overwrite]
    raw_query: Annotated[str, overwrite]
    sanitized_query: Annotated[str, overwrite]
    language: Annotated[str, overwrite]
    options: Annotated[dict, overwrite]
    entities: Annotated[dict, overwrite]
    intents: Annotated[list, overwrite]
    subtasks: Annotated[list, overwrite]
    selected_tools: Annotated[list, overwrite]

    # Retrieval & Specialists
    retrieved_context: Annotated[dict, overwrite]
    agent_outputs: Annotated[dict, merge_agent_outputs]

    # Conflicts & Replanning
    conflicts: Annotated[list, overwrite]
    clarification_prompt: Annotated[Optional[str], overwrite]
    replan_count: Annotated[int, overwrite]
    max_replans: Annotated[int, overwrite]
    hop_count: Annotated[int, overwrite]
    max_hops: Annotated[int, overwrite]

    # Final Synthesis, Grounding & Metrics
    final_answer: Annotated[str, overwrite]
    grounded: Annotated[bool, overwrite]
    neural_used: Annotated[bool, overwrite]
    evidence_class: Annotated[str, overwrite]
    execution_status: Annotated[str, overwrite]
    latency_ms: Annotated[float, overwrite]
    extra_metadata: Annotated[dict, overwrite]
    image_bytes_present: Annotated[bool, overwrite]

    # Append-only lists with turn reset support (via RESET_LIST)
    citations: Annotated[list, add_list]
    safety_violations: Annotated[list, add_list]
    trace_events: Annotated[list, add_list]
    evidence_used: Annotated[list, add_list]

    # Structured Actions (upsert by action_id via merge_actions)
    actions: Annotated[list, merge_actions]
