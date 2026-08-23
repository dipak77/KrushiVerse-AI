"""
Comprehensive Unit Tests for Hybrid Multi-Organ Crop Disease Detection System.
Tests all 5 phases: Organ Localization, Foundation Backbones, Multi-Organ Lesion Segmentation,
Multimodal Environmental Fusion, Evidential Deep Learning Uncertainty, Grad-CAM, TTA, and Early-Warning.
"""

import unittest
import numpy as np
import cv2
import torch

from core.vision.deep_cnn_branch import DeepCNNBranch, DeepCNNBranchV12
from core.vision.organ_detector import PlantOrganDetector
from core.vision.handcrafted_features import HandcraftedFeatureExtractor, HandcraftedFeatureExtractorV12
from core.vision.lesion_segmentation import LesionSegmentationBranch, LesionSegmentationBranchV12
from core.vision.attention_fusion import CrossModalAttentionFusion, CrossModalAttentionFusionV12
from core.vision.grad_cam import GradCAMExplainer, GradCAMExplainerV12
from core.vision.tta_augmentor import TestTimeAugmentor, TestTimeAugmentorV12
from core.vision.early_warning_module import EarlyWarningModule, EarlyWarningModuleV12
from core.vision.hybrid_detector import HybridCropDiseaseDetector


