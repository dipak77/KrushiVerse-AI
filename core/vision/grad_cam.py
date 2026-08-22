"""
Grad-CAM Explainability Module for Visual Interpretability.
Generates Class Activation Maps (CAM) highlighting the visual evidence regions responsible for the diagnosis.
"""

from typing import Tuple
import base64
import numpy as np
import cv2
import torch
import torch.nn.functional as F


class GradCAMExplainer:
    """Computes gradient-weighted class activation mapping (Grad-CAM) for model explainability."""

    def __init__(self, cnn_branch, fusion_head):
        self.cnn_branch = cnn_branch
        self.fusion_head = fusion_head

    def generate_heatmap(
        self,
        image_tensor: torch.Tensor,
        handcrafted_tensor: torch.Tensor,
        target_class_idx: int,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute Grad-CAM heatmap for the given target class index.

        Returns:
            heatmap_norm: 2D float array (0.0 to 1.0) of activation intensities
            cam_colored: 3D uint8 BGR colored heatmap
        """
        self.cnn_branch.eval()
        self.fusion_head.eval()

        image_tensor = image_tensor.clone().requires_grad_(True)

        # Forward pass through CNN and Fusion
        pooled_feat, spatial_maps = self.cnn_branch(image_tensor)
        logits, _, _ = self.fusion_head(pooled_feat, handcrafted_tensor)

        # Zero gradients
        self.cnn_branch.zero_grad()
        self.fusion_head.zero_grad()

        # Score for target class
        target_score = logits[0, target_class_idx]
        target_score.backward(retain_graph=True)

        # Gradients and activations
        gradients = self.cnn_branch.gradient
        activations = self.cnn_branch.activations

        if gradients is None or activations is None:
            # Fallback: if hooks did not capture gradients, use activation energy
            activations = spatial_maps
            weights = torch.mean(activations, dim=(2, 3), keepdim=True)
        else:
            weights = torch.mean(gradients, dim=(2, 3), keepdim=True)

        # Weighted combination of feature maps
        cam = torch.sum(weights * activations, dim=1).squeeze(0)
        cam = F.relu(cam)  # Discard negative influences

        cam_np = cam.detach().cpu().numpy()
        cam_min, cam_max = cam_np.min(), cam_np.max()
        if cam_max > cam_min:
            cam_norm = (cam_np - cam_min) / (cam_max - cam_min)
        else:
            cam_norm = np.zeros_like(cam_np)

        # Resize to standard image resolution
        heatmap_resized = cv2.resize(cam_norm, (224, 224), interpolation=cv2.INTER_LINEAR)
        heatmap_uint8 = np.uint8(255 * heatmap_resized)
        cam_colored = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)

        return heatmap_resized, cam_colored

    def overlay_heatmap(
        self, original_rgb: np.ndarray, heatmap_norm: np.ndarray, alpha: float = 0.45
    ) -> np.ndarray:
        """Overlay colorized Grad-CAM heatmap onto the original RGB leaf photograph."""
        h, w = original_rgb.shape[:2]
        heatmap_scaled = cv2.resize(heatmap_norm, (w, h), interpolation=cv2.INTER_LINEAR)
        heatmap_uint8 = np.uint8(255 * heatmap_scaled)
        colored_cam = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)
        colored_cam_rgb = cv2.cvtColor(colored_cam, cv2.COLOR_BGR2RGB)

        overlay = cv2.addWeighted(original_rgb, 1.0 - alpha, colored_cam_rgb, alpha, 0)
        return overlay

    @staticmethod
    def encode_image_to_base64(img_rgb: np.ndarray, format_ext: str = ".jpg") -> str:
        """Encode an RGB NumPy image array to a Base64 data URL string."""
        img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
        success, buffer = cv2.imencode(format_ext, img_bgr)
        if not success:
            return ""
        b64_str = base64.b64encode(buffer).decode("utf-8")
        return f"data:image/jpeg;base64,{b64_str}"
