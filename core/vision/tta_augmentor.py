"""
Test-Time Augmentation (TTA) Module for Robust Multi-View Inference.
Performs geometric and scale transformations at test time and averages predictions to eliminate single-view bias.
"""

from typing import List, Tuple
import torch
import torch.nn.functional as F
import numpy as np
import cv2
from PIL import Image


class TestTimeAugmentor:
    """Applies multi-augmentation transforms at inference time and computes probability ensembles."""

    def __init__(self, num_augmentations: int = 5):
        self.num_augmentations = num_augmentations

    def generate_augmented_images(self, rgb_img: np.ndarray) -> List[np.ndarray]:
        """Generate a suite of augmented variations of the input RGB image."""
        h, w = rgb_img.shape[:2]
        augmented = [rgb_img]  # 1. Original

        # 2. Horizontal Flip
        augmented.append(cv2.flip(rgb_img, 1))

        # 3. Vertical Flip
        augmented.append(cv2.flip(rgb_img, 0))

        # 4. Rotation 90 degrees
        augmented.append(cv2.rotate(rgb_img, cv2.ROTATE_90_CLOCKWISE))

        # 5. Center Crop & Scale Zoom (1.1x zoom)
        crop_h, crop_w = int(h * 0.9), int(w * 0.9)
        start_y, start_x = (h - crop_h) // 2, (w - crop_w) // 2
        cropped = rgb_img[start_y : start_y + crop_h, start_x : start_x + crop_w]
        zoomed = cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)
        augmented.append(zoomed)

        return augmented[: self.num_augmentations]

    def predict_with_tta(
        self,
        rgb_img: np.ndarray,
        cnn_branch,
        handcrafted_extractor,
        fusion_head,
        device: torch.device,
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
                # Preprocess deep CNN tensor
                tensor = cnn_branch.prepare_input(aug_img, device)
                pooled_feat, _ = cnn_branch(tensor)

                # Extract handcrafted features for the augmented view
                hand_feat, _ = handcrafted_extractor.extract_feature_vector(aug_img)
                hand_tensor = torch.tensor(hand_feat, dtype=torch.float32).unsqueeze(0).to(device)

                # Forward pass
                logits, _, _ = fusion_head(pooled_feat, hand_tensor)
                probs = F.softmax(logits, dim=-1)
                prob_list.append(probs)

        # Average across all test-time augmented views
        stacked_probs = torch.stack(prob_list, dim=0)  # (N_aug, 1, num_classes)
        avg_probabilities = torch.mean(stacked_probs, dim=0)

        confidence_score, top_class_idx = torch.max(avg_probabilities, dim=-1)

        return avg_probabilities, int(top_class_idx.item()), float(confidence_score.item())
