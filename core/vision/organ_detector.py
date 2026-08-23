"""
Plant Organ and Region-of-Interest (ROI) Localizer.
Identifies plant parts (Leaf, Boll, Fruit, Stem) and bounds target organs for fine-grained disease detection.
Pure NumPy / OpenCV implementation with lightweight feature scoring and bounding box extraction.
"""

from typing import Dict, Any, Tuple, Optional, List
import numpy as np
import cv2


class PlantOrganDetector:
    """Detects and segments plant organs: Leaf, Boll, Fruit, Stem, or Non-Plant."""

    ORGAN_CLASSES = ["leaf", "boll", "fruit", "stem", "non_plant"]

    def __init__(self, min_area_threshold: int = 150):
        self.min_area_threshold = min_area_threshold

    def detect_organ(self, rgb_img: np.ndarray) -> Dict[str, Any]:
        """Classify the primary plant organ and compute its bounding box ROI.

        Returns:
            organ_type: 'leaf', 'boll', 'fruit', 'stem', or 'non_plant'
            confidence: float (0.0 to 1.0)
            bbox: (ymin, xmin, ymax, xmax) normalized [0, 1]
            organ_mask: uint8 2D mask of the detected organ
            crop_roi: cropped RGB array of the primary organ
        """
        h, w = rgb_img.shape[:2]
        if len(rgb_img.shape) == 2:
            rgb_img = cv2.cvtColor(rgb_img, cv2.COLOR_GRAY2RGB)

        # 1. Color space representations
        hsv = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2HSV)
        lab = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2Lab)

        # Channels
        h_chan, s_chan, v_chan = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        l_chan, a_chan, b_chan = lab[:, :, 0], lab[:, :, 1], lab[:, :, 2]

        r = rgb_img[:, :, 0].astype(np.float32)
        g = rgb_img[:, :, 1].astype(np.float32)
        b = rgb_img[:, :, 2].astype(np.float32)

        # 2. Plant presence detection (Green vegetation OR woody/fruit tones)
        green_mask = ((h_chan >= 20) & (h_chan <= 95) & (s_chan >= 25)).astype(np.uint8) * 255
        tan_brown_mask = ((h_chan >= 8) & (h_chan <= 28) & (s_chan >= 30) & (v_chan >= 40)).astype(np.uint8) * 255
        fruit_red_mask = (((h_chan <= 12) | (h_chan >= 165)) & (s_chan >= 60) & (v_chan >= 50)).astype(np.uint8) * 255

        combined_plant = cv2.bitwise_or(green_mask, tan_brown_mask)
        combined_plant = cv2.bitwise_or(combined_plant, fruit_red_mask)

        # Morphological clean
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        plant_clean = cv2.morphologyEx(combined_plant, cv2.MORPH_CLOSE, kernel, iterations=2)
        plant_clean = cv2.morphologyEx(plant_clean, cv2.MORPH_OPEN, kernel, iterations=1)

        total_pixels = h * w
        plant_pixels = int(np.count_nonzero(plant_clean))
        plant_coverage = plant_pixels / max(total_pixels, 1)

        if plant_coverage < 0.04:
            return {
                "organ_type": "non_plant",
                "confidence": 0.35,
                "bbox": (0.0, 0.0, 1.0, 1.0),
                "organ_mask": np.zeros((h, w), dtype=np.uint8),
                "crop_roi": rgb_img,
                "plant_coverage": float(plant_coverage),
                "is_leaf": False,
                "is_boll": False,
            }

        # 3. Contour analysis for organ shape geometry (circularity, aspect ratio, compactness)
        contours, _ = cv2.findContours(plant_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return {
                "organ_type": "leaf",
                "confidence": 0.70,
                "bbox": (0.0, 0.0, 1.0, 1.0),
                "organ_mask": plant_clean,
                "crop_roi": rgb_img,
                "plant_coverage": float(plant_coverage),
                "is_leaf": True,
                "is_boll": False,
            }

        # Find largest salient organ contour
        largest_cnt = max(contours, key=cv2.contourArea)
        c_area = cv2.contourArea(largest_cnt)
        c_perimeter = cv2.arcLength(largest_cnt, True)
        circularity = (4 * np.pi * c_area / (c_perimeter**2)) if c_perimeter > 0 else 0.0

        bx, by, bw, bh = cv2.boundingRect(largest_cnt)
        aspect_ratio = float(bw) / max(bh, 1)

        # Ratio of brown/bracts inside largest contour
        cnt_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(cnt_mask, [largest_cnt], -1, 255, -1)

        tan_in_cnt = np.count_nonzero((tan_brown_mask > 0) & (cnt_mask > 0))
        green_in_cnt = np.count_nonzero((green_mask > 0) & (cnt_mask > 0))
        red_in_cnt = np.count_nonzero((fruit_red_mask > 0) & (cnt_mask > 0))
        cnt_valid_pixels = max(np.count_nonzero(cnt_mask > 0), 1)

        tan_ratio = tan_in_cnt / cnt_valid_pixels
        green_ratio = green_in_cnt / cnt_valid_pixels
        red_ratio = red_in_cnt / cnt_valid_pixels

        # 4. Decision Heuristics for Plant Organ
        # Leaf: Highly dominant green surface with minimal or localized spot tan/brown
        if green_ratio > 0.82 or (tan_ratio < 0.06 and red_ratio < 0.10):
            organ_type = "leaf"
            organ_conf = float(np.clip(0.75 + green_ratio * 0.2, 0.65, 0.95))
        # Cotton boll: Spherical/circular green capsule with surrounding tan/brown bracts (8% to 60% tan)
        elif (0.30 <= circularity <= 0.98) and (0.65 <= aspect_ratio <= 1.50) and (tan_ratio >= 0.07 and green_ratio >= 0.15):
            organ_type = "boll"
            organ_conf = float(np.clip(0.78 + tan_ratio * 0.25 + (1.0 - abs(aspect_ratio - 1.0)) * 0.15, 0.70, 0.98))
        elif red_ratio > 0.25 or (circularity > 0.55 and green_ratio < 0.20 and tan_ratio < 0.15):
            organ_type = "fruit"
            organ_conf = float(np.clip(0.70 + red_ratio * 0.3, 0.65, 0.96))
        elif aspect_ratio > 2.5 or aspect_ratio < 0.35:
            organ_type = "stem"
            organ_conf = 0.80
        else:
            organ_type = "leaf"
            organ_conf = float(np.clip(0.70 + green_ratio * 0.2, 0.60, 0.90))

        # 5. Extract normalized Bounding Box with padding
        pad_x = int(bw * 0.08)
        pad_y = int(bh * 0.08)
        x1 = max(0, bx - pad_x)
        y1 = max(0, by - pad_y)
        x2 = min(w, bx + bw + pad_x)
        y2 = min(h, by + bh + pad_y)

        crop_roi = rgb_img[y1:y2, x1:x2]
        if crop_roi.size == 0:
            crop_roi = rgb_img

        bbox = (round(y1 / h, 4), round(x1 / w, 4), round(y2 / h, 4), round(x2 / w, 4))

        return {
            "organ_type": organ_type,
            "confidence": round(organ_conf, 3),
            "bbox": bbox,
            "organ_mask": cnt_mask,
            "crop_roi": crop_roi,
            "plant_coverage": round(float(plant_coverage), 3),
            "is_leaf": organ_type == "leaf",
            "is_boll": organ_type == "boll",
            "is_fruit": organ_type == "fruit",
            "is_stem": organ_type == "stem",
            "circularity": round(float(circularity), 3),
        }
