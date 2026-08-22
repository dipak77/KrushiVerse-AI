"""
Lesion Segmentation and Severity Estimation Branch (Branch 3).
Implements Excess Green (ExG) vegetation masking, Otsu lesion segmentation, and quantitative severity scoring.
Pure NumPy / OpenCV implementation without external skimage dependency.
"""

from typing import Dict, Any, Tuple, Optional
import numpy as np
import cv2


def threshold_otsu_np(image_1d_or_2d: np.ndarray) -> float:
    """Compute Otsu threshold on 1D or 2D array using pure NumPy."""
    flat = image_1d_or_2d.ravel()
    if len(flat) == 0:
        return 30.0
    hist, _ = np.histogram(flat, bins=256, range=(0, 256))
    hist = hist.astype(np.float32)
    total = hist.sum()
    if total == 0:
        return 30.0

    prob = hist / total
    cum_prob = np.cumsum(prob)
    cum_mean = np.cumsum(prob * np.arange(256))
    global_mean = cum_mean[-1]

    denom = cum_prob * (1.0 - cum_prob)
    denom[denom == 0] = 1.0
    between_var = (global_mean * cum_prob - cum_mean) ** 2 / denom
    return float(np.argmax(between_var))


class LesionSegmentationBranchV12:
    """STRICT: Adaptive reference, preserves tiny lesions, fixes Otsu 1D bug."""

    def __init__(self, min_leaf_pixels: int = 200, crop_id: str = "general"):
        self.min_leaf_pixels = min_leaf_pixels
        self.crop_id = crop_id
        # Crop-specific healthy green reference in Lab - adaptive, not hardcoded
        self.crop_lab_ref = {
            "Cotton": {"L": 125, "a": 85, "b": 145},
            "Tomato": {"L": 118, "a": 90, "b": 155},
            "Soybean": {"L": 122, "a": 88, "b": 148},
            "general": {"L": 120, "a": 90, "b": 150},
        }

    def _get_healthy_reference(self, lab_img: np.ndarray, leaf_mask: np.ndarray) -> Dict[str, float]:
        """Adaptive healthy reference from greenest pixels (lowest deviation)."""
        l_chan = lab_img[:, :, 0].astype(np.float32)
        b_chan = lab_img[:, :, 2].astype(np.float32)

        leaf_bool = leaf_mask > 0
        if not np.any(leaf_bool):
            return self.crop_lab_ref.get(self.crop_id, self.crop_lab_ref["general"])

        ref_guess = self.crop_lab_ref.get(self.crop_id, self.crop_lab_ref["general"])
        dist = np.abs(b_chan - ref_guess["b"]) + np.abs(l_chan - ref_guess["L"])
        leaf_dist = dist[leaf_bool]
        healthy_thresh = np.percentile(leaf_dist, 20)
        healthy_pixels = leaf_bool & (dist <= healthy_thresh)

        if np.count_nonzero(healthy_pixels) < 50:
            return ref_guess

        return {
            "L": float(np.mean(l_chan[healthy_pixels])),
            "a": float(np.mean(lab_img[:, :, 1][healthy_pixels])),
            "b": float(np.mean(b_chan[healthy_pixels])),
        }

    def segment_leaf(self, rgb_img: np.ndarray) -> Tuple[np.ndarray, np.ndarray, Dict]:
        """Leaf segmentation using ExGR vegetation index and HSV range."""
        if len(rgb_img.shape) == 2:
            rgb_img = cv2.cvtColor(rgb_img, cv2.COLOR_GRAY2RGB)

        r = rgb_img[:, :, 0].astype(np.float32)
        g = rgb_img[:, :, 1].astype(np.float32)
        b = rgb_img[:, :, 2].astype(np.float32)

        # ExGR index
        ExG = 2.0 * g - r - b
        ExR = 1.4 * r - g
        ExGR = ExG - ExR

        ExGR_norm = (ExGR - ExGR.min()) / (ExGR.max() - ExGR.min() + 1e-6)
        ExGR_uint8 = (ExGR_norm * 255).astype(np.uint8)

        _, exg_mask = cv2.threshold(ExGR_uint8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        hsv = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2HSV)
        lower_leaf = np.array([15, 20, 20], dtype=np.uint8)
        upper_leaf = np.array([95, 255, 255], dtype=np.uint8)
        hsv_mask = cv2.inRange(hsv, lower_leaf, upper_leaf)

        combined = cv2.bitwise_or(exg_mask, hsv_mask)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        leaf_mask = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel, iterations=2)
        leaf_mask = cv2.morphologyEx(leaf_mask, cv2.MORPH_OPEN, kernel, iterations=1)

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(leaf_mask)
        cleaned = np.zeros_like(leaf_mask)
        for i in range(1, num_labels):
            if stats[i, cv2.CC_STAT_AREA] >= self.min_leaf_pixels:
                cleaned[labels == i] = 255
        leaf_mask = cleaned

        plant_ratio = np.count_nonzero(leaf_mask) / (leaf_mask.shape[0] * leaf_mask.shape[1])
        quality = "good" if plant_ratio > 0.05 else "low_plant_area"

        if np.count_nonzero(leaf_mask) < self.min_leaf_pixels:
            quality = "no_plant_detected_fallback_failed"
            # Fallback center crop if leaf detected is low
            h, w = leaf_mask.shape
            leaf_mask[int(h * 0.1) : int(h * 0.9), int(w * 0.1) : int(w * 0.9)] = 255

        return leaf_mask, ExGR_norm, {"plant_ratio": float(plant_ratio), "quality": quality}

    def segment_lesions(self, rgb_img: np.ndarray, leaf_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray, Dict]:
        """Isolate chlorotic, necrotic, and diseased spot regions on leaf tissue."""
        lab = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2Lab)
        hsv = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2HSV)

        leaf_bool = leaf_mask > 0
        if not np.any(leaf_bool):
            return np.zeros_like(leaf_mask), rgb_img, {"lesion_count": 0, "threshold": 0, "method": "no_leaf"}

        healthy_ref = self._get_healthy_reference(lab, leaf_mask)

        l_chan = lab[:, :, 0].astype(np.float32)
        b_chan = lab[:, :, 2].astype(np.float32)
        s_chan = hsv[:, :, 1].astype(np.float32)

        dist = np.abs(b_chan - healthy_ref["b"]) + np.abs(l_chan - healthy_ref["L"]) * 0.5 + s_chan * 0.2

        dist_2d = np.zeros_like(dist, dtype=np.float32)
        dist_2d[leaf_bool] = dist[leaf_bool]
        dist_uint8 = np.clip((dist_2d / (dist_2d.max() + 1e-6) * 255), 0, 255).astype(np.uint8)

        leaf_dist_vals = dist[leaf_bool]
        if len(leaf_dist_vals) > 0 and np.percentile(leaf_dist_vals, 95) < 15:
            threshold_val = float(np.percentile(dist_uint8[leaf_bool], 85))
            method = "percentile_85_early_sensitive"
        else:
            threshold_val = float(threshold_otsu_np(dist_uint8[leaf_bool]))
            method = "otsu_leaf_pixels"

        # Apply threshold on dist_uint8
        lesion_mask = np.zeros_like(leaf_mask)
        lesion_mask[leaf_bool] = (dist_uint8[leaf_bool] > threshold_val).astype(np.uint8) * 255

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(lesion_mask)
        filtered = np.zeros_like(lesion_mask)
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if area >= 5:
                filtered[labels == i] = 255
        lesion_mask = cv2.bitwise_and(filtered, leaf_mask)

        severity_map = rgb_img.copy().astype(np.float32)
        healthy_mask = leaf_bool & (lesion_mask == 0)
        severity_map[healthy_mask] = severity_map[healthy_mask] * 0.85 + np.array([20, 180, 50]) * 0.15
        severity_map[lesion_mask > 0] = severity_map[lesion_mask > 0] * 0.6 + np.array([240, 50, 30]) * 0.4
        severity_map = severity_map.astype(np.uint8)

        return lesion_mask, severity_map, {
            "threshold": float(threshold_val),
            "method": method,
            "healthy_ref": healthy_ref,
            "lesion_count": max(0, num_labels - 1),
        }

    def analyze(self, rgb_img: np.ndarray) -> Dict[str, Any]:
        """Full pipeline with quality metrics and early-stage aware staging."""
        if len(rgb_img.shape) == 2:
            rgb_img = cv2.cvtColor(rgb_img, cv2.COLOR_GRAY2RGB)
        elif rgb_img.shape[2] == 4:
            rgb_img = cv2.cvtColor(rgb_img, cv2.COLOR_RGBA2RGB)

        leaf_mask, exg_norm, leaf_info = self.segment_leaf(rgb_img)
        lesion_mask, severity_map, lesion_info = self.segment_lesions(rgb_img, leaf_mask)

        leaf_pixels = int(np.count_nonzero(leaf_mask))
        lesion_pixels = int(np.count_nonzero(lesion_mask))
        severity_pct = (lesion_pixels / max(leaf_pixels, 1)) * 100.0
        severity_pct = float(np.clip(severity_pct, 0.0, 100.0))

        num_labels, _, _, _ = cv2.connectedComponentsWithStats(lesion_mask)
        lesion_spot_count = max(0, num_labels - 1)

        if leaf_pixels < self.min_leaf_pixels:
            stage_label = "No plant detected - needs photo"
            risk_category = "needs_photo"
        elif severity_pct < 1.0:
            stage_label = "Very Early / Pre-symptomatic (<1%)"
            risk_category = "very_early"
        elif severity_pct < 5.0:
            stage_label = "Early / Initial Infection (1-5%)"
            risk_category = "low_early"
        elif severity_pct < 20.0:
            stage_label = "Moderate Stage (5-20%)"
            risk_category = "moderate_actionable"
        else:
            stage_label = "Severe Necrosis (>20%)"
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
            "leaf_info": leaf_info,
            "lesion_info": lesion_info,
            "quality": leaf_info.get("quality", "good"),
            "early_warning": severity_pct < 1.0,
        }


# Alias for backward compatibility
LesionSegmentationBranch = LesionSegmentationBranchV12
