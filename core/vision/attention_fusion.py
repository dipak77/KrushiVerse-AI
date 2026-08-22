"""
Attention-based Cross-Modal Fusion Head.
Implements cross-modal attention between Deep CNN features and Handcrafted Texture/Color features.
"""

from typing import Tuple, Dict
import torch
import torch.nn as nn
import torch.nn.functional as F


class CrossModalAttentionFusion(nn.Module):
    """Fuses multi-modal visual representations using cross-attention and dynamic feature gating."""

    def __init__(
        self,
        cnn_dim: int = 576,
        handcrafted_dim: int = 40,
        embed_dim: int = 256,
        num_heads: int = 4,
        num_classes: int = 38,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.cnn_dim = cnn_dim
        self.handcrafted_dim = handcrafted_dim
        self.embed_dim = embed_dim
        self.num_classes = num_classes

        # Linear projections to common embedding dimension
        self.cnn_proj = nn.Sequential(
            nn.Linear(cnn_dim, embed_dim),
            nn.LayerNorm(embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        self.handcrafted_proj = nn.Sequential(
            nn.Linear(handcrafted_dim, embed_dim),
            nn.LayerNorm(embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # Multi-head Cross-Attention: Deep CNN attending to Handcrafted statistical features
        self.cross_attn_cnn_to_hand = nn.MultiheadAttention(
            embed_dim=embed_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )

        # Multi-head Cross-Attention: Handcrafted attending to Deep CNN features
        self.cross_attn_hand_to_cnn = nn.MultiheadAttention(
            embed_dim=embed_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )

        # Dynamic gating weights
        self.gate_network = nn.Sequential(
            nn.Linear(embed_dim * 2, 2),
            nn.Softmax(dim=-1),
        )

        self.fusion_norm = nn.LayerNorm(embed_dim * 2)

        # Final Classification Head
        self.classifier = nn.Sequential(
            nn.Linear(embed_dim * 2, embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(embed_dim, num_classes),
        )

    def forward(
        self, cnn_feat: torch.Tensor, hand_feat: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor, Dict[str, float]]:
        """Forward fusion pass.

        Args:
            cnn_feat: (B, cnn_dim) tensor from Deep CNN branch
            hand_feat: (B, handcrafted_dim) tensor from Handcrafted branch

        Returns:
            logits: (B, num_classes) class prediction scores
            fused_representation: (B, embed_dim * 2) latent fused vector
            branch_weights: dictionary of relative branch contributions
        """
        # Project to common embedding space: (B, 1, embed_dim)
        h_cnn = self.cnn_proj(cnn_feat).unsqueeze(1)
        h_hand = self.handcrafted_proj(hand_feat).unsqueeze(1)

        # Cross-Modal Attention
        # 1. Deep features enriched with handcrafted texture/color cues
        attn_cnn, _ = self.cross_attn_cnn_to_hand(query=h_cnn, key=h_hand, value=h_hand)
        h_cnn_enriched = (h_cnn + attn_cnn).squeeze(1)

        # 2. Handcrafted features enriched with deep semantic context
        attn_hand, _ = self.cross_attn_hand_to_cnn(query=h_hand, key=h_cnn, value=h_cnn)
        h_hand_enriched = (h_hand + attn_hand).squeeze(1)

        # Dynamic Gating Weights
        combined = torch.cat([h_cnn_enriched, h_hand_enriched], dim=-1)
        gate_weights = self.gate_network(combined)  # (B, 2)
        w_cnn = gate_weights[:, 0:1]
        w_hand = gate_weights[:, 1:2]

        # Weighted fused representation
        fused = torch.cat([h_cnn_enriched * w_cnn, h_hand_enriched * w_hand], dim=-1)
        fused = self.fusion_norm(fused)

        # Classification logits
        logits = self.classifier(fused)

        branch_weights = {
            "deep_cnn_weight": float(w_cnn.mean().item()),
            "handcrafted_texture_weight": float(w_hand.mean().item()),
        }

        return logits, fused, branch_weights
