"""
Cross-Modal Attention Fusion Head (Branch Fusion).
Implements cross-modal attention between Deep CNN features, Handcrafted Texture/Color features,
and Lesion Severity statistics with early-stage dynamic gating.
"""

from typing import Tuple, Dict, Optional, Any
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class CrossModalAttentionFusionV12(nn.Module):
    """3-branch fusion: Deep CNN + Handcrafted + Severity with early-aware gating."""

    def __init__(
        self,
        cnn_dim: int = 576,
        handcrafted_dim: int = 40,
        severity_dim: int = 5,
        embed_dim: int = 256,
        num_heads: int = 4,
        num_classes: int = 16,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.cnn_dim = cnn_dim
        self.handcrafted_dim = handcrafted_dim
        self.severity_dim = severity_dim
        self.embed_dim = embed_dim
        self.num_classes = num_classes

        # Projections to common embedding space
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
        self.severity_proj = nn.Sequential(
            nn.Linear(severity_dim, embed_dim),
            nn.LayerNorm(embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # Cross-Modal Self-Attention over the 3 branch tokens
        self.self_attn = nn.MultiheadAttention(
            embed_dim=embed_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.attn_norm = nn.LayerNorm(embed_dim)
        self.attn_dropout = nn.Dropout(dropout)

        # Dynamic Gating Network (CNN, Handcrafted, Severity)
        self.gate_network = nn.Sequential(
            nn.Linear(embed_dim * 3 + 1, 128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, 3),
            nn.Softmax(dim=-1),
        )

        self.fusion_norm = nn.LayerNorm(embed_dim * 3)

        # Final Classification Head
        self.classifier = nn.Sequential(
            nn.Linear(embed_dim * 3, embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(embed_dim, num_classes),
        )

        # Severity regression head (multi-task)
        self.severity_head = nn.Sequential(
            nn.Linear(embed_dim * 3, 64),
            nn.GELU(),
            nn.Linear(64, 1),
        )

        # Confidence calibration head
        self.confidence_head = nn.Sequential(
            nn.Linear(embed_dim * 3, 64),
            nn.GELU(),
            nn.Linear(64, 1),
            nn.Sigmoid(),
        )

    def forward(
        self,
        cnn_feat: torch.Tensor,
        hand_feat: torch.Tensor,
        severity_feat: Optional[torch.Tensor] = None,
        severity_pct: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor, Dict[str, Any]]:
        """Forward fusion pass.

        Returns:
            logits: (B, num_classes) class prediction scores
            fused: (B, embed_dim * 3) latent fused vector
            info: dictionary containing branch weights, gating details, and attention weights
        """
        B = cnn_feat.shape[0]
        device = cnn_feat.device

        cnn_feat = torch.nan_to_num(cnn_feat, 0.0)
        hand_feat = torch.nan_to_num(hand_feat, 0.0)

        # Default severity features if not provided (2-branch fallback)
        if severity_feat is None:
            severity_feat = torch.zeros((B, self.severity_dim), device=device, dtype=torch.float32)
        else:
            severity_feat = torch.nan_to_num(severity_feat, 0.0)

        if severity_pct is None:
            severity_pct = severity_feat[:, 0:1]

        # Project to common embedding space
        h_cnn = self.cnn_proj(cnn_feat)
        h_hand = self.handcrafted_proj(hand_feat)
        h_sev = self.severity_proj(severity_feat)

        # Stack into sequence of 3 tokens: (B, 3, embed_dim)
        seq = torch.stack([h_cnn, h_hand, h_sev], dim=1)

        # Multi-head cross-attention across branches
        attn_out, attn_weights = self.self_attn(seq, seq, seq)
        seq_enriched = self.attn_norm(seq + self.attn_dropout(attn_out))

        h_cnn_en = seq_enriched[:, 0]
        h_hand_en = seq_enriched[:, 1]
        h_sev_en = seq_enriched[:, 2]

        # Dynamic early-stage gating
        gate_input = torch.cat([h_cnn_en, h_hand_en, h_sev_en, severity_pct], dim=-1)
        gate_weights = self.gate_network(gate_input)

        is_very_early = (severity_pct < 1.0).float()
        boost = is_very_early * 0.15
        w_cnn = gate_weights[:, 0:1] - boost * 0.3
        w_hand = gate_weights[:, 1:2] + boost * 0.15
        w_sev = gate_weights[:, 2:3] + boost * 0.15
        gate_weights_boosted = torch.softmax(torch.cat([w_cnn, w_hand, w_sev], dim=1), dim=-1)

        w_cnn = gate_weights_boosted[:, 0:1]
        w_hand = gate_weights_boosted[:, 1:2]
        w_sev = gate_weights_boosted[:, 2:3]

        # Fused multi-branch representation
        fused = torch.cat([h_cnn_en * w_cnn, h_hand_en * w_hand, h_sev_en * w_sev], dim=-1)
        fused = self.fusion_norm(fused)

        logits = self.classifier(fused)
        sev_pred = self.severity_head(fused)
        conf_pred = self.confidence_head(fused)

        info = {
            "branch_weights": {
                "deep_cnn": float(w_cnn.mean().item()),
                "handcrafted_texture": float(w_hand.mean().item()),
                "severity_segmentation": float(w_sev.mean().item()),
            },
            "predicted_severity": float(sev_pred.mean().item()),
            "calibrated_confidence": float(conf_pred.mean().item()),
            "is_very_early": bool((is_very_early.mean().item()) > 0.5),
        }

        return logits, fused, info


# Alias for backward compatibility
CrossModalAttentionFusion = CrossModalAttentionFusionV12
