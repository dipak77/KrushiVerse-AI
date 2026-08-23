"""
Unified Multi-Organ Multimodal Hybrid Crop Disease Detection System.
Orchestrates:
  - Phase 1: Organ & ROI Localizer (Leaf, Boll, Fruit, Stem)
  - Phase 2: Deep Vision Foundation Backbone (ConvNeXt, DINOv2, EfficientNet, MobileNet)
  - Phase 3: Handcrafted Texture/Color Branch (GLCM, LBP, Color Moments)
  - Phase 4: Multi-Organ Adaptive Lesion Segmentation (ExGR, Lab, HSV)
  - Phase 5: 4-Branch Multimodal Cross-Attention Fusion (Vision + Texture + Lesion + Weather/Phenology Priors)
  - Phase 6: Evidential Deep Learning (EDL) Uncertainty & Out-of-Distribution (OOD) Calibration
  - Phase 7: Grad-CAM++ Visual Explainability & Multi-View TTA
  - Phase 8: Early-Warning Advisory & Localized Agronomic Engine
"""

from typing import Dict, Any, Union, Optional
import numpy as np
import cv2
from PIL import Image
import torch

from core.vision.deep_cnn_branch import DeepCNNBranch
from core.vision.organ_detector import PlantOrganDetector
from core.vision.handcrafted_features import HandcraftedFeatureExtractor
from core.vision.lesion_segmentation import LesionSegmentationBranch
from core.vision.attention_fusion import CrossModalAttentionFusion
from core.vision.grad_cam import GradCAMExplainer
from core.vision.tta_augmentor import TestTimeAugmentor
from core.vision.early_warning_module import EarlyWarningModule

# Standard agricultural disease taxonomy mapping
DISEASE_CLASSES = [
    {"id": "healthy", "en": "Healthy Crop", "mr": "निरोगी पीक", "hi": "स्वस्थ फसल", "crop": "General"},
    {"id": "cotton_bollworm", "en": "Cotton Bollworm", "mr": "कापूस बोंड अळी", "hi": "कपास गुलाबी इल्ली", "crop": "Cotton"},
    {"id": "cotton_bacterial_blight", "en": "Cotton Bacterial Blight", "mr": "कापूस जिवाणू करपा (काळी गाठ)", "hi": "कपास जीवाणु झुलसा", "crop": "Cotton"},
    {"id": "soybean_yellow_mosaic", "en": "Soybean Yellow Mosaic Virus", "mr": "सोयाबीन पिवळा मोझॅक", "hi": "सोयाबीन पीला मोज़ेक", "crop": "Soybean"},
    {"id": "soybean_rust", "en": "Soybean Rust", "mr": "सोयाबीन तांबेरा", "hi": "सोयाबीन गेरूई / रस्ट", "crop": "Soybean"},
    {"id": "tomato_early_blight", "en": "Tomato Early Blight", "mr": "टोमॅटो अल्टरनेरिया करपा", "hi": "टमाटर अगेती झुलसा", "crop": "Tomato"},
    {"id": "tomato_late_blight", "en": "Tomato Late Blight", "mr": "टोमॅटो लेट ब्लाईट (तांबूस करपा)", "hi": "टमाटर पछेती झुलसा", "crop": "Tomato"},
    {"id": "tomato_leaf_curl", "en": "Tomato Leaf Curl Virus", "mr": "टोमॅटो चुरडा-मुरडा (लीफ कर्ल)", "hi": "टमाटर पर्ण कुंचन", "crop": "Tomato"},
    {"id": "pomegranate_bacterial_blight", "en": "Pomegranate Bacterial Blight (Telya)", "mr": "डाळिंब तेल्या रोग", "hi": "अनार तेल्या रोग", "crop": "Pomegranate"},
    {"id": "grape_powdery_mildew", "en": "Grape Powdery Mildew", "mr": "द्राक्ष भुरी रोग", "hi": "अंगूर चूर्णिल आसिता (भूरी)", "crop": "Grape"},
    {"id": "grape_downy_mildew", "en": "Grape Downy Mildew", "mr": "द्राक्ष केवडा रोग", "hi": "अंगूर डाउनी मिल्ड्यू", "crop": "Grape"},
    {"id": "sugarcane_red_rot", "en": "Sugarcane Red Rot", "mr": "ऊस तांबडा कुजव्या (रेड रॉट)", "hi": "गन्ना लाल सड़न", "crop": "Sugarcane"},
    {"id": "wheat_rust", "en": "Wheat Stripe/Leaf Rust", "mr": "गहू तांबेरा रोग", "hi": "गेहूं रतुआ / गेरूई", "crop": "Wheat"},
    {"id": "rice_blast", "en": "Rice Blast", "mr": "भात कडा करपा (ब्लास्ट)", "hi": "धान झोंका रोग (ब्लास्ट)", "crop": "Rice"},
    {"id": "chilli_leaf_curl", "en": "Chilli Leaf Curl & Thrips", "mr": "मिरची बोकड्या व थ्रिप्स", "hi": "मिर्च मरोड़िया / थ्रिप्स", "crop": "Chilli"},
    {"id": "onion_purple_blotch", "en": "Onion Purple Blotch", "mr": "कांदा जांभळा करपा", "hi": "प्याज बैंगनी धब्बा", "crop": "Onion"},
]


