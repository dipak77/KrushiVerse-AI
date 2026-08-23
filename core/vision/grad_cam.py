"""
Grad-CAM Explainability Module for Visual Interpretability (Branch Explainability).
Implements Grad-CAM++ and LayerCAM highlighting visual disease regions.
"""

from typing import Tuple, Optional, Dict, List
import base64
import numpy as np
import cv2
import torch
import torch.nn.functional as F


class GradCAMExplainerV12:
    """Computes gradient-weighted class activation maps (Grad-CAM / Grad-CAM++)."""

    def __init__(self, cnn_branch, fusion_head=None):
        self.cnn_branch = cnn_branch
        self.fusion_head = fusion_head
        self._activations = None
        self._gradients = None
        self._hooks = []

    def _register_hooks(self):
        """Register forward and backward hooks with autograd gradient retention."""
        for h in self._hooks:
            h.remove()
        self._hooks = []

        def forward_hook(module, inp, out):
            self._activations = out
            if out.requires_grad:
                out.retain_grad()

        def backward_hook(module, grad_in, grad_out):
            self._gradients = grad_out[0]

        target_layer = None
        for m in reversed(list(self.cnn_branch.features.modules())):
            if isinstance(m, torch.nn.Conv2d):
                target_layer = m
                break

        if target_layer is not None:
            self._hooks.append(target_layer.register_forward_hook(forward_hook))
            if hasattr(target_layer, "register_full_backward_hook"):
                self._hooks.append(target_layer.register_full_backward_hook(backward_hook))
            else:
                self._hooks.append(target_layer.register_backward_hook(backward_hook))

    def generate_heatmap(
        self,
        image_tensor: torch.Tensor,
        handcrafted_tensor: torch.Tensor,
        severity_tensor: Optional[torch.Tensor] = None,
        severity_pct: Optional[torch.Tensor] = None,
        target_class_idx: int = 0,
        method: str = "gradcam++",
        env_tensor: Optional[torch.Tensor] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Compute Grad-CAM activation map for the given target class index.

        Returns:
            heatmap_norm: 2D float array (0.0 to 1.0) of activation intensities
            cam_colored: 3D uint8 BGR colored heatmap
        """
        self.cnn_branch.eval()
        if self.fusion_head is not None:
            self.fusion_head.eval()

        self._register_hooks()
        try:
            self.cnn_branch.zero_grad()
            if self.fusion_head is not None:
                self.fusion_head.zero_grad()

            if not image_tensor.requires_grad:
                image_tensor = image_tensor.clone().detach().requires_grad_(True)

            pooled_feat, spatial_maps = self.cnn_branch(image_tensor)

            if self.fusion_head is None:
                logits = pooled_feat
            else:
                try:
                    logits, _, _ = self.fusion_head(
                        pooled_feat, handcrafted_tensor, severity_tensor, severity_pct, env_tensor
                    )
                except Exception:
                    logits, _, _ = self.fusion_head(pooled_feat, handcrafted_tensor)

            if target_class_idx >= logits.shape[1]:
                target_class_idx = int(torch.argmax(logits[0]).item())

            target_score = logits[0, target_class_idx]
            target_score.backward(retain_graph=True)

            gradients = self._gradients if self._gradients is not None else self.cnn_branch.gradient
            activations = self._activations if self._activations is not None else self.cnn_branch.activations

            if gradients is None or activations is None:
                activations = spatial_maps
                weights = torch.mean(activations, dim=(2, 3), keepdim=True)
            else:
                if method == "gradcam++":
                    grads_power_2 = gradients**2
                    grads_power_3 = grads_power_2 * gradients
                    sum_activations = torch.sum(activations, dim=(2, 3), keepdim=True)
                    eps = 1e-8
                    alpha_num = grads_power_2
                    alpha_denom = 2 * grads_power_2 + sum_activations * grads_power_3
                    alpha_denom = torch.where(alpha_denom != 0.0, alpha_denom, torch.ones_like(alpha_denom) * eps)
                    alphas = alpha_num / alpha_denom
                    weights = torch.sum(alphas * F.relu(gradients), dim=(2, 3), keepdim=True)
                else:
                    weights = torch.mean(gradients, dim=(2, 3), keepdim=True)

            cam = torch.sum(weights * activations, dim=1, keepdim=True)
            cam = F.relu(cam)
            cam_np = cam.squeeze().detach().cpu().numpy()

            if cam_np.ndim == 3:
                cam_np = cam_np[0]

            _, _, H_input, W_input = image_tensor.shape
            heatmap_resized = cv2.resize(cam_np, (W_input, H_input), interpolation=cv2.INTER_LINEAR)

            c_min, c_max = heatmap_resized.min(), heatmap_resized.max()
            if c_max > c_min:
                heatmap_norm = (heatmap_resized - c_min) / (c_max - c_min)
            else:
                heatmap_norm = np.zeros_like(heatmap_resized)

            heatmap_uint8 = np.uint8(255 * heatmap_norm)
            cam_colored = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)

            return heatmap_norm, cam_colored
        finally:
            self.cleanup()
            self._activations = None
            self._gradients = None

    def overlay_heatmap(
        self,
        original_rgb: np.ndarray,
        heatmap_norm: np.ndarray,
        alpha: float = 0.35,
        colormap: int = cv2.COLORMAP_JET,
    ) -> np.ndarray:
        """Overlay colorized Grad-CAM heatmap onto the original RGB leaf photograph."""
        h, w = original_rgb.shape[:2]
        heatmap_scaled = cv2.resize(heatmap_norm, (w, h), interpolation=cv2.INTER_LINEAR)
        heatmap_uint8 = np.uint8(255 * heatmap_scaled)
        colored_bgr = cv2.applyColorMap(heatmap_uint8, colormap)
        colored_rgb = cv2.cvtColor(colored_bgr, cv2.COLOR_BGR2RGB)

        overlay = cv2.addWeighted(
            original_rgb.astype(np.float32), 1.0 - alpha, colored_rgb.astype(np.float32), alpha, 0
        )
        return overlay.astype(np.uint8)

    @staticmethod
    def encode_image_to_base64(img_rgb: np.ndarray, format_ext: str = ".jpg", quality: int = 85) -> str:
        """Encode an RGB or single-channel NumPy image array to a Base64 data URL string."""
        if len(img_rgb.shape) == 2:
            img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_GRAY2BGR)
        elif img_rgb.shape[2] == 4:
            img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGBA2BGR)
        else:
            img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)

        if format_ext.lower() in [".jpg", ".jpeg"]:
            success, buffer = cv2.imencode(".jpg", img_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
            mime = "image/jpeg"
        elif format_ext.lower() == ".webp":
            success, buffer = cv2.imencode(".webp", img_bgr, [int(cv2.IMWRITE_WEBP_QUALITY), quality])
            mime = "image/webp"
        else:
            success, buffer = cv2.imencode(".png", img_bgr)
            mime = "image/png"

        if not success:
            return ""
        b64_str = base64.b64encode(buffer).decode("utf-8")
        return f"data:{mime};base64,{b64_str}"

    def cleanup(self):
        for h in self._hooks:
            h.remove()
        self._hooks = []

    def __del__(self):
        self.cleanup()


# Alias for backward compatibility
GradCAMExplainer = GradCAMExplainerV12
