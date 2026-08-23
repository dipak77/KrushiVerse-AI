"""
Unified Vision Pipeline V2 (Production-Grade Orchestrator).
Combines:
  1. Safe Image Validation & Dimension Guard
  2. Multi-Organ Hybrid Specialist Stack (PlantOrganDetector, ConvNeXt/DINOv2, LesionSegmenter, Multimodal Fusion)
  3. Calibrated Confidence Router (Specialist Fast Path vs Gemini VLM Escalation)
  4. Explainable Visual Overlays (Grad-CAM++ and Lesion Masks)
  5. Multilingual Agronomic Advisory (ICAR / KVK IPM Protocols)
"""

from typing import Dict, Any, Union, Optional
import io
import numpy as np
import cv2
from PIL import Image

from core.vision.hybrid_detector import HybridCropDiseaseDetector
from core.vision.v2.confidence_router import ConfidenceVLMRouter, RoutingDecision
from core.vision.v2.vlm_escalator import VLMEscalator


class VisionPipelineV2:
    """Production-grade V2 crop vision diagnostic engine."""

    def __init__(
        self,
        backbone_name: str = "mobilenet_v3_small",
        confidence_threshold: float = 0.85,
        use_tta: bool = True,
        vlm_api_key: Optional[str] = None,
        checkpoint_path: Optional[str] = None,
    ):
        self.specialist_detector = HybridCropDiseaseDetector(
            backbone_name=backbone_name,
            use_tta=use_tta,
            checkpoint_path=checkpoint_path,
        )
        self.vlm_escalator = VLMEscalator(api_key=vlm_api_key)
        self.router = ConfidenceVLMRouter(
            vlm_escalator=self.vlm_escalator,
            confidence_threshold=confidence_threshold,
        )

    def diagnose(
        self,
        image_input: Union[str, bytes, Image.Image, np.ndarray],
        crop_hint: Optional[str] = None,
        environmental_context: Optional[Dict[str, float]] = None,
        user_query: Optional[str] = None,
        language: str = "mr",
    ) -> Dict[str, Any]:
        """Execute end-to-end V2 vision diagnosis with automated routing.

        Returns:
            Structured diagnostic payload with verified IPM advice and routing telemetry.
        """
        # Convert image to raw bytes for VLM router if needed
        if isinstance(image_input, bytes):
            image_bytes = image_input
        elif isinstance(image_input, str):
            with open(image_input, "rb") as f:
                image_bytes = f.read()
        elif isinstance(image_input, Image.Image):
            buf = io.BytesIO()
            image_input.save(buf, format="JPEG")
            image_bytes = buf.getvalue()
        elif isinstance(image_input, np.ndarray):
            _, buf = cv2.imencode(".jpg", cv2.cvtColor(image_input, cv2.COLOR_RGB2BGR))
            image_bytes = buf.tobytes()
        else:
            raise TypeError(f"Unsupported image input type: {type(image_input)}")

        # 1. Run Specialist Hybrid Multi-Branch Stack
        specialist_res = self.specialist_detector.detect(
            image_input=image_input,
            crop_hint=crop_hint,
            environmental_context=environmental_context,
            language=language,
        )

        # 2. Route via Calibrated Confidence Router (Fast Specialist vs VLM Escalation)
        final_diagnosis = self.router.route_and_diagnose(
            specialist_result=specialist_res,
            image_bytes=image_bytes,
            crop_hint=crop_hint,
            user_query=user_query,
            language=language,
        )

        final_diagnosis["version"] = "2.0-production"
        return final_diagnosis
