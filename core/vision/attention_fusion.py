"""
Multimodal Evidential Cross-Attention Fusion Head (Branch Fusion).
Implements 4-branch cross-modal attention between:
  1. Deep CNN / Foundation Visual Features
  2. Handcrafted Texture & Color Moments
  3. Lesion Severity & Organ Localization
  4. Environmental Context (Temperature, Humidity, Phenology / Days After Sowing)
Includes Evidential Deep Learning (EDL) for Calibrated Out-of-Distribution (OOD) Uncertainty.
"""

from typing import Tuple, Dict, Optional, Any
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class CrossModalAttentionFusionV12(nn.Module):
    """4-Branch Multimodal Attention with Evidential Uncertainty (OOD) Head."""

    def __init__(
        self,
        cnn_dim: int = 576,
        handcrafted_dim: int = 40,
        severity_dim: int = 5,
        env_dim: int = 6,
        embed_dim: int = 256,
        num_heads: int = 4,
        num_classes: int = 16,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.cnn_dim = cnn_dim
        self.handcrafted_dim = handcrafted_dim
        self.severity_dim = severity_dim
        self.env_dim = env_dim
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
        self.env_proj = nn.Sequential(
            nn.Linear(env_dim, embed_dim),
            nn.LayerNorm(embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # Cross-Modal Self-Attention over the 4 branch tokens
        self.self_attn = nn.MultiheadAttention(
            embed_dim=embed_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True,
        )
        self.attn_norm = nn.LayerNorm(embed_dim)
        self.attn_dropout = nn.Dropout(dropout)

        # Dynamic Gating Network (CNN, Handcrafted, Severity, Environmental)
        self.gate_network = nn.Sequential(
            nn.Linear(embed_dim * 4 + 1, 128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, 4),
            nn.Softmax(dim=-1),
        )

        self.fusion_norm = nn.LayerNorm(embed_dim * 4)

        # Final Classification Head
        self.classifier = nn.Sequential(
            nn.Linear(embed_dim * 4, embed_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(embed_dim, num_classes),
        )

        # Evidential Deep Learning (EDL) Head — estimates Dirichlet concentration alpha
        self.evidence_head = nn.Sequential(
            nn.Linear(embed_dim * 4, 128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, num_classes),
            nn.Softplus(),  # Evidence e >= 0
        )

        # Severity regression head (multi-task)
        self.severity_head = nn.Sequential(
            nn.Linear(embed_dim * 4, 64),
            nn.GELU(),
            nn.Linear(64, 1),
        )

        # Confidence calibration head
        self.confidence_head = nn.Sequential(
            nn.Linear(embed_dim * 4, 64),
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
        env_feat: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor, Dict[str, Any]]:
        """Forward multimodal fusion pass.

        Args:
            cnn_feat: (B, cnn_dim) deep visual features
            hand_feat: (B, 40) handcrafted texture / color moments
            severity_feat: (B, 5) lesion statistics & organ properties
            severity_pct: (B, 1) severity percentage scalar
            env_feat: (B, 6) environmental context [temp, humidity, rain, days_after_sowing, ...]

        Returns:
            logits: (B, num_classes) class prediction scores
            fused: (B, embed_dim * 4) latent fused vector
            info: dictionary containing uncertainty, branch weights, and calibrated metrics
        """
        B = cnn_feat.shape[0]
        device = cnn_feat.device

        cnn_feat = torch.nan_to_num(cnn_feat, 0.0)
        hand_feat = torch.nan_to_num(hand_feat, 0.0)

        # Default severity features if not provided
        if severity_feat is None:
            severity_feat = torch.zeros((B, self.severity_dim), device=device, dtype=torch.float32)
        else:
            severity_feat = torch.nan_to_num(severity_feat, 0.0)

        if severity_pct is None:
            severity_pct = severity_feat[:, 0:1]

        # Default environmental priors if not provided (neutral priors)
        if env_feat is None:
            # [temp 28C norm 0.56, humidity 70% norm 0.70, rain 0, DAS 60d norm 0.5, is_monsoon 1, is_kharif 1]
            env_feat = torch.tensor([[0.56, 0.70, 0.0, 0.50, 1.0, 1.0]], device=device, dtype=torch.float32).repeat(B, 1)
        else:
            env_feat = torch.nan_to_num(env_feat, 0.0)

        # Project all 4 modalities to common embedding space
        h_cnn = self.cnn_proj(cnn_feat)
        h_hand = self.handcrafted_proj(hand_feat)
        h_sev = self.severity_proj(severity_feat)
        h_env = self.env_proj(env_feat)

        # Stack into sequence of 4 tokens: (B, 4, embed_dim)
        seq = torch.stack([h_cnn, h_hand, h_sev, h_env], dim=1)

        # Multi-head cross-attention across all modalities
        attn_out, attn_weights = self.self_attn(seq, seq, seq)
        seq_enriched = self.attn_norm(seq + self.attn_dropout(attn_out))

        h_cnn_en = seq_enriched[:, 0]
        h_hand_en = seq_enriched[:, 1]
        h_sev_en = seq_enriched[:, 2]
        h_env_en = seq_enriched[:, 3]

        # Dynamic multimodal gating
        gate_input = torch.cat([h_cnn_en, h_hand_en, h_sev_en, h_env_en, severity_pct], dim=-1)
        gate_weights = self.gate_network(gate_input)

        is_very_early = (severity_pct < 1.0).float()
        boost = is_very_early * 0.12
        w_cnn = gate_weights[:, 0:1] - boost * 0.25
        w_hand = gate_weights[:, 1:2] + boost * 0.12
        w_sev = gate_weights[:, 2:3] + boost * 0.13
        w_env = gate_weights[:, 3:4]
        gate_weights_boosted = torch.softmax(torch.cat([w_cnn, w_hand, w_sev, w_env], dim=1), dim=-1)

        w_cnn = gate_weights_boosted[:, 0:1]
        w_hand = gate_weights_boosted[:, 1:2]
        w_sev = gate_weights_boosted[:, 2:3]
        w_env = gate_weights_boosted[:, 3:4]

        # Fused 4-branch representation
        fused = torch.cat([h_cnn_en * w_cnn, h_hand_en * w_hand, h_sev_en * w_sev, h_env_en * w_env], dim=-1)
        fused = self.fusion_norm(fused)

        logits = self.classifier(fused)
        evidence = self.evidence_head(fused)
        alpha = evidence + 1.0  # Dirichlet parameters
        total_strength = torch.sum(alpha, dim=-1, keepdim=True)  # S
        epistemic_uncertainty = self.num_classes / total_strength  # u = K / S

        sev_pred = self.severity_head(fused)
        conf_pred = self.confidence_head(fused)

        u_val = float(epistemic_uncertainty.mean().item())
        is_ood = u_val > 0.40  # Out of distribution threshold

        info = {
            "branch_weights": {
                "deep_cnn": float(w_cnn.mean().item()),
                "handcrafted_texture": float(w_hand.mean().item()),
                "severity_segmentation": float(w_sev.mean().item()),
                "environmental_priors": float(w_env.mean().item()),
            },
            "predicted_severity": float(sev_pred.mean().item()),
            "calibrated_confidence": float(conf_pred.mean().item()),
            "epistemic_uncertainty": round(u_val, 4),
            "is_out_of_distribution": is_ood,
            "is_very_early": bool((is_very_early.mean().item()) > 0.5),
        }

        return logits, fused, info


# Alias for backward compatibility
CrossModalAttentionFusion = CrossModalAttentionFusionV12
