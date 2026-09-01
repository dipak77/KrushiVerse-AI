"""
Dual-Engine Context Gateway (DECG 2.0) — Type Definitions & Data Contracts
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class RouteType(str, Enum):
    CANONICAL = "CANONICAL"      # Deterministic graph / OKF SOP lookup
    EXPLORATORY = "EXPLORATORY"  # Probabilistic semantic vector / BM25 search
    VOLATILE = "VOLATILE"        # Real-time live feeds (weather, mandi prices, IoT)
    HYBRID = "HYBRID"            # Composite multi-branch retrieval


def entity_get(entity: Any, key: str, default: Any = None) -> Any:
    """Read a field from an entity dict or dataclass without assuming the contract."""
    if entity is None:
        return default
    if isinstance(entity, dict):
        return entity.get(key, default)
    return getattr(entity, key, default)


def entity_as_dict(entity: Any) -> Dict[str, Any]:
    """Normalize trie/planner entities to a dict the rest of DECG can index."""
    if entity is None:
        return {}
    if isinstance(entity, dict):
        return entity
    return {
        "entity_id": getattr(entity, "entity_id", ""),
        "entity_type": getattr(entity, "entity_type", ""),
        "canonical_name": getattr(entity, "canonical_name", ""),
        "matched_tokens": getattr(entity, "matched_term", getattr(entity, "matched_tokens", "")),
        "matched_term": getattr(entity, "matched_term", getattr(entity, "matched_tokens", "")),
        "start_idx": getattr(entity, "start_idx", 0),
        "end_idx": getattr(entity, "end_idx", 0),
        "metadata": getattr(entity, "metadata", {}) or {},
    }


@dataclass
class RetrievedDocument:
    """Represents an atomic context chunk retrieved from any engine."""
    id: str
    title: str
    content: str
    source_type: str  # 'okf_graph', 'hybrid_rag', 'live_feed'
    score: float = 0.0
    rank: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    dosage_verified: bool = False
    is_live: bool = False
    stale_warning: Optional[str] = None
    route_type: Optional[RouteType] = None


@dataclass
class SubTask:
    """Represents a decomposed atomic query subtask."""
    sub_query: str
    route: RouteType
    target_crop: Optional[str] = None
    target_entity: Optional[str] = None
    intent_tag: Optional[str] = None


@dataclass
class CitationSpan:
    """Document attribution and grounding span."""
    id: str
    title: str
    source_uri: str
    authority: str = "ICAR/SAU"
    timestamp: Optional[str] = None


@dataclass
class SafetyViolation:
    """Record of an intercepted safety or compliance violation."""
    code: str
    description: str
    severity: str  # 'CRITICAL', 'WARNING'
    flagged_token: Optional[str] = None
    action_taken: str = "DROPPED"


@dataclass
class GatewayResult:
    """The unified payload delivered to downstream LLM / response engine."""
    query: str
    normalized_query: str
    routing_paths: List[RouteType]
    latency_ms: float
    context_payload: List[RetrievedDocument]
    safety_violations: List[SafetyViolation]
    citations: List[CitationSpan]
    tokens_used: int = 0
    is_fully_grounded: bool = True
    language: str = "en"
