"""
Vision Module V2 — Production-Grade Crop Disease Vision AI.
Combines specialist multi-branch hybrid models with an intelligent confidence router
and structured VLM escalation layer.
"""

from core.vision.v2.confidence_router import ConfidenceVLMRouter, RoutingDecision
from core.vision.v2.vlm_escalator import VLMEscalator
from core.vision.v2.v2_pipeline import VisionPipelineV2

__all__ = [
    "ConfidenceVLMRouter",
    "RoutingDecision",
    "VLMEscalator",
    "VisionPipelineV2",
]
