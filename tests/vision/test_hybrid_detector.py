"""
Comprehensive Unit Tests for Hybrid Early-Stage Crop Disease Detection System.
Tests all 3 branches, attention fusion, Grad-CAM, TTA, and Early-Warning modules.
"""

import unittest
import numpy as np
import cv2
import torch

from core.vision.deep_cnn_branch import DeepCNNBranch, DeepCNNBranchV12
from core.vision.handcrafted_features import HandcraftedFeatureExtractor, HandcraftedFeatureExtractorV12
from core.vision.lesion_segmentation import LesionSegmentationBranch, LesionSegmentationBranchV12
from core.vision.attention_fusion import CrossModalAttentionFusion, CrossModalAttentionFusionV12
from core.vision.grad_cam import GradCAMExplainer, GradCAMExplainerV12
from core.vision.tta_augmentor import TestTimeAugmentor, TestTimeAugmentorV12
from core.vision.early_warning_module import EarlyWarningModule, EarlyWarningModuleV12
from core.vision.hybrid_detector import HybridCropDiseaseDetector


class TestHybridCropDiseaseDetection(unittest.TestCase):
    """Test suite validating all components of the hybrid vision architecture."""

    def setUp(self):
        # Create a synthetic leaf RGB test image (224 x 224) with green leaf & simulated lesion spot
        self.test_img = np.zeros((224, 224, 3), dtype=np.uint8)
        # Background: dark / soil-like
        self.test_img[:, :] = [30, 20, 15]
        # Leaf region: elliptical green area
        cv2.ellipse(self.test_img, (112, 112), (80, 60), 30, 0, 360, (40, 180, 60), -1)
        # Lesion spot: small yellowish-brown chlorotic spot (simulating early stage)
        cv2.circle(self.test_img, (130, 100), 12, (180, 160, 40), -1)
        cv2.circle(self.test_img, (100, 120), 8, (160, 90, 30), -1)

    def test_branch1_deep_cnn(self):
        """Verify Deep CNN branch forward pass and feature dimensions."""
        cnn = DeepCNNBranch(backbone_name="mobilenet_v3_small", pretrained=False)
        cnn.eval()
        dummy_input = torch.randn(1, 3, 224, 224)
        pooled, spatial = cnn(dummy_input)

        self.assertEqual(pooled.shape[0], 1)
        self.assertEqual(pooled.shape[1], cnn.feature_dim)
        self.assertEqual(len(spatial.shape), 4)

    def test_branch2_handcrafted_features(self):
        """Verify GLCM, LBP, and Color Moments feature extraction."""
        extractor = HandcraftedFeatureExtractor()
        feat_vector, breakdown = extractor.extract_feature_vector(self.test_img)

        # GLCM (6) + LBP (16) + Color Moments (18) = 40 features
        self.assertEqual(feat_vector.shape[0], 40)
        self.assertIn("contrast", breakdown["glcm"])
        self.assertIn("homogeneity", breakdown["glcm"])
        self.assertIn("correlation", breakdown["glcm"])
        self.assertEqual(len(breakdown["lbp_histogram"]), 16)
        self.assertIn("hsv_h_mean", breakdown["color_moments"])
        self.assertIn("lab_l_mean", breakdown["color_moments"])

    def test_branch3_lesion_segmentation_and_severity(self):
        """Verify ExG vegetation masking, Otsu lesion segmentation, and severity scoring."""
        segmenter = LesionSegmentationBranch()
        results = segmenter.analyze(self.test_img)

        self.assertGreater(results["leaf_pixels"], 1000)
        self.assertGreater(results["lesion_pixels"], 10)
        self.assertGreater(results["severity_percentage"], 0.0)
        self.assertLess(results["severity_percentage"], 100.0)
        self.assertGreaterEqual(results["lesion_spot_count"], 1)
        self.assertIn("stage_label", results)
        self.assertEqual(results["severity_map"].shape, self.test_img.shape)

    def test_attention_fusion_head(self):
        """Verify Cross-Modal Attention and dynamic gating."""
        fusion = CrossModalAttentionFusion(
            cnn_dim=576, handcrafted_dim=40, embed_dim=128, num_heads=2, num_classes=16
        )
        fusion.eval()

        dummy_cnn = torch.randn(2, 576)
        dummy_hand = torch.randn(2, 40)

        logits, fused_rep, info = fusion(dummy_cnn, dummy_hand)

        self.assertEqual(logits.shape, (2, 16))
        self.assertEqual(fused_rep.shape, (2, 128 * 3))
        self.assertIn("branch_weights", info)
        weights = info["branch_weights"]
        self.assertIn("deep_cnn", weights)
        self.assertIn("handcrafted_texture", weights)
        self.assertIn("severity_segmentation", weights)
        total_w = weights["deep_cnn"] + weights["handcrafted_texture"] + weights["severity_segmentation"]
        self.assertAlmostEqual(total_w, 1.0, places=2)

    def test_gradcam_explainer(self):
        """Verify Grad-CAM visual heatmap generation and base64 formatting."""
        cnn = DeepCNNBranch(backbone_name="mobilenet_v3_small", pretrained=False)
        cnn.register_gradcam_hooks()
        fusion = CrossModalAttentionFusion(
            cnn_dim=cnn.feature_dim, handcrafted_dim=40, embed_dim=128, num_classes=16
        )
        explainer = GradCAMExplainer(cnn, fusion)

        img_tensor = cnn.prepare_input(self.test_img, torch.device("cpu"))
        hand_tensor = torch.randn(1, 40)

        heatmap, cam_col = explainer.generate_heatmap(img_tensor, hand_tensor, target_class_idx=2)
        self.assertEqual(heatmap.shape, (224, 224))
        self.assertEqual(cam_col.shape, (224, 224, 3))

        overlay = explainer.overlay_heatmap(self.test_img, heatmap)
        self.assertEqual(overlay.shape, self.test_img.shape)

        b64 = explainer.encode_image_to_base64(overlay)
        self.assertTrue(b64.startswith("data:image/jpeg;base64,"))

    def test_test_time_augmentation(self):
        """Verify TTA multi-view augmentation and probability ensemble."""
        tta = TestTimeAugmentor(num_augmentations=5)
        aug_list = tta.generate_augmented_images(self.test_img)
        self.assertEqual(len(aug_list), 5)
        for aug in aug_list:
            self.assertEqual(aug.shape, self.test_img.shape)

    def test_early_warning_module(self):
        """Verify agricultural risk thresholding and multi-lingual alerts."""
        ew = EarlyWarningModule()

        # Mild early stage (< 5%)
        alert_early = ew.evaluate_risk("Soybean Yellow Mosaic", "Soybean", 3.5, 2, 0.92)
        self.assertEqual(alert_early["risk_level"], "EARLY_STAGE_ALERT")
        self.assertEqual(alert_early["urgency"], "preventive")
        self.assertIn("निंबोळी", alert_early["recommendations"]["mr"])

        # Severe outbreak (> 20%)
        alert_severe = ew.evaluate_risk("Tomato Late Blight", "Tomato", 32.0, 15, 0.96)
        self.assertEqual(alert_severe["risk_level"], "SEVERE_CRITICAL")
        self.assertEqual(alert_severe["urgency"], "emergency_containment")
        self.assertIn("KVK", alert_severe["recommendations"]["en"])

    def test_full_hybrid_detector_pipeline(self):
        """Verify end-to-end execution of HybridCropDiseaseDetector."""
        detector = HybridCropDiseaseDetector(backbone_name="mobilenet_v3_small", use_tta=True)
        result = detector.detect(self.test_img, crop_hint="Cotton", language="mr")

        self.assertIn("disease_id", result)
        self.assertIn("disease_name", result)
        self.assertIn("confidence_score", result)
        self.assertIn("severity_percentage", result)
        self.assertIn("explainable_heatmap", result)
        self.assertIn("severity_map", result)
        self.assertIn("action_recommendation", result)
        self.assertTrue(result["explainable_heatmap"].startswith("data:image/jpeg;base64,"))
        self.assertTrue(result["severity_map"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(len(result["benefits"]), 4)


if __name__ == "__main__":
    unittest.main()
