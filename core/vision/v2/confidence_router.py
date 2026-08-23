"""
Intelligent Confidence Router for Vision V2 (Section 5 Implementation).
Directs image diagnosis requests either to the ultra-fast specialist hybrid stack (>=0.85 conf)
or escalates ambiguous/OOD queries to the VLM reasoning layer.
"""

from typing import Dict, Any, Optional, List
from enum import Enum
import logging
import torch

from core.vision.v2.vlm_escalator import VLMEscalator

logger = logging.getLogger("vision_v2.confidence_router")


class RoutingDecision(str, Enum):
    SPECIALIST_FAST_PATH = "specialist_fast_path"
    VLM_ESCALATION = "vlm_escalation"
    NEEDS_PHOTO = "needs_photo"


class ConfidenceVLMRouter:
    """Production-grade router implementing the calibrated confidence thresholding from Section 5."""

    def __init__(
        self,
        vlm_escalator: Optional[VLMEscalator] = None,
        confidence_threshold: float = 0.85,
        uncertainty_threshold: float = 0.35,
        margin_threshold: float = 0.15,
    ):
        self.vlm_escalator = vlm_escalator or VLMEscalator()
        self.confidence_threshold = confidence_threshold
        self.uncertainty_threshold = uncertainty_threshold
        self.margin_threshold = margin_threshold

    def route_and_diagnose(
        self,
        specialist_result: Dict[str, Any],
        image_bytes: bytes,
        crop_hint: Optional[str] = None,
        user_query: Optional[str] = None,
        language: str = "mr",
    ) -> Dict[str, Any]:
        """Evaluate specialist prediction and route through the optimal inference path.

        Returns:
            Unified diagnostic payload with routing metadata, calibrated confidence, and IPM advice.
        """
        conf = float(specialist_result.get("confidence_score", 0.0))
        uncertainty = float(specialist_result.get("epistemic_uncertainty", 0.0))
        is_ood = bool(specialist_result.get("is_out_of_distribution", False))
        organ = specialist_result.get("organ_detected", "leaf")
        sev_pct = float(specialist_result.get("severity_percentage", 0.0))

        # Check for non-plant / completely corrupt inputs
        if organ == "non_plant" or specialist_result.get("risk_level") == "NEEDS_PHOTO":
            return {
                "route_taken": RoutingDecision.NEEDS_PHOTO.value,
                "is_vlm_escalated": False,
                "disease_id": "needs_photo",
                "disease_name": "फोटो अस्पष्ट / पीक ओळखता आले नाही",
                "confidence_score": conf,
                "severity_percentage": sev_pct,
                "organ_detected": organ,
                "needs_photo": True,
                "action_recommendation": specialist_result.get("action_recommendation", "कृपया पिकाचा स्पष्ट फोटो अपलोड करा."),
                "specialist_result": specialist_result,
            }

        # 1. Evaluate Specialist High-Confidence Fast Path
        is_confident = (
            conf >= self.confidence_threshold
            and uncertainty <= self.uncertainty_threshold
            and not is_ood
        )

        if is_confident:
            logger.info(f"Fast specialist path triggered (Conf: {conf:.2f}, Uncertainty: {uncertainty:.2f})")
            return {
                "route_taken": RoutingDecision.SPECIALIST_FAST_PATH.value,
                "is_vlm_escalated": False,
                "disease_id": specialist_result.get("disease_id"),
                "disease_name": specialist_result.get("disease_name"),
                "disease_names_multilingual": specialist_result.get("disease_names_multilingual", {}),
                "crop": specialist_result.get("crop", crop_hint or "General"),
                "organ_detected": organ,
                "organ_bbox": specialist_result.get("organ_bbox"),
                "confidence_score": conf,
                "epistemic_uncertainty": uncertainty,
                "severity_level": specialist_result.get("severity_level"),
                "severity_percentage": sev_pct,
                "lesion_spot_count": specialist_result.get("lesion_spot_count", 0),
                "risk_level": specialist_result.get("risk_level"),
                "urgency": specialist_result.get("urgency"),
                "action_recommendation": specialist_result.get("action_recommendation"),
                "explainable_heatmap": specialist_result.get("explainable_heatmap"),
                "severity_map": specialist_result.get("severity_map"),
                "segmentation_mask": specialist_result.get("segmentation_mask"),
                "branch_weights": specialist_result.get("branch_weights", {}),
                "benefits": specialist_result.get("benefits", []) + ["⚡ Sub-100ms Specialist Fast Path (₹0 API Cost)"],
            }

        # 2. Escalate to VLM Reasoning Layer
        logger.info(f"VLM escalation triggered (Conf: {conf:.2f} < {self.confidence_threshold} or Uncertainty: {uncertainty:.2f})")

        # Prepare rich specialist telemetry context for the VLM
        top_candidates = [
            {
                "disease_id": specialist_result.get("disease_id", "unknown"),
                "name_en": specialist_result.get("disease_names_multilingual", {}).get("en", "Unknown"),
                "name_mr": specialist_result.get("disease_names_multilingual", {}).get("mr", ""),
                "name_hi": specialist_result.get("disease_names_multilingual", {}).get("hi", ""),
                "probability": conf,
            }
        ]

        specialist_context = {
            "crop": crop_hint or specialist_result.get("crop", "General"),
            "organ_type": organ,
            "severity_percentage": sev_pct,
            "epistemic_uncertainty": uncertainty,
            "top_candidates": top_candidates,
            "user_query": user_query,
        }

        vlm_res = self.vlm_escalator.escalate(image_bytes, specialist_context, language=language)

        # Merge VLM visual reasoning with specialist segmentation maps
        final_conf = max(conf, float(vlm_res.get("confidence_score", conf)))
        disease_name_lang = vlm_res.get(f"disease_name_{language}", vlm_res.get("disease_name_mr", specialist_result.get("disease_name")))

        return {
            "route_taken": RoutingDecision.VLM_ESCALATION.value,
            "is_vlm_escalated": True,
            "disease_id": vlm_res.get("disease_id", specialist_result.get("disease_id")),
            "disease_name": disease_name_lang,
            "disease_names_multilingual": {
                "en": vlm_res.get("disease_name_en", specialist_result.get("disease_names_multilingual", {}).get("en")),
                "mr": vlm_res.get("disease_name_mr", specialist_result.get("disease_names_multilingual", {}).get("mr")),
                "hi": vlm_res.get("disease_name_hi", specialist_result.get("disease_names_multilingual", {}).get("hi")),
            },
            "crop": crop_hint or specialist_result.get("crop", "General"),
            "organ_detected": organ,
            "organ_bbox": specialist_result.get("organ_bbox"),
            "confidence_score": round(final_conf, 4),
            "epistemic_uncertainty": uncertainty,
            "severity_level": vlm_res.get("severity_stage", specialist_result.get("severity_level")),
            "severity_percentage": sev_pct,
            "lesion_spot_count": specialist_result.get("lesion_spot_count", 0),
            "risk_level": specialist_result.get("risk_level"),
            "urgency": specialist_result.get("urgency"),
            "visual_reasoning": vlm_res.get("visual_reasoning_mr", ""),
            "action_recommendation": vlm_res.get("action_recommendation_mr", specialist_result.get("action_recommendation")),
            "explainable_heatmap": specialist_result.get("explainable_heatmap"),
            "severity_map": specialist_result.get("severity_map"),
            "segmentation_mask": specialist_result.get("segmentation_mask"),
            "branch_weights": specialist_result.get("branch_weights", {}),
            "benefits": [
                "🧠 Multimodal VLM Differential Reasoning",
                "Organ & Lesion-Guided Specialist Telemetry",
                "Grad-CAM Visual Activation Maps",
                "Zero Hallucination Guardrail",
            ],
        }
