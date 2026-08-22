"""
Core Vision Package for Hybrid Early-Stage Crop Disease Detection.
"""

from core.vision.deep_cnn_branch import DeepCNNBranch
from core.vision.handcrafted_features import HandcraftedFeatureExtractor
from core.vision.lesion_segmentation import LesionSegmentationBranch
from core.vision.attention_fusion import CrossModalAttentionFusion
from core.vision.grad_cam import GradCAMExplainer
from core.vision.tta_augmentor import TestTimeAugmentor
from core.vision.early_warning_module import EarlyWarningModule
from core.vision.hybrid_detector import HybridCropDiseaseDetector

__all__ = [
    "DeepCNNBranch",
    "HandcraftedFeatureExtractor",
    "LesionSegmentationBranch",
    "CrossModalAttentionFusion",
    "GradCAMExplainer",
    "TestTimeAugmentor",
    "EarlyWarningModule",
    "HybridCropDiseaseDetector",
]
