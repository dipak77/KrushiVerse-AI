"""
Production-Grade Typed State and Data Contracts for KrushiVerse-AI LangGraph Orchestrator.

Key Invariants:
1. Strict Separation of Durable Session State vs. Ephemeral Turn State (No Cross-Turn Bleeds).
2. Tenant & Farmer Identity Binding to prevent unauthorized cross-session data access.
3. Structured RequestOptions & TreatmentAction models for actionable enforcement.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, TypedDict


class RequestOptions(TypedDict, total=False):
    """Execution controls passed per request."""
    enable_web: bool
    use_local_llm: bool
    image_filename: Optional[str]
    deadline_monotonic: float
    model_version: Optional[str]


class TreatmentAction(TypedDict, total=False):
    """Structured agricultural recommendation action with verifiable lifecycle state."""
    action_id: str
    action_type: str        # "foliar_spray", "soil_application", "fertigation", "biological"
    product_name: str
    dosage: str
    timing: str
    status: str             # "PROPOSED", "APPROVED", "POSTPONED", "SUPPRESSED"
    reason: Optional[str]
    citations: List[Dict[str, Any]]


class ClarificationContext(TypedDict, total=False):
    """Durable multi-turn context when the orchestrator is awaiting farmer clarification."""
    is_pending: bool
    clarification_type: str  # "MISSING_CROP", "MISSING_STAGE", "MISSING_CHEMICAL"
    original_query: str
    original_intents: List[str]
    turn_id: int


class AgriState(TypedDict, total=False):
    # -------------------------------------------------------------------------
    # 1. Durable Session & Identity State (Persisted across turns)
    # -------------------------------------------------------------------------
    session_id: str
    tenant_id: str
    farmer_id: str
    turn_counter: int
    farm_profile: Dict[str, Any]
    pending_clarification: Optional[ClarificationContext]

    # -------------------------------------------------------------------------
    # 2. Ephemeral Turn Execution State (Reset fresh on every turn)
    # -------------------------------------------------------------------------
    turn_id: int
    raw_query: str
    sanitized_query: str
    language: str           # "mr", "hi", "en"
    options: RequestOptions
    entities: Dict[str, List[str]]
    intents: List[str]
    subtasks: List[Dict[str, Any]]

    # Retrieval & Evidence
    retrieved_context: Dict[str, Any]
    citations: List[Dict[str, Any]]

    # Multi-Agent Outputs & Structured Actions
    agent_outputs: Dict[str, Any]
    actions: List[TreatmentAction]

    # Reasoning, Conflicts & Safety
    conflicts: List[Dict[str, Any]]
    clarification_prompt: Optional[str]
    safety_violations: List[Dict[str, Any]]
    hop_count: int
    max_hops: int

    # Final Output, Status & Observability
    final_answer: str
    grounded: bool
    execution_status: str   # "SUCCESS", "CLARIFICATION", "REFUSAL", "DEGRADED", "ERROR"
    trace_events: List[Dict[str, Any]]
    latency_ms: float
    extra_metadata: Dict[str, Any]