class TestHybridCropDiseaseDetection(unittest.TestCase):
    """Test suite validating all components of the next-gen agricultural vision architecture."""

    def setUp(self):
        # 1. Synthetic Leaf RGB test image (224 x 224) with green leaf & simulated lesion spot
        self.leaf_img = np.zeros((224, 224, 3), dtype=np.uint8)
        self.leaf_img[:, :] = [30, 20, 15]  # Soil background
        cv2.ellipse(self.leaf_img, (112, 112), (80, 60), 30, 0, 360, (40, 180, 60), -1)  # Green leaf
        cv2.circle(self.leaf_img, (130, 100), 12, (180, 160, 40), -1)  # Lesion spot
        cv2.circle(self.leaf_img, (100, 120), 8, (160, 90, 30), -1)

        # 2. Synthetic Cotton Boll RGB test image (circular green body + tan/brown bracts)
        self.boll_img = np.zeros((224, 224, 3), dtype=np.uint8)
        self.boll_img[:, :] = [35, 25, 20]  # Soil background
        cv2.circle(self.boll_img, (112, 112), 65, (70, 165, 80), -1)  # Spherical green boll
        # Brown/tan drying bracts around boll (RGB: R=180, G=120, B=60)
        cv2.ellipse(self.boll_img, (112, 55), (35, 14), 0, 0, 360, (180, 120, 60), -1)
        cv2.ellipse(self.boll_img, (55, 130), (14, 30), 20, 0, 360, (170, 110, 55), -1)
        cv2.ellipse(self.boll_img, (165, 130), (14, 30), -20, 0, 360, (170, 110, 55), -1)
        # Necrotic lesion / bollworm hole
        cv2.circle(self.boll_img, (112, 112), 10, (40, 30, 20), -1)

        self.test_img = self.leaf_img

    def test_plant_organ_detector(self):
        """Verify plant organ detection and bounding box localization (Leaf vs Boll vs Non-Plant)."""
        detector = PlantOrganDetector()

        # Leaf detection
        leaf_res = detector.detect_organ(self.leaf_img)
        self.assertEqual(leaf_res["organ_type"], "leaf")
        self.assertGreater(leaf_res["confidence"], 0.60)
        self.assertEqual(len(leaf_res["bbox"]), 4)

        # Cotton boll detection
        boll_res = detector.detect_organ(self.boll_img)
        self.assertEqual(boll_res["organ_type"], "boll")
        self.assertGreater(boll_res["confidence"], 0.65)
        self.assertTrue(boll_res["is_boll"])

        # Non-plant detection (pure black/noise image)
        blank_img = np.zeros((224, 224, 3), dtype=np.uint8)
        non_plant_res = detector.detect_organ(blank_img)
        self.assertEqual(non_plant_res["organ_type"], "non_plant")

    def test_branch1_deep_cnn_and_foundation_backbones(self):
        """Verify Deep CNN and ConvNeXt branch forward pass and feature dimensions."""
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

    def test_branch3_multi_organ_lesion_segmentation(self):
        """Verify multi-organ ExGR/Lab/HSV segmentation and non-negative severity calculation on bolls."""
        segmenter = LesionSegmentationBranch()

        # Test on Cotton Boll
        boll_results = segmenter.analyze(self.boll_img, organ_hint="boll")
        self.assertGreater(boll_results["plant_pixels"], 500)
        self.assertGreaterEqual(boll_results["severity_percentage"], 0.0)
        self.assertLessEqual(boll_results["severity_percentage"], 100.0)
        self.assertGreaterEqual(boll_results["lesion_spot_count"], 1)

    def test_multimodal_4branch_attention_fusion_and_edl(self):
        """Verify 4-branch Multimodal Attention Fusion with Weather/Phenology Priors and EDL uncertainty."""
        fusion = CrossModalAttentionFusion(
            cnn_dim=576, handcrafted_dim=40, severity_dim=5, env_dim=6, embed_dim=128, num_heads=2, num_classes=16
        )
        fusion.eval()

        dummy_cnn = torch.randn(2, 576)
        dummy_hand = torch.randn(2, 40)
        dummy_sev = torch.tensor([[0.05, 0.1, 0.4, 0.3, 0.0], [0.005, 0.02, 0.5, 0.4, 1.0]], dtype=torch.float32)
        dummy_pct = torch.tensor([[5.0], [0.5]], dtype=torch.float32)
        dummy_env = torch.tensor([[0.6, 0.85, 0.1, 0.4, 1.0, 1.0], [0.5, 0.60, 0.0, 0.3, 1.0, 1.0]], dtype=torch.float32)

        logits, fused_rep, info = fusion(dummy_cnn, dummy_hand, dummy_sev, dummy_pct, dummy_env)

        self.assertEqual(logits.shape, (2, 16))
        self.assertEqual(fused_rep.shape, (2, 128 * 4))
        self.assertIn("branch_weights", info)
        self.assertIn("environmental_priors", info["branch_weights"])
        self.assertIn("epistemic_uncertainty", info)
        self.assertGreaterEqual(info["epistemic_uncertainty"], 0.0)
        self.assertLessEqual(info["epistemic_uncertainty"], 1.0)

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
        sev_tensor = torch.tensor([[0.03, 0.04, 0.5, 0.4, 0.0]], dtype=torch.float32)
        sev_pct = torch.tensor([[3.0]], dtype=torch.float32)

        heatmap, cam_col = explainer.generate_heatmap(
            img_tensor, hand_tensor, severity_tensor=sev_tensor, severity_pct=sev_pct, target_class_idx=2
        )
        self.assertEqual(heatmap.shape, (224, 224))
        self.assertEqual(cam_col.shape, (224, 224, 3))

        overlay = explainer.overlay_heatmap(self.test_img, heatmap)
        self.assertEqual(overlay.shape, self.test_img.shape)

        b64 = explainer.encode_image_to_base64(overlay)
        self.assertTrue(b64.startswith("data:image/jpeg;base64,"))

    def test_test_time_augmentation(self):
        """Verify TTA multi-view augmentation, probability ensemble, and lesion branch integration."""
        tta = TestTimeAugmentor(num_augmentations=5)
        aug_list = tta.generate_augmented_images(self.test_img)
        self.assertEqual(len(aug_list), 5)

        cnn = DeepCNNBranch(backbone_name="mobilenet_v3_small", pretrained=False)
        extractor = HandcraftedFeatureExtractor()
        fusion = CrossModalAttentionFusion(
            cnn_dim=cnn.feature_dim, handcrafted_dim=40, embed_dim=128, num_classes=16
        )
        segmenter = LesionSegmentationBranch()

        probs, top_class, conf = tta.predict_with_tta(
            self.test_img, cnn, extractor, fusion, torch.device("cpu"), lesion_branch=segmenter
        )
        self.assertEqual(probs.shape, (1, 16))
        self.assertGreaterEqual(conf, 0.0)
        self.assertLessEqual(conf, 1.0)

    def test_early_warning_module(self):
        """Verify agricultural risk thresholding, input clamping, and multi-lingual alerts."""
        ew = EarlyWarningModule()

        # Mild early stage (< 5%)
        alert_early = ew.evaluate_risk("Soybean Yellow Mosaic", "Soybean", 3.5, 2, 0.92, plant_ratio=0.45)
        self.assertEqual(alert_early["risk_level"], "EARLY_STAGE_ALERT")
        self.assertEqual(alert_early["urgency"], "preventive")
        self.assertIn("निंबोळी", alert_early["recommendations"]["mr"])

        # Severe outbreak (> 20%) with crop-specific PHI/REI for Cotton
        alert_severe = ew.evaluate_risk("Cotton Bacterial Blight", "Cotton", 32.0, 15, 0.96, plant_ratio=0.6, organ_type="boll")
        self.assertIn(alert_severe["risk_level"], ["SEVERE_CRITICAL", "CRITICAL_OUTBREAK"])
        self.assertEqual(alert_severe["urgency"], "emergency_containment")
        self.assertIn("PHI 14", alert_severe["recommendations"]["en"])
        self.assertIn("REI 24", alert_severe["recommendations"]["en"])

        # Out-of-distribution non-plant image check
        alert_ood = ew.evaluate_risk("Unknown", "Cotton", 0.0, 0, 0.2, organ_type="non_plant", uncertainty=0.75)
        self.assertEqual(alert_ood["risk_level"], "NEEDS_PHOTO")
        self.assertTrue(alert_ood["needs_photo"])

    def test_full_hybrid_detector_with_boll_and_weather_context(self):
        """Verify end-to-end execution of next-gen HybridCropDiseaseDetector with cotton boll and weather priors."""
        detector = HybridCropDiseaseDetector(backbone_name="mobilenet_v3_small", use_tta=True)

        weather_priors = {
            "temperature": 29.5,
            "humidity": 82.0,
            "rainfall": 8.0,
            "days_after_sowing": 85.0,
            "is_monsoon": 1.0,
            "is_kharif": 1.0,
        }

        result = detector.detect(
            self.boll_img, crop_hint="Cotton", environmental_context=weather_priors, language="mr"
        )

        self.assertIn("disease_id", result)
        self.assertIn("organ_detected", result)
        self.assertEqual(result["organ_detected"], "boll")
        self.assertIn("epistemic_uncertainty", result)
        self.assertIn("branch_weights", result)
        self.assertIn("environmental_priors", result["branch_weights"])
        self.assertIn("confidence_score", result)
        self.assertGreaterEqual(result["severity_percentage"], 0.0)
        self.assertTrue(result["explainable_heatmap"].startswith("data:image/jpeg;base64,"))
        self.assertTrue(result["severity_map"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(len(result["benefits"]), 4)


if __name__ == "__main__":
    unittest.main()