class HybridCropDiseaseDetector:
    """Production-grade hybrid crop disease detector combining foundation models, organ detection,

    lesion segmentation, multimodal cross-attention, evidential uncertainty, Grad-CAM, and TTA.
    """

    def __init__(
        self,
        backbone_name: str = "mobilenet_v3_small",
        device: Optional[str] = None,
        use_tta: bool = True,
        checkpoint_path: Optional[str] = None,
    ):
        if device is None:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = torch.device(device)

        self.use_tta = use_tta
        self.disease_classes = DISEASE_CLASSES
        num_classes = len(self.disease_classes)

        # 1. Branch 1: Deep Vision Backbone (ConvNeXt, DINOv2, MobileNet, ResNet)
        self.cnn_branch = DeepCNNBranch(backbone_name=backbone_name, pretrained=True).to(self.device)
        self.cnn_branch.register_gradcam_hooks()

        # 2. Plant Organ & ROI Localizer
        self.organ_detector = PlantOrganDetector()

        # 3. Branch 2: Handcrafted Feature Extractor
        self.handcrafted_extractor = HandcraftedFeatureExtractor()

        # 4. Branch 3: Multi-Organ Lesion Segmentation & Severity Engine
        self.segmentation_branch = LesionSegmentationBranch()

        # 5. Attention-based 4-Branch Multimodal Fusion Head
        self.fusion_head = CrossModalAttentionFusion(
            cnn_dim=self.cnn_branch.feature_dim,
            handcrafted_dim=40,
            severity_dim=5,
            env_dim=6,
            embed_dim=256,
            num_heads=4,
            num_classes=num_classes,
        ).to(self.device)

        # Optional: Load custom trained unified checkpoints
        if checkpoint_path is not None:
            self.load_checkpoint(checkpoint_path)

        # 6. Grad-CAM Explainer
        self.gradcam_explainer = GradCAMExplainer(self.cnn_branch, self.fusion_head)

        # 7. Test-Time Augmentation Engine
        self.tta_augmentor = TestTimeAugmentor(num_augmentations=5)

        # 8. Severity / Early-Warning Engine
        self.early_warning_module = EarlyWarningModule()

    def load_checkpoint(self, checkpoint_path: str):
        """Load trained weights for CNN backbone and Attention Fusion head."""
        try:
            checkpoint = torch.load(checkpoint_path, map_location=self.device)
            if "cnn_state_dict" in checkpoint:
                self.cnn_branch.load_state_dict(checkpoint["cnn_state_dict"], strict=False)
            elif "backbone" in checkpoint:
                self.cnn_branch.features.load_state_dict(checkpoint["backbone"], strict=False)

            if "fusion_state_dict" in checkpoint:
                self.fusion_head.load_state_dict(checkpoint["fusion_state_dict"], strict=False)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Failed to load checkpoint {checkpoint_path}: {e}")

    def _load_rgb_image(self, image_input: Union[str, bytes, Image.Image, np.ndarray]) -> np.ndarray:
        """Convert diverse input types into a standardized NumPy RGB array with dimension safety."""
        if isinstance(image_input, str):
            img = cv2.imread(image_input)
            if img is None:
                raise ValueError(f"Failed to read image from path: {image_input}")
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        elif isinstance(image_input, bytes):
            nparr = np.frombuffer(image_input, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                raise ValueError("Failed to decode image from raw bytes")
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        elif isinstance(image_input, Image.Image):
            rgb = np.array(image_input.convert("RGB"))
        elif isinstance(image_input, np.ndarray):
            if len(image_input.shape) == 2:
                rgb = cv2.cvtColor(image_input, cv2.COLOR_GRAY2RGB)
            elif image_input.shape[2] == 4:
                rgb = cv2.cvtColor(image_input, cv2.COLOR_RGBA2RGB)
            else:
                rgb = image_input.copy()
        else:
            raise TypeError(f"Unsupported image input type: {type(image_input)}")

        if rgb.shape[0] < 10 or rgb.shape[1] < 10:
            raise ValueError(f"Image dimensions too small ({rgb.shape[0]}x{rgb.shape[1]}), minimum 10x10 required")

        return rgb

    def detect(
        self,
        image_input: Union[str, bytes, Image.Image, np.ndarray],
        crop_hint: Optional[str] = None,
        environmental_context: Optional[Dict[str, float]] = None,
        language: str = "mr",
    ) -> Dict[str, Any]:
        """Execute the full multi-branch hybrid diagnosis pipeline with organ awareness and weather priors.

        Returns:
            Disease Class + Organ Type + Severity Level + Uncertainty Score + Heatmap + Action Plan.
        """
        rgb_img = self._load_rgb_image(image_input)
        h, w = rgb_img.shape[:2]

        # ─── STAGE 1: Plant Organ & ROI Localization ───
        organ_info = self.organ_detector.detect_organ(rgb_img)
        detected_organ = organ_info["organ_type"]

        # ─── STAGE 2: Multi-Organ Lesion Segmentation & Quantitative Severity ───
        seg_results = self.segmentation_branch.analyze(rgb_img, organ_hint=detected_organ)
        severity_pct = seg_results["severity_percentage"]
        lesion_spots = seg_results["lesion_spot_count"]
        plant_pixels = seg_results.get("plant_pixels", seg_results.get("leaf_pixels", 0))
        total_pixels = max(h * w, 1)
        plant_ratio = float(seg_results.get("leaf_info", {}).get("plant_ratio", plant_pixels / total_pixels))
        is_early = 1.0 if severity_pct < 1.0 else 0.0

        # Construct 5-dimensional severity representation for fusion head
        severity_feat_vec = [
            severity_pct / 100.0,
            min(float(lesion_spots) / 50.0, 1.0),
            plant_ratio,
            min(float(plant_pixels) / total_pixels, 1.0),
            is_early,
        ]
        severity_tensor = torch.tensor(severity_feat_vec, dtype=torch.float32).unsqueeze(0).to(self.device)
        severity_pct_tensor = torch.tensor([[severity_pct]], dtype=torch.float32).to(self.device)

        # ─── STAGE 3: Environmental Context Tensor (Weather + Phenology Priors) ───
        if environmental_context:
            temp_n = float(np.clip((environmental_context.get("temperature", 28.0) - 10.0) / 35.0, 0.0, 1.0))
            hum_n = float(np.clip(environmental_context.get("humidity", 70.0) / 100.0, 0.0, 1.0))
            rain_n = float(np.clip(environmental_context.get("rainfall", 0.0) / 50.0, 0.0, 1.0))
            das_n = float(np.clip(environmental_context.get("days_after_sowing", 60.0) / 180.0, 0.0, 1.0))
            is_mon = float(environmental_context.get("is_monsoon", 1.0))
            is_kh = float(environmental_context.get("is_kharif", 1.0))
            env_vec = [temp_n, hum_n, rain_n, das_n, is_mon, is_kh]
        else:
            env_vec = [0.56, 0.70, 0.0, 0.50, 1.0, 1.0]
        env_tensor = torch.tensor(env_vec, dtype=torch.float32).unsqueeze(0).to(self.device)

        # ─── STAGE 4: Handcrafted Feature Extraction ───
        hand_feat, hand_breakdown = self.handcrafted_extractor.extract_feature_vector(
            rgb_img,
            leaf_mask=seg_results.get("leaf_mask"),
            lesion_mask=seg_results.get("lesion_mask"),
        )
        hand_tensor = torch.tensor(hand_feat, dtype=torch.float32).unsqueeze(0).to(self.device)

        # ─── STAGE 5: Deep Visual Backbone + 4-Branch Fusion Head (with TTA) ───
        if self.use_tta:
            avg_probs, top_class_idx, confidence = self.tta_augmentor.predict_with_tta(
                rgb_img,
                self.cnn_branch,
                self.handcrafted_extractor,
                self.fusion_head,
                self.device,
                lesion_branch=self.segmentation_branch,
                env_tensor=env_tensor,
            )
            # Run one fusion pass for info breakdown
            input_tensor = self.cnn_branch.prepare_input(rgb_img, self.device)
            pooled_feat, _ = self.cnn_branch(input_tensor)
            _, _, fusion_info = self.fusion_head(pooled_feat, hand_tensor, severity_tensor, severity_pct_tensor, env_tensor)
        else:
            input_tensor = self.cnn_branch.prepare_input(rgb_img, self.device)
            pooled_feat, _ = self.cnn_branch(input_tensor)
            logits, _, fusion_info = self.fusion_head(
                pooled_feat, hand_tensor, severity_tensor, severity_pct_tensor, env_tensor
            )
            probs = torch.softmax(logits, dim=-1)
            confidence, top_class_idx = torch.max(probs, dim=-1)
            top_class_idx = int(top_class_idx.item())
            confidence = float(confidence.item())

        # Target disease metadata
        target_disease = self.disease_classes[top_class_idx % len(self.disease_classes)]
        uncertainty = float(fusion_info.get("epistemic_uncertainty", 0.15))
        is_ood = bool(fusion_info.get("is_out_of_distribution", False) or organ_info["organ_type"] == "non_plant")

        # ─── STAGE 6: Grad-CAM Visual Explainability ───
        input_tensor_single = self.cnn_branch.prepare_input(rgb_img, self.device)
        heatmap_norm, _ = self.gradcam_explainer.generate_heatmap(
            input_tensor_single,
            hand_tensor,
            severity_tensor=severity_tensor,
            severity_pct=severity_pct_tensor,
            target_class_idx=top_class_idx,
            env_tensor=env_tensor,
        )
        gradcam_overlay = self.gradcam_explainer.overlay_heatmap(rgb_img, heatmap_norm)

        # Encode heatmaps & segmentation maps to Base64
        heatmap_b64 = self.gradcam_explainer.encode_image_to_base64(gradcam_overlay)
        severity_map_b64 = self.gradcam_explainer.encode_image_to_base64(seg_results["severity_map"])
        lesion_mask_b64 = self.gradcam_explainer.encode_image_to_base64(seg_results["lesion_mask"])

        # ─── STAGE 7: Severity & Early-Warning Advisory Engine ───
        early_warning = self.early_warning_module.evaluate_risk(
            disease_name=target_disease[language] if language in target_disease else target_disease["en"],
            crop_name=crop_hint or target_disease.get("crop", "Crop"),
            severity_percentage=severity_pct,
            lesion_spot_count=lesion_spots,
            confidence_score=confidence,
            plant_ratio=plant_ratio,
            organ_type=detected_organ,
            uncertainty=uncertainty,
        )

        return {
            "disease_id": target_disease["id"],
            "disease_name": target_disease.get(language, target_disease["en"]),
            "disease_names_multilingual": {
                "en": target_disease["en"],
                "mr": target_disease["mr"],
                "hi": target_disease["hi"],
            },
            "crop": target_disease.get("crop", "General"),
            "organ_detected": detected_organ,
            "organ_confidence": organ_info["confidence"],
            "organ_bbox": organ_info["bbox"],
            "confidence_score": round(confidence, 4),
            "epistemic_uncertainty": round(uncertainty, 4),
            "is_out_of_distribution": is_ood,
            "severity_level": early_warning["titles"].get(language, early_warning["titles"]["en"]),
            "severity_percentage": severity_pct,
            "lesion_spot_count": lesion_spots,
            "risk_level": early_warning["risk_level"],
            "urgency": early_warning["urgency"],
            "action_recommendation": early_warning["recommendations"].get(language, early_warning["recommendations"]["en"]),
            "explainable_heatmap": heatmap_b64,
            "severity_map": severity_map_b64,
            "segmentation_mask": lesion_mask_b64,
            "branch_weights": fusion_info.get("branch_weights", {}),
            "handcrafted_summary": {
                "contrast": hand_breakdown["glcm"]["contrast"],
                "homogeneity": hand_breakdown["glcm"]["homogeneity"],
                "correlation": hand_breakdown["glcm"]["correlation"],
            },
            "benefits": [
                "Organ-Aware Detection (Leaves, Bolls, Fruits, Stems)",
                "Multimodal Context Fusion (Weather + Phenology Priors)",
                "Calibrated Evidential Uncertainty (OOD Guard)",
                "Interpretable (Grad-CAM Activation Heatmaps)",
            ],
        }
