"""
Deep CNN Feature Extraction Branch (Branch 1).
Extracts deep spatial feature representations using EfficientNet / MobileNet / ResNet backbones.
"""

from typing import Tuple, Optional
import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image
import numpy as np


class DeepCNNBranch(nn.Module):
    """Deep Convolutional Neural Network feature extractor with spatial feature hook support."""

    def __init__(self, backbone_name: str = "mobilenet_v3_small", pretrained: bool = True, feature_dim: int = 576):
        super().__init__()
        self.backbone_name = backbone_name
        self.feature_dim = feature_dim
        self.gradient = None
        self.activations = None

        # Build feature extraction backbone
        if backbone_name == "efficientnet_b0":
            base = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT if pretrained else None)
            self.features = base.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.feature_dim = 1280
        elif backbone_name == "resnet18":
            base = models.resnet18(weights=models.ResNet18_Weights.DEFAULT if pretrained else None)
            self.features = nn.Sequential(
                base.conv1,
                base.bn1,
                base.relu,
                base.maxpool,
                base.layer1,
                base.layer2,
                base.layer3,
                base.layer4,
            )
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.feature_dim = 512
        else:  # Default to fast, low-latency mobilenet_v3_small
            base = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None)
            self.features = base.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.feature_dim = 576

        # Disable inplace operations in backbone to prevent autograd hook view conflicts
        for m in self.features.modules():
            if hasattr(m, "inplace"):
                m.inplace = False

        # Standard ImageNet preprocessing
        self.preprocess = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

    def _save_gradient(self, grad):
        self.gradient = grad

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """Forward pass extracting spatial maps and pooled deep features.

        Args:
            x: Input image tensor (B, 3, 224, 224)

        Returns:
            pooled_features: (B, feature_dim)
            spatial_maps: (B, C, H, W)
        """
        spatial_maps = self.features(x)
        self.activations = spatial_maps
        if spatial_maps.requires_grad:
            spatial_maps.register_hook(self._save_gradient)

        pooled = self.pool(spatial_maps)
        pooled_features = torch.flatten(pooled, 1)
        return pooled_features, spatial_maps

    def register_gradcam_hooks(self):
        """Enable Grad-CAM tensor hooks during backward pass."""
        pass

    def prepare_input(self, image: Image.Image | np.ndarray, device: torch.device) -> torch.Tensor:
        """Preprocess PIL Image or NumPy RGB array into normalized batch tensor."""
        if isinstance(image, np.ndarray):
            image = Image.fromarray(image)
        tensor = self.preprocess(image).unsqueeze(0).to(device)
        return tensor
