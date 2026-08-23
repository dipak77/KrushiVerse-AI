"""
Core Vision Package for Hybrid Multi-Organ Early-Stage Crop Disease Detection.
"""

from core.vision.deep_cnn_branch import DeepCNNBranch, DeepCNNBranchV12
from core.vision.organ_detector import PlantOrganDetector
from core.vision.handcrafted_features import HandcraftedFeatureExtractor, HandcraftedFeatureExtractorV12
from core.vision.lesion_segmentation import LesionSegmentationBranch, LesionSegmentationBranchV12
from core.vision.attention_fusion import CrossModalAttentionFusion, CrossModalAttentionFusionV12
from core.vision.grad_cam import GradCAMExplainer, GradCAMExplainerV12
from core.vision.tta_augmentor import TestTimeAugmentor, TestTimeAugmentorV12
from core.vision.early_warning_module import EarlyWarningModule, EarlyWarningModuleV12
from core.vision.hybrid_detector import HybridCropDiseaseDetector

__all__ = [
    "DeepCNNBranch",
    "DeepCNNBranchV12",
    "PlantOrganDetector",
    "HandcraftedFeatureExtractor",
    "HandcraftedFeatureExtractorV12",
    "LesionSegmentationBranch",
    "LesionSegmentationBranchV12",
    "CrossModalAttentionFusion",
    "CrossModalAttentionFusionV12",
    "GradCAMExplainer",
    "GradCAMExplainerV12",
    "TestTimeAugmentor",
    "TestTimeAugmentorV12",
    "EarlyWarningModule",
    "EarlyWarningModuleV12",
    "HybridCropDiseaseDetector",
]
