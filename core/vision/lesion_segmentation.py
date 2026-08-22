"""
Lesion Segmentation and Severity Estimation Branch (Branch 3).
Implements Excess Green (ExG) vegetation masking, Otsu lesion segmentation, and quantitative severity scoring.
"""

from typing import Dict, Any, Tuple
import numpy as np
import cv2


class LesionSegmentationBranch:
    """Segments plant leaf from background and isolates diseased/chlorotic lesions."""

    def __init__(self, min_leaf_pixels: int = 100):
        self.min_leaf_pixels = min_leaf_pixels

    def segment_leaf(self, rgb_img: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Isolate plant leaf area using Excess Green Index (ExG = 2G - R - B) and HSV green range.

        Returns:
            leaf_mask: uint8 binary mask (255 for leaf, 0 for background)
            exg_normalized: float32 normalized ExG map
        """
        r = rgb_img[:, :, 0].astype(np.float32)
        g = rgb_img[:, :, 1].astype(np.float32)
        b = rgb_img[:, :, 2].astype(np.float32)

        # Excess Green Index: ExG = 2G - R - B
        exg = 2.0 * g - r - b
        exg_min, exg_max = exg.min(), exg.max()
        if exg_max > exg_min:
            exg_norm = (exg - exg_min) / (exg_max - exg_min)
        else:
            exg_norm = np.zeros_like(exg)

        # HSV Green / Yellow range filtering
        hsv = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2HSV)
        # Broader range for leaves (including yellowed/senescent leaves)
        lower_leaf = np.array([15, 25, 25], dtype=np.uint8)
        upper_leaf = np.array([95, 255, 255], dtype=np.uint8)
        hsv_mask = cv2.inRange(hsv, lower_leaf, upper_leaf)

        # ExG Otsu threshold
        exg_uint8 = (exg_norm * 255).astype(np.uint8)
        _, exg_mask = cv2.threshold(exg_uint8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Combine ExG and HSV masks with morphological refinement
        combined_mask = cv2.bitwise_or(exg_mask, hsv_mask)

        # Fill holes & remove small noise
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        leaf_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        leaf_mask = cv2.morphologyEx(leaf_mask, cv2.MORPH_OPEN, kernel, iterations=1)

        # Fallback: if mask too small, assume center crop is leaf
        if np.count_nonzero(leaf_mask) < self.min_leaf_pixels:
            h, w = leaf_mask.shape
            leaf_mask[int(h * 0.1) : int(h * 0.9), int(w * 0.1) : int(w * 0.9)] = 255

        return leaf_mask, exg_norm

    def segment_lesions(self, rgb_img: np.ndarray, leaf_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Isolate chlorotic, necrotic, and diseased spot regions on the segmented leaf tissue.

        Returns:
            lesion_mask: uint8 binary mask (255 for lesion, 0 for healthy leaf)
            severity_heatmap: uint8 colored RGB map overlaying leaf condition
        """
        # Convert to Lab and HSV color spaces
        lab = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2Lab)
        hsv = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2HSV)

        # In Lab space, 'b' channel highlights yellowing (chlorosis) and 'L' highlights necrosis
        l_chan = lab[:, :, 0]
        b_chan = lab[:, :, 2]
        s_chan = hsv[:, :, 1]

        # Extract only leaf pixels
        leaf_indices = leaf_mask > 0
        if not np.any(leaf_indices):
            return np.zeros_like(leaf_mask), np.zeros_like(rgb_img)

        # Color difference from healthy green reference
        # Healthy green in Lab is approximately [L=120, a=90, b=150]
        dist_from_green = np.abs(b_chan.astype(np.float32) - 150) + np.abs(l_chan.astype(np.float32) - 120)
        dist_leaf = dist_from_green[leaf_indices]

        # Otsu threshold on color divergence inside the leaf
        dist_uint8 = np.clip((dist_from_green / (dist_leaf.max() + 1e-6)) * 255, 0, 255).astype(np.uint8)
        masked_dist = np.zeros_like(dist_uint8)
        masked_dist[leaf_indices] = dist_uint8[leaf_indices]

        _, lesion_thresh = cv2.threshold(masked_dist[leaf_indices], 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        threshold_val = _

        lesion_mask = np.zeros_like(leaf_mask)
        lesion_mask[leaf_indices] = (dist_uint8[leaf_indices] > threshold_val).astype(np.uint8) * 255

        # Morphological cleanup on lesion spots
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        lesion_mask = cv2.morphologyEx(lesion_mask, cv2.MORPH_OPEN, kernel)
        lesion_mask = cv2.bitwise_and(lesion_mask, leaf_mask)

        # Build colored severity visual map (Healthy: Green, Mild: Yellow, Necrotic: Red)
        severity_map = rgb_img.copy()
        # Tint healthy leaf with subtle green boost
        healthy_mask = (leaf_mask > 0) & (lesion_mask == 0)
        severity_map[healthy_mask] = (severity_map[healthy_mask] * 0.7 + np.array([20, 180, 50]) * 0.3).astype(np.uint8)
        # Tint lesions with high-contrast red/orange alert
        severity_map[lesion_mask > 0] = (severity_map[lesion_mask > 0] * 0.4 + np.array([240, 50, 30]) * 0.6).astype(np.uint8)

        return lesion_mask, severity_map

    def analyze(self, rgb_img: np.ndarray) -> Dict[str, Any]:
        """Perform full vegetation masking, lesion segmentation, and severity quantification.

        Returns comprehensive segmentation metrics and mask arrays.
        """
        # Ensure 3-channel RGB
        if len(rgb_img.shape) == 2:
            rgb_img = cv2.cvtColor(rgb_img, cv2.COLOR_GRAY2RGB)
        elif rgb_img.shape[2] == 4:
            rgb_img = cv2.cvtColor(rgb_img, cv2.COLOR_RGBA2RGB)

        leaf_mask, exg_norm = self.segment_leaf(rgb_img)
        lesion_mask, severity_map = self.segment_lesions(rgb_img, leaf_mask)

        leaf_pixels = int(np.count_nonzero(leaf_mask))
        lesion_pixels = int(np.count_nonzero(lesion_mask))

        severity_pct = (lesion_pixels / max(leaf_pixels, 1)) * 100.0
        severity_pct = float(np.clip(severity_pct, 0.0, 100.0))

        # Count connected lesion spots
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(lesion_mask)
        # Exclude background label 0
        lesion_spot_count = max(0, num_labels - 1)

        # Severity stage classification
        if severity_pct < 5.0:
            stage_label = "Early / Initial Infection"
            risk_category = "low_early"
        elif severity_pct < 20.0:
            stage_label = "Moderate Stage"
            risk_category = "moderate_actionable"
        else:
            stage_label = "Severe Necrosis"
            risk_category = "severe_critical"

        return {
            "leaf_pixels": leaf_pixels,
            "lesion_pixels": lesion_pixels,
            "severity_percentage": round(severity_pct, 2),
            "lesion_spot_count": lesion_spot_count,
            "stage_label": stage_label,
            "risk_category": risk_category,
            "leaf_mask": leaf_mask,
            "lesion_mask": lesion_mask,
            "severity_map": severity_map,
        }
