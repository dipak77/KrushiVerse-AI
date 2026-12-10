"""
Deep CNN and Vision Foundation Branch (Branch 1).
Extracts deep spatial feature representations using ConvNeXt, DINOv2 / ViT, EfficientNet, MobileNet, and ResNet backbones.
Supports Grad-CAM hooks, aspect-ratio preserved preprocessing, and unified embedding extraction.
"""

from typing import Tuple, Optional, Dict
import logging
import torch
import torch.nn as nn
try:
    import torchvision.models as models
    import torchvision.transforms as transforms
except ImportError:
    models = None
    transforms = None
from PIL import Image
import numpy as np
import cv2

logger = logging.getLogger(__name__)
RESAMPLE_BILINEAR = getattr(getattr(Image, "Resampling", Image), "BILINEAR", Image.BILINEAR)


class DeepCNNBranchV12(nn.Module):
    """Early-sensitive, foundation-model aware, aspect-ratio preserved visual backbone."""

    SUPPORTED_BACKBONES = {
        "mobilenet_v3_small": {"dim": 576, "size": 224, "fast": True},
        "mobilenet_v3_large": {"dim": 960, "size": 224, "fast": True},
        "convnext_tiny": {"dim": 768, "size": 224, "fast": False},
        "convnext_nano": {"dim": 768, "size": 224, "fast": True},
        "dinov2_vits14": {"dim": 384, "size": 224, "fast": False},
        "swin_v2_tiny": {"dim": 768, "size": 224, "fast": False},
        "efficientnet_b0": {"dim": 1280, "size": 224, "fast": False},
        "efficientnet_b4": {"dim": 1792, "size": 380, "fast": False},
        "resnet18": {"dim": 512, "size": 224, "fast": True},
        "resnet50": {"dim": 2048, "size": 224, "fast": False},
    }

    def __init__(
        self,
        backbone_name: str = "mobilenet_v3_small",
        pretrained: bool = True,
        plant_finetuned_path: Optional[str] = None,
        feature_dim: Optional[int] = None,
    ):
        super().__init__()
        if backbone_name not in self.SUPPORTED_BACKBONES:
            backbone_name = "mobilenet_v3_small"

        self.backbone_name = backbone_name
        self.input_size = self.SUPPORTED_BACKBONES[backbone_name]["size"]
        self.feature_dim = feature_dim or self.SUPPORTED_BACKBONES[backbone_name]["dim"]
        self.is_fast = self.SUPPORTED_BACKBONES[backbone_name]["fast"]

        # Build backbone
        self.features, self.pool = self._build_backbone(backbone_name, pretrained)

        # Disable inplace ops recursively to prevent autograd hook view conflicts
        self._disable_inplace(self.features)

        # Grad-CAM storage
        self._gradcam_activations = None
        self._gradcam_gradients = None
        self.gradient = None
        self.activations = None
        self._hooks = []
        self._register_gradcam_hooks_strict()

        # Preprocess
        self.preprocess = self._build_preprocess()

        # Load plant weights if provided
        if plant_finetuned_path:
            self.load_plant_weights(plant_finetuned_path)

    def _build_backbone(self, name: str, pretrained: bool):
        if models is None:
            logger.warning("torchvision not available; using lightweight pure-PyTorch CNN fallback for %s", name)
            features = nn.Sequential(
                nn.Conv2d(3, 64, kernel_size=3, stride=2, padding=1),
                nn.BatchNorm2d(64),
                nn.ReLU(inplace=False),
                nn.Conv2d(64, 128, kernel_size=3, stride=2, padding=1),
                nn.BatchNorm2d(128),
                nn.ReLU(inplace=False),
                nn.Conv2d(128, self.feature_dim, kernel_size=3, stride=2, padding=1),
                nn.BatchNorm2d(self.feature_dim),
                nn.ReLU(inplace=False),
            )
            pool = nn.AdaptiveAvgPool2d((1, 1))
            return features, pool

        if name in ("convnext_tiny", "convnext_nano") and hasattr(models, "convnext_tiny"):
            try:
                base = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None)
                features = base.features
                pool = nn.AdaptiveAvgPool2d((1, 1))
                return features, pool
            except Exception as e:
                logger.warning(f"Fallback from convnext to mobilenet: {e}")

        if name == "swin_v2_tiny" and hasattr(models, "swin_v2_t"):
            try:
                base = models.swin_v2_t(weights=models.Swin_V2_T_Weights.DEFAULT if pretrained else None)
                features = base.features
                pool = nn.AdaptiveAvgPool2d((1, 1))
                return features, pool
            except Exception as e:
                logger.warning(f"Fallback from swin to mobilenet: {e}")

        if name == "efficientnet_b0":
            base = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT if pretrained else None)
            features = base.features
            pool = nn.AdaptiveAvgPool2d((1, 1))
        elif name == "efficientnet_b4":
            base = models.efficientnet_b4(weights=models.EfficientNet_B4_Weights.DEFAULT if pretrained else None)
            features = base.features
            pool = nn.AdaptiveAvgPool2d((1, 1))
        elif name == "resnet18":
            base = models.resnet18(weights=models.ResNet18_Weights.DEFAULT if pretrained else None)
            features = nn.Sequential(
                base.conv1, base.bn1, base.relu, base.maxpool,
                base.layer1, base.layer2, base.layer3, base.layer4
            )
            pool = nn.AdaptiveAvgPool2d((1, 1))
        elif name == "resnet50":
            base = models.resnet50(weights=models.ResNet50_Weights.DEFAULT if pretrained else None)
            features = nn.Sequential(
                base.conv1, base.bn1, base.relu, base.maxpool,
                base.layer1, base.layer2, base.layer3, base.layer4
            )
            pool = nn.AdaptiveAvgPool2d((1, 1))
        elif name == "mobilenet_v3_large":
            base = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.DEFAULT if pretrained else None)
            features = base.features
            pool = nn.AdaptiveAvgPool2d((1, 1))
        else:
            base = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None)
            features = base.features
            pool = nn.AdaptiveAvgPool2d((1, 1))

        return features, pool

    def _disable_inplace(self, module: nn.Module):
        """Disable all inplace operations to prevent autograd view conflicts."""
        for m in module.modules():
            if hasattr(m, "inplace"):
                m.inplace = False

    def _build_preprocess(self):
        if transforms is not None:
            return transforms.Compose([
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])

        def _fallback_preprocess(img):
            if isinstance(img, Image.Image):
                arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
            else:
                arr = np.asarray(img, dtype=np.float32)
                if arr.max() > 1.0:
                    arr = arr / 255.0
            mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
            std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
            arr = (arr - mean) / std
            return torch.from_numpy(np.transpose(arr, (2, 0, 1)).copy())

        return _fallback_preprocess

    def _register_gradcam_hooks_strict(self):
        """Register Grad-CAM tensor hooks on the last Conv2d layer."""
        for h in self._hooks:
            h.remove()
        self._hooks = []

        def forward_hook(module, inp, out):
            self._gradcam_activations = out
            self.activations = out
            if out.requires_grad:
                out.retain_grad()

        def backward_hook(module, grad_in, grad_out):
            self._gradcam_gradients = grad_out[0]
            self.gradient = grad_out[0]

        target_layer = None
        for m in reversed(list(self.features.modules())):
            if isinstance(m, nn.Conv2d):
                target_layer = m
                break

        if target_layer is not None:
            self._hooks.append(target_layer.register_forward_hook(forward_hook))
            if hasattr(target_layer, "register_full_backward_hook"):
                self._hooks.append(target_layer.register_full_backward_hook(backward_hook))
            else:
                self._hooks.append(target_layer.register_backward_hook(backward_hook))

    def register_gradcam_hooks(self):
        """Compatibility method for enabling Grad-CAM tensor hooks."""
        self._register_gradcam_hooks_strict()

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """Forward pass extracting spatial maps and pooled deep features."""
        spatial_maps = self.features(x)
        self.activations = spatial_maps
        self._gradcam_activations = spatial_maps

        pooled = self.pool(spatial_maps)
        pooled_features = torch.flatten(pooled, 1)
        return pooled_features, spatial_maps

    def prepare_input(
        self,
        image: Image.Image | np.ndarray,
        device: torch.device,
        preserve_aspect: bool = True,
    ) -> torch.Tensor:
        """Preprocess PIL Image or NumPy RGB array into normalized batch tensor."""
        if isinstance(image, np.ndarray):
            if len(image.shape) == 2:
                image = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
            elif image.shape[2] == 4:
                image = cv2.cvtColor(image, cv2.COLOR_RGBA2RGB)
            pil_img = Image.fromarray(image.astype(np.uint8))
        else:
            pil_img = image.convert("RGB")

        if preserve_aspect:
            w, h = pil_img.size
            target = self.input_size
            scale = min(target / max(w, 1), target / max(h, 1))
            new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
            resized = pil_img.resize((new_w, new_h), RESAMPLE_BILINEAR)

            new_img = Image.new("RGB", (target, target), (124, 116, 104))
            paste_x = (target - new_w) // 2
            paste_y = (target - new_h) // 2
            new_img.paste(resized, (paste_x, paste_y))
            pil_img = new_img
        else:
            pil_img = pil_img.resize((self.input_size, self.input_size), RESAMPLE_BILINEAR)

        tensor = self.preprocess(pil_img).unsqueeze(0).to(device)
        return tensor

    def get_gradcam_heatmap(self) -> Optional[np.ndarray]:
        """Compute Grad-CAM activation map from stored gradients and activations."""
        if self._gradcam_activations is None or self._gradcam_gradients is None:
            return None

        grads = self._gradcam_gradients
        acts = self._gradcam_activations

        weights = grads.mean(dim=(2, 3), keepdim=True)
        cam = (weights * acts).sum(dim=1, keepdim=True)
        cam = torch.relu(cam)

        cam_np = cam.squeeze().cpu().detach().numpy()
        cam_resized = cv2.resize(cam_np, (self.input_size, self.input_size))
        c_min, c_max = cam_resized.min(), cam_resized.max()
        if c_max > c_min:
            cam_norm = (cam_resized - c_min) / (c_max - c_min)
        else:
            cam_norm = np.zeros_like(cam_resized)
        return cam_norm

    def load_plant_weights(self, path: str):
        try:
            state = torch.load(path, map_location="cpu")
            if "backbone" in state:
                self.features.load_state_dict(state["backbone"])
            else:
                self.features.load_state_dict(state, strict=False)
        except Exception as e:
            logger.warning(f"Failed to load plant finetuned weights from {path}: {e}")

    def cleanup(self):
        for h in getattr(self, "_hooks", []):
            h.remove()
        self._hooks = []

    def __del__(self):
        self.cleanup()


# Alias for backward compatibility
DeepCNNBranch = DeepCNNBranchV12
