"""Lightweight Parameter-Efficient LoRA Adapters for MiniLMPro (RTX 2050 4 GB Safe).

Allows low-VRAM domain & preference fine-tuning (rank=8, <1.5 MB delta) and exact linear
re-merging (`W + (alpha/r) * B @ A`) back into standard `MiniLMPro` weights so `arch_hash`
stays 100% invariant at inference time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass(frozen=True)
class LoRAConfig:
    rank: int = 8
    alpha: float = 16.0
    dropout: float = 0.05
    target_modules: tuple[str, ...] = ("q_proj", "k_proj", "v_proj", "out_proj", "w1", "w2", "w3")


class LoRALinear(nn.Module):
    """Drop-in Linear + low-rank adapter (B initialized to zero => exact step-0 identity)."""

    def __init__(self, base: nn.Linear, *, rank: int = 8, alpha: float = 16.0, dropout: float = 0.05) -> None:
        super().__init__()
        self.base = base
        self.rank = int(rank)
        self.alpha = float(alpha)
        self.scaling = self.alpha / max(1, self.rank)
        self.drop = nn.Dropout(float(dropout)) if dropout > 0 else nn.Identity()

        for p in self.base.parameters():
            p.requires_grad = False

        dev = base.weight.device
        dt = base.weight.dtype
        self.lora_A = nn.Parameter(torch.empty(self.rank, base.in_features, device=dev, dtype=dt))
        self.lora_B = nn.Parameter(torch.zeros(base.out_features, self.rank, device=dev, dtype=dt))
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.base(x)
        delta = F.linear(F.linear(self.drop(x), self.lora_A), self.lora_B) * self.scaling
        return out + delta

    def merged_linear(self) -> nn.Linear:
        """Fold adapter delta directly into `base` weight without modifying module dimensions."""
        with torch.no_grad():
            delta_w = (self.lora_B @ self.lora_A) * self.scaling
            self.base.weight.data.add_(delta_w.to(self.base.weight.dtype))
        for p in self.base.parameters():
            p.requires_grad = True
        return self.base


def _iter_parent_slots(root: nn.Module) -> Iterable[tuple[nn.Module, str, nn.Module]]:
    for name, child in root.named_children():
        yield root, name, child
        yield from _iter_parent_slots(child)


def inject_lora_adapters(model: nn.Module, config: LoRAConfig | None = None) -> int:
    """Freeze base model and wrap matching `nn.Linear` projections with `LoRALinear`."""
    cfg = config or LoRAConfig()
    for p in model.parameters():
        p.requires_grad = False

    wrapped = 0
    targets = set(cfg.target_modules)
    for parent, attr, child in list(_iter_parent_slots(model)):
        if attr in targets and isinstance(child, nn.Linear):
            setattr(
                parent,
                attr,
                LoRALinear(child, rank=cfg.rank, alpha=cfg.alpha, dropout=cfg.dropout),
            )
            wrapped += 1
    return wrapped


def merge_lora_and_unwrap(model: nn.Module) -> int:
    """Merge all `LoRALinear` adapters back into base `nn.Linear` layers cleanly."""
    merged = 0
    for parent, attr, child in list(_iter_parent_slots(model)):
        if isinstance(child, LoRALinear):
            setattr(parent, attr, child.merged_linear())
            merged += 1
    return merged


def extract_lora_state_dict(model: nn.Module) -> dict[str, torch.Tensor]:
    """Export only trainable LoRA weights (<1.5 MB) for modular crop/skill adapter storage."""
    return {
        k: v.detach().cpu().clone()
        for k, v in model.state_dict().items()
        if "lora_A" in k or "lora_B" in k
    }
