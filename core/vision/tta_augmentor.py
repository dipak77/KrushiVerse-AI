"""
Test-Time Augmentation (TTA) Module for Robust Multi-View Inference.
Performs geometric and scale transformations at test time and computes probability ensembles.
"""

from typing import List, Tuple, Optional, Dict, Any
import numpy as np
import cv2
import torch
import torch.nn.functional as F


class TestTimeAugmentorV12:
    """STRICT: Realistic field augmentations, multi-branch aware, early-preserving."""
    __test__ = False

    def __init__(self, num_augmentations: int = 5, use_color_jitter: bool = True):
        self.num_augmentations = num_augmentations
        self.use_color_jitter = use_color_jitter

    def generate_augmented_images(self, rgb_img: np.ndarray) -> List[np.ndarray]:
        """Generate a suite of augmented variations of the input RGB image."""
        h, w = rgb_img.shape[:2]
        augmented = [rgb_img]  # 1. Original

        # 2. Horizontal Flip
        augmented.append(cv2.flip(rgb_img, 1))

        # 3. Slight Rotation (-8 deg)
        M_rot = cv2.getRotationMatrix2D((w / 2, h / 2), -8.0, 1.0)
        rotated = cv2.warpAffine(rgb_img, M_rot, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        augmented.append(rotated)

        # 4. Scale Zoom (0.95x scale with reflection padding)
        scale = 0.95
        new_h, new_w = int(h * scale), int(w * scale)
        small = cv2.resize(rgb_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        pad_h, pad_w = (h - new_h) // 2, (w - new_w) // 2
        padded = cv2.copyMakeBorder(
            small, pad_h, h - new_h - pad_h, pad_w, w - new_w - pad_w, cv2.BORDER_REFLECT
        )
        augmented.append(padded)

        # 5. Brightness / Contrast jitter (simulates field sunlight / shadow)
        if self.use_color_jitter:
            bright = cv2.convertScaleAbs(rgb_img, alpha=1.1, beta=10)
            augmented.append(bright)

        return augmented[: self.num_augmentations]

    def predict_with_tta(
        self,
        rgb_img: np.ndarray,
        cnn_branch,
        handcrafted_extractor,
        fusion_head,
        device: torch.device,
        lesion_branch=None,
        env_tensor: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, int, float]:
        """Run multi-view TTA inference.

        Returns:
            avg_probabilities: (1, num_classes) averaged probability tensor
            top_class_idx: predicted class index with highest ensemble consensus
            confidence_score: top-1 probability score
        """
        cnn_branch.eval()
        fusion_head.eval()

        aug_images = self.generate_augmented_images(rgb_img)
        prob_list = []

        with torch.no_grad():
            for aug_img in aug_images:
                tensor = cnn_branch.prepare_input(aug_img, device, preserve_aspect=True)
                pooled_feat, _ = cnn_branch(tensor)

                if lesion_branch is not None:
                    leaf_mask, _, leaf_info = lesion_branch.segment_leaf(aug_img)
                    lesion_mask, _, lesion_info = lesion_branch.segment_lesions(aug_img, leaf_mask)
                    hand_feat, _ = handcrafted_extractor.extract_feature_vector(
                        aug_img, leaf_mask=leaf_mask, lesion_mask=lesion_mask
                    )
                    leaf_pixels = int(np.count_nonzero(leaf_mask))
                    lesion_pixels = int(np.count_nonzero(lesion_mask))
                    severity_pct = float(np.clip((lesion_pixels / max(leaf_pixels, 1)) * 100.0, 0.0, 100.0))
                    num_labels, _, _, _ = cv2.connectedComponentsWithStats(lesion_mask)
                    lesion_spot_count = max(0, num_labels - 1)
                    plant_ratio = float(leaf_info.get("plant_ratio", leaf_pixels / max(aug_img.shape[0] * aug_img.shape[1], 1)))
                    is_early = 1.0 if severity_pct < 1.0 else 0.0

                    sev_vec = [
                        severity_pct / 100.0,
                        min(float(lesion_spot_count) / 50.0, 1.0),
                        plant_ratio,
                        min(float(leaf_pixels) / max(aug_img.shape[0] * aug_img.shape[1], 1), 1.0),
                        is_early,
                    ]
                    sev_tensor = torch.tensor(sev_vec, dtype=torch.float32).unsqueeze(0).to(device)
                    sev_pct_tensor = torch.tensor([[severity_pct]], dtype=torch.float32).to(device)
                else:
                    hand_feat, _ = handcrafted_extractor.extract_feature_vector(aug_img)
                    sev_tensor = None
                    sev_pct_tensor = None

                hand_tensor = torch.tensor(hand_feat, dtype=torch.float32).unsqueeze(0).to(device)

                if sev_tensor is not None:
                    try:
                        logits, _, _ = fusion_head(pooled_feat, hand_tensor, sev_tensor, sev_pct_tensor, env_tensor)
                    except Exception:
                        logits, _, _ = fusion_head(pooled_feat, hand_tensor)
                else:
                    try:
                        logits, _, _ = fusion_head(pooled_feat, hand_tensor, env_feat=env_tensor)
                    except Exception:
                        logits, _, _ = fusion_head(pooled_feat, hand_tensor)

                probs = F.softmax(logits, dim=-1)
                prob_list.append(probs)

        stacked_probs = torch.stack(prob_list, dim=0)
        avg_probabilities = torch.mean(stacked_probs, dim=0)

        confidence_score, top_class_idx = torch.max(avg_probabilities, dim=-1)
        return avg_probabilities, int(top_class_idx.item()), float(confidence_score.item())


# Alias for backward compatibility
TestTimeAugmentor = TestTimeAugmentorV12
