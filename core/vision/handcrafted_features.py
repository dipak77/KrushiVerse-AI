"""
Handcrafted Feature Extraction Branch for Crop Disease Detection (Branch 2).
Extracts GLCM texture statistics, Local Binary Patterns (LBP), and HSV/Lab Color Moments.
Pure NumPy / OpenCV implementation — zero external C/skimage dependency.
"""

from typing import Dict, Any, Tuple, Optional
import numpy as np
import cv2


class HandcraftedFeatureExtractor:
    """Extracts statistical, textural, and color moment features from leaf RGB images."""

    def __init__(self, num_gray_levels: int = 32, lbp_bins: int = 16):
        self.num_gray_levels = num_gray_levels
        self.lbp_bins = lbp_bins

    def _clahe_correct(self, rgb_img: np.ndarray) -> np.ndarray:
        """Illumination correction using CLAHE on L-channel to remove harsh field shadows."""
        lab = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        lab = cv2.merge((l, a, b))
        return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)

    def compute_glcm_features(
        self, gray_img: np.ndarray, leaf_mask: Optional[np.ndarray] = None
    ) -> Dict[str, float]:
        """Compute Gray-Level Co-occurrence Matrix (GLCM) statistical texture features.

        Mask-aware: computes pairs strictly inside the leaf region if leaf_mask is provided.
        Calculates: Contrast, Dissimilarity, Homogeneity, Energy, Correlation, and ASM.
        """
        h, w = gray_img.shape
        if leaf_mask is not None and np.count_nonzero(leaf_mask) < 20:
            return {k: 0.0 for k in ["contrast", "dissimilarity", "homogeneity", "energy", "correlation", "asm"]}

        # Quantize grayscale image to num_gray_levels
        quantized = np.clip(
            (gray_img.astype(np.float32) / 256.0 * self.num_gray_levels).astype(np.int32),
            0,
            self.num_gray_levels - 1,
        )

        leaf_bool = (leaf_mask > 0) if leaf_mask is not None else np.ones((h, w), dtype=bool)

        # Offsets for 4 directions: 0 deg (0, 1), 45 deg (-1, 1), 90 deg (-1, 0), 135 deg (-1, -1)
        offsets = [(0, 1), (-1, 1), (-1, 0), (-1, -1)]
        glcm_matrices = []

        for dy, dx in offsets:
            y1_start, y1_end = max(0, -dy), min(h, h - dy)
            x1_start, x1_end = max(0, -dx), min(w, w - dx)
            y2_start, y2_end = max(0, dy), min(h, h + dy)
            x2_start, x2_end = max(0, dx), min(w, w + dx)

            src = quantized[y1_start:y1_end, x1_start:x1_end]
            dst = quantized[y2_start:y2_end, x2_start:x2_end]
            mask_src = leaf_bool[y1_start:y1_end, x1_start:x1_end]
            mask_dst = leaf_bool[y2_start:y2_end, x2_start:x2_end]
            valid = mask_src & mask_dst

            if not np.any(valid):
                continue

            flat_src = src[valid].ravel()
            flat_dst = dst[valid].ravel()

            glcm = np.bincount(
                flat_src * self.num_gray_levels + flat_dst,
                minlength=self.num_gray_levels * self.num_gray_levels,
            ).reshape((self.num_gray_levels, self.num_gray_levels)).astype(np.float32)

            # Symmetrize and normalize
            glcm = glcm + glcm.T
            glcm_sum = glcm.sum()
            if glcm_sum > 0:
                glcm /= glcm_sum
            glcm_matrices.append(glcm)

        if not glcm_matrices:
            return {k: 0.0 for k in ["contrast", "dissimilarity", "homogeneity", "energy", "correlation", "asm"]}

        avg_glcm = np.mean(glcm_matrices, axis=0)

        # Compute statistics from GLCM
        i_indices, j_indices = np.indices((self.num_gray_levels, self.num_gray_levels))
        diff = np.abs(i_indices - j_indices)

        contrast = float(np.sum(diff**2 * avg_glcm))
        dissimilarity = float(np.sum(diff * avg_glcm))
        homogeneity = float(np.sum(avg_glcm / (1.0 + diff**2)))
        asm = float(np.sum(avg_glcm**2))
        energy = float(np.sqrt(max(asm, 1e-12)))

        # Correlation calculation
        mean_i = np.sum(i_indices * avg_glcm)
        mean_j = np.sum(j_indices * avg_glcm)
        var_i = np.sum((i_indices - mean_i) ** 2 * avg_glcm)
        var_j = np.sum((j_indices - mean_j) ** 2 * avg_glcm)
        std_ij = np.sqrt(max(var_i * var_j, 1e-12))
        cov_ij = np.sum((i_indices - mean_i) * (j_indices - mean_j) * avg_glcm)
        correlation = float(cov_ij / std_ij) if std_ij > 1e-6 else 0.0

        return {
            "contrast": contrast,
            "dissimilarity": dissimilarity,
            "homogeneity": homogeneity,
            "energy": energy,
            "correlation": correlation,
            "asm": asm,
        }

    def compute_lbp_histogram(
        self, gray_img: np.ndarray, leaf_mask: Optional[np.ndarray] = None
    ) -> np.ndarray:
        """Compute Local Binary Pattern (LBP) 8-neighbor histogram."""
        h, w = gray_img.shape
        if h < 3 or w < 3:
            return np.zeros(self.lbp_bins, dtype=np.float32)

        center = gray_img[1 : h - 1, 1 : w - 1]
        lbp_code = np.zeros_like(center, dtype=np.uint8)

        # 8 neighbors
        neighbors = [
            gray_img[0 : h - 2, 0 : w - 2],  # top-left (0)
            gray_img[0 : h - 2, 1 : w - 1],  # top (1)
            gray_img[0 : h - 2, 2 : w],      # top-right (2)
            gray_img[1 : h - 1, 2 : w],      # right (3)
            gray_img[2 : h, 2 : w],          # bottom-right (4)
            gray_img[2 : h, 1 : w - 1],      # bottom (5)
            gray_img[2 : h, 0 : w - 2],      # bottom-left (6)
            gray_img[1 : h - 1, 0 : w - 2],  # left (7)
        ]

        for bit, n in enumerate(neighbors):
            lbp_code |= ((n >= center).astype(np.uint8) << bit)

        if leaf_mask is not None:
            mask_inner = leaf_mask[1 : h - 1, 1 : w - 1] > 0
            codes = lbp_code[mask_inner].ravel() if np.any(mask_inner) else lbp_code.ravel()
        else:
            codes = lbp_code.ravel()

        if len(codes) == 0:
            return np.zeros(self.lbp_bins, dtype=np.float32)

        # Compute normalized histogram
        hist, _ = np.histogram(codes, bins=self.lbp_bins, range=(0, 256), density=True)
        return hist.astype(np.float32)

    def compute_color_moments(
        self,
        rgb_img: np.ndarray,
        leaf_mask: Optional[np.ndarray] = None,
        lesion_mask: Optional[np.ndarray] = None,
    ) -> Dict[str, float]:
        """Compute 1st (mean), 2nd (std), and 3rd (skewness) color moments for HSV and Lab spaces."""
        hsv_img = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2HSV)
        lab_img = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2Lab)

        leaf_bool = (leaf_mask > 0) if leaf_mask is not None else np.ones(rgb_img.shape[:2], dtype=bool)

        moments = {}

        for prefix, img, channels in [("hsv", hsv_img, ["h", "s", "v"]), ("lab", lab_img, ["l", "a", "b"])]:
            for idx, ch_name in enumerate(channels):
                ch_data = img[:, :, idx].astype(np.float32) / 255.0
                leaf_vals = ch_data[leaf_bool] if np.any(leaf_bool) else ch_data.ravel()

                mean_val = float(np.mean(leaf_vals)) if len(leaf_vals) > 0 else 0.0
                std_val = float(np.std(leaf_vals)) if len(leaf_vals) > 0 else 0.0

                # Skewness: E[(X - mu)^3] / (std^3 + eps)
                diff = leaf_vals - mean_val
                skew_val = float(np.mean(diff**3) / (std_val**3 + 1e-7)) if std_val > 1e-6 else 0.0
                skew_val = float(np.clip(skew_val, -10.0, 10.0))

                moments[f"{prefix}_{ch_name}_mean"] = mean_val
                moments[f"{prefix}_{ch_name}_std"] = std_val
                moments[f"{prefix}_{ch_name}_skew"] = skew_val

        return moments

    def extract_feature_vector(
        self,
        rgb_img: np.ndarray,
        leaf_mask: Optional[np.ndarray] = None,
        lesion_mask: Optional[np.ndarray] = None,
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Extract combined handcrafted feature vector and breakdown dictionary.

        Returns:
            feature_vector: 1D numpy array of concatenated features.
            breakdown: Detailed dictionary of GLCM, LBP, and Color moments.
        """
        # Resize to standard canonical resolution for stable handcrafted metrics
        h, w = rgb_img.shape[:2]
        if (h, w) != (224, 224):
            img_resized = cv2.resize(rgb_img, (224, 224), interpolation=cv2.INTER_AREA)
            leaf_resized = (
                cv2.resize(leaf_mask, (224, 224), interpolation=cv2.INTER_NEAREST)
                if leaf_mask is not None
                else None
            )
            lesion_resized = (
                cv2.resize(lesion_mask, (224, 224), interpolation=cv2.INTER_NEAREST)
                if lesion_mask is not None
                else None
            )
        else:
            img_resized = rgb_img
            leaf_resized = leaf_mask
            lesion_resized = lesion_mask

        # Apply CLAHE illumination correction
        img_corrected = self._clahe_correct(img_resized)
        gray_img = cv2.cvtColor(img_corrected, cv2.COLOR_RGB2GRAY)

        glcm = self.compute_glcm_features(gray_img, leaf_mask=leaf_resized)
        lbp_hist = self.compute_lbp_histogram(gray_img, leaf_mask=leaf_resized)
        color_moments = self.compute_color_moments(
            img_corrected, leaf_mask=leaf_resized, lesion_mask=lesion_resized
        )

        glcm_vector = np.array(list(glcm.values()), dtype=np.float32)
        color_vector = np.array(list(color_moments.values()), dtype=np.float32)

        # Concatenate: GLCM (6) + LBP (16) + Color Moments (18) = 40 dimensions
        feature_vector = np.concatenate([glcm_vector, lbp_hist, color_vector], axis=0)

        breakdown = {
            "glcm": glcm,
            "lbp_histogram": lbp_hist.tolist(),
            "color_moments": color_moments,
            "feature_dim": int(feature_vector.shape[0]),
            "leaf_pixels": int(np.count_nonzero(leaf_resized)) if leaf_resized is not None else h * w,
        }

        return feature_vector, breakdown


# Alias for backward and forward compatibility
HandcraftedFeatureExtractorV12 = HandcraftedFeatureExtractor
