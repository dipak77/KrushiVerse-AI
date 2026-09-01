"""
Dual-Engine Context Gateway (DECG 2.0)
High-performance asynchronous hybrid context gateway for KrushiVerse-AI.
"""

from core.gateway.decg.compactor import ExtractiveContextCompactor
from core.gateway.decg.fusion import ReciprocalRankFusionEngine
from core.gateway.decg.gateway import DualEngineContextGateway
from core.gateway.decg.hybrid_rag import HybridRAGEngine
from core.gateway.decg.live_adapter import CircuitBreaker, LiveFeedEngine
from core.gateway.decg.okf_router import OKFGraphRouter
from core.gateway.decg.query_planner import QueryPlannerAndGuardrails
from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
from core.gateway.decg.lang_detect import LanguageCode, detect_query_language, resolve_content_language
from core.gateway.decg.types import (
    CitationSpan,
    GatewayResult,
    RetrievedDocument,
    RouteType,
    SafetyViolation,
    SubTask,
    entity_as_dict,
    entity_get,
)
from core.gateway.decg.vernacular_trie import VernacularAgriTrie

__all__ = [
    "DualEngineContextGateway",
    "VernacularAgriTrie",
    "OKFGraphRouter",
    "HybridRAGEngine",
    "LiveFeedEngine",
    "CircuitBreaker",
    "QueryPlannerAndGuardrails",
    "ReciprocalRankFusionEngine",
    "AgronomicSafetyFirewall",
    "ExtractiveContextCompactor",
    "GatewayResult",
    "RetrievedDocument",
    "RouteType",
    "SubTask",
    "CitationSpan",
    "SafetyViolation",
    "LanguageCode",
    "detect_query_language",
    "resolve_content_language",
    "entity_get",
    "entity_as_dict",
]
