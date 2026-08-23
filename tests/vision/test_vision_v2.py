"""
Comprehensive Unit Tests for Vision Module V2 Architecture.
Tests the Confidence Router, VLM Escalator, VisionPipelineV2, and CropVisionClassifierV2.
"""

import unittest
import numpy as np
import cv2

from core.vision.v2.confidence_router import ConfidenceVLMRouter, RoutingDecision
from core.vision.v2.vlm_escalator import VLMEscalator
from core.vision.v2.v2_pipeline import VisionPipelineV2
from products.farmer.vision.disease_classifier import CropVisionClassifierV2, get_v2_classifier


class TestVisionModuleV2(unittest.TestCase):
    """Test suite validating Vision V2 confidence routing and hybrid orchestration."""

    def setUp(self):
        # Synthetic Cotton Boll RGB image
        self.boll_img = np.zeros((224, 224, 3), dtype=np.uint8)
        self.boll_img[:, :] = [35, 25, 20]
        cv2.circle(self.boll_img, (112, 112), 65, (70, 165, 80), -1)
        cv2.ellipse(self.boll_img, (112, 55), (35, 14), 0, 0, 360, (180, 120, 60), -1)
        cv2.ellipse(self.boll_img, (55, 130), (14, 30), 20, 0, 360, (170, 110, 55), -1)
        cv2.circle(self.boll_img, (112, 112), 10, (40, 30, 20), -1)

        # Encode to JPEG bytes
        _, buf = cv2.imencode(".jpg", cv2.cvtColor(self.boll_img, cv2.COLOR_RGB2BGR))
        self.image_bytes = buf.tobytes()

    def test_vlm_escalator_prompt_and_synthesis(self):
        """Verify prompt construction with specialist telemetry and offline synthesizer."""
        escalator = VLMEscalator()
        context = {
            "crop": "Cotton",
            "organ_type": "boll",
            "severity_percentage": 14.5,
            "epistemic_uncertainty": 0.22,
            "top_candidates": [
                {"disease_id": "cotton_bollworm", "name_en": "Cotton Bollworm", "name_mr": "कापूस बोंड अळी", "probability": 0.78}
            ],
            "user_query": "बोंडावर छिद्र दिसत आहे",
        }

        prompt = escalator.build_escalation_prompt(context, language="mr")
        self.assertIn("Cotton", prompt)
        self.assertIn("BOLL", prompt)
        self.assertIn("14.5%", prompt)
        self.assertIn("कापूस बोंड अळी", prompt)

        res = escalator._synthesize_offline_vlm_response(context, language="mr")
        self.assertEqual(res["disease_id"], "cotton_bollworm")
        self.assertEqual(res["organ_affected"], "boll")
        self.assertIn("कापूस", res["visual_reasoning_mr"])
        self.assertTrue(res["is_vlm_escalated"])

    def test_confidence_router_fast_path(self):
        """Verify that high-confidence predictions (>=0.85) take the Specialist Fast Path."""
        router = ConfidenceVLMRouter(confidence_threshold=0.85, uncertainty_threshold=0.35)

        high_conf_spec = {
            "disease_id": "cotton_bollworm",
            "disease_name": "कापूस बोंड अळी",
            "confidence_score": 0.92,
            "epistemic_uncertainty": 0.15,
            "is_out_of_distribution": False,
            "organ_detected": "boll",
            "severity_percentage": 8.0,
            "action_recommendation": "इमामेक्टिन बेंझोएट फवारा",
        }

        result = router.route_and_diagnose(
            high_conf_spec, self.image_bytes, crop_hint="Cotton", language="mr"
        )
        self.assertEqual(result["route_taken"], RoutingDecision.SPECIALIST_FAST_PATH.value)
        self.assertFalse(result["is_vlm_escalated"])
        self.assertEqual(result["disease_id"], "cotton_bollworm")
        self.assertEqual(result["confidence_score"], 0.92)

    def test_confidence_router_vlm_escalation_path(self):
        """Verify that low-confidence (<0.85) or uncertain predictions escalate to VLM."""
        router = ConfidenceVLMRouter(confidence_threshold=0.85)

        low_conf_spec = {
            "disease_id": "cotton_bollworm",
            "disease_name": "कापूस बोंड अळी",
            "confidence_score": 0.65,
            "epistemic_uncertainty": 0.42,
            "is_out_of_distribution": False,
            "organ_detected": "boll",
            "severity_percentage": 18.0,
            "action_recommendation": "तज्ज्ञ सल्ला घ्या",
        }

        result = router.route_and_diagnose(
            low_conf_spec, self.image_bytes, crop_hint="Cotton", language="mr"
        )
        self.assertEqual(result["route_taken"], RoutingDecision.VLM_ESCALATION.value)
        self.assertTrue(result["is_vlm_escalated"])
        self.assertIn("visual_reasoning", result)

    def test_vision_pipeline_v2_end_to_end(self):
        """Verify VisionPipelineV2 end-to-end execution on Cotton Boll."""
        pipeline = VisionPipelineV2(backbone_name="mobilenet_v3_small")

        res = pipeline.diagnose(
            self.image_bytes,
            crop_hint="Cotton",
            environmental_context={"temperature": 28.0, "humidity": 75.0},
            user_query="बोंडावर प्रादुर्भाव तपासा",
            language="mr",
        )

        self.assertIn("route_taken", res)
        self.assertIn("disease_id", res)
        self.assertIn("confidence_score", res)
        self.assertIn("organ_detected", res)
        self.assertEqual(res["organ_detected"], "boll")
        self.assertEqual(res["version"], "2.0-production")

    def test_crop_vision_classifier_v2_wrapper(self):
        """Verify CropVisionClassifierV2 wrapper for the farmer product layer."""
        classifier = CropVisionClassifierV2()
        res = classifier.diagnose_image(
            self.image_bytes,
            crop_hint="Cotton",
            query="कापसावरील बोंड अळी",
            language="mr",
        )

        self.assertIn("disease_id", res)
        self.assertIn("confidence_score", res)
        self.assertIn("action_recommendation", res)


if __name__ == "__main__":
    unittest.main()
