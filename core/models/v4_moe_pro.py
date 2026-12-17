"""KrushiVerseAI v4 Frontier Architecture — Sparse Mixture-of-Experts (`MiniMoEPro`).

Scales capacity to ~36M total parameters across 4 domain-specialized SwiGLU experts per layer
with Top-2 routing (~21M active compute per token), preserving exact RoPE/RMSNorm/GQA attention
symmetry so weights can be warm-started ("Sparse Upcycling") directly from `MiniLMPro` 18M.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

from core.models.v3_18M_pro import (
    GroupedQueryAttention,
    MiniLMPro,
    RMSNorm,
    RotaryPositionalEmbedding,
    SwiGLUFFN,
)


class SparseMoEFFN(nn.Module):
    """Top-k gated Mixture-of-Experts SwiGLU layer with Switch-style load-balancing loss."""

    def __init__(
        self,
        n_embd: int = 320,
        n_hidden: int = 640,
        num_experts: int = 4,
        top_k: int = 2,
    ) -> None:
        super().__init__()
        self.num_experts = int(num_experts)
        self.top_k = min(int(top_k), self.num_experts)
        self.gate = nn.Linear(n_embd, self.num_experts, bias=False)
        self.experts = nn.ModuleList([SwiGLUFFN(n_embd, n_hidden) for _ in range(self.num_experts)])
        self.last_aux_loss: torch.Tensor = torch.tensor(0.0)
        self.last_expert_fractions: list[float] = [1.0 / self.num_experts] * self.num_experts

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        B, T, C = x.shape
        x_flat = x.view(-1, C)  # [N, C]
        n_tokens = x_flat.size(0)

        logits = self.gate(x_flat)  # [N, E]
        probs = F.softmax(logits.float(), dim=-1)  # [N, E]
        topk_vals, topk_idx = torch.topk(probs, self.top_k, dim=-1)
        topk_weights = topk_vals / topk_vals.sum(dim=-1, keepdim=True).clamp(min=1e-6)

        # Auxiliary load-balancing loss (Fedus et al.): E * sum_i(f_i * P_i)
        one_hot = F.one_hot(topk_idx[:, 0], num_classes=self.num_experts).float()
        f_i = one_hot.mean(dim=0)
        p_i = probs.mean(dim=0)
        self.last_aux_loss = (self.num_experts * (f_i * p_i).sum()).to(x.dtype)
        self.last_expert_fractions = [round(float(v), 4) for v in f_i.detach().cpu().tolist()]

        out = torch.zeros_like(x_flat)
        for e_idx, expert in enumerate(self.experts):
            # Gather all token positions selecting expert e_idx in any top-k slot
            mask = topk_idx == e_idx  # [N, K]
            if not mask.any():
                continue
            tok_pos, slot_pos = torch.nonzero(mask, as_tuple=True)
            expert_in = x_flat[tok_pos]
            expert_out = expert(expert_in)
            w = topk_weights[tok_pos, slot_pos].to(expert_out.dtype).unsqueeze(-1)
            out.index_add_(0, tok_pos, expert_out * w)

        return out.view(B, T, C)


class MoETransformerBlock(nn.Module):
    """Single Transformer block combining GQA + SparseMoEFFN."""

    def __init__(
        self,
        n_embd: int = 320,
        n_head: int = 8,
        n_kv_head: int = 4,
        head_dim: int = 40,
        n_hidden: int = 640,
        num_experts: int = 4,
        top_k: int = 2,
        dropout: float = 0.0,
    ) -> None:
        super().__init__()
        self.ln_1 = RMSNorm(n_embd)
        self.attn = GroupedQueryAttention(n_embd, n_head, n_kv_head, head_dim, dropout=dropout)
        self.ln_2 = RMSNorm(n_embd)
        self.moe = SparseMoEFFN(n_embd, n_hidden, num_experts=num_experts, top_k=top_k)
        self.ffn_drop = nn.Dropout(float(dropout or 0.0))

    def forward(
        self,
        x: torch.Tensor,
        cos: torch.Tensor,
        sin: torch.Tensor,
        kv_cache: tuple[torch.Tensor, torch.Tensor] | None = None,
        use_cache: bool = False,
    ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor] | None]:
        attn_out, new_kv = self.attn(self.ln_1(x), cos, sin, kv_cache=kv_cache, use_cache=use_cache)
        x = x + attn_out
        x = x + self.ffn_drop(self.moe(self.ln_2(x)))
        return x, new_kv


class MiniMoEPro(nn.Module):
    """KrushiVerseAI v4 Frontier Sparse MoE Decoder (~36M total / ~21M active params)."""

    def __init__(
        self,
        vocab_size: int = 8192,
        n_embd: int = 320,
        n_layer: int = 12,
        n_head: int = 8,
        n_kv_head: int = 4,
        head_dim: int = 40,
        n_hidden: int = 640,
        num_experts: int = 4,
        top_k: int = 2,
        block_size: int = 1024,
        rope_theta: float = 50000.0,
        dropout: float = 0.0,
        aux_loss_coef: float = 0.01,
    ) -> None:
        super().__init__()
        self.vocab_size = vocab_size
        self.n_embd = n_embd
        self.block_size = block_size
        self.num_experts = num_experts
        self.top_k = top_k
        self.aux_loss_coef = float(aux_loss_coef)

        self.tok_embeddings = nn.Embedding(vocab_size, n_embd)
        self.emb_drop = nn.Dropout(float(dropout or 0.0))
        self.rope = RotaryPositionalEmbedding(head_dim, max_seq_len=max(2048, block_size), theta=rope_theta)
        self.layers = nn.ModuleList([
            MoETransformerBlock(
                n_embd, n_head, n_kv_head, head_dim, n_hidden,
                num_experts=num_experts, top_k=top_k, dropout=dropout,
            )
            for _ in range(n_layer)
        ])
        self.ln_f = RMSNorm(n_embd)
        self.lm_head = nn.Linear(n_embd, vocab_size, bias=False)
        self.tok_embeddings.weight = self.lm_head.weight
        self.last_aux_loss = torch.tensor(0.0)

    def get_num_params(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def forward(
        self,
        idx: torch.Tensor,
        targets: torch.Tensor | None = None,
        kv_caches: list[tuple[torch.Tensor, torch.Tensor] | None] | None = None,
        use_cache: bool = False,
        start_pos: int = 0,
    ) -> tuple[torch.Tensor, torch.Tensor | None] | tuple[torch.Tensor, torch.Tensor | None, list[Any]]:
        B, T = idx.shape
        x = self.emb_drop(self.tok_embeddings(idx))
        cos, sin = self.rope(x, T, start_pos=start_pos)

        new_caches = [] if use_cache else None
        aux_sum = torch.tensor(0.0, device=x.device, dtype=x.dtype)
        for i, layer in enumerate(self.layers):
            lc = kv_caches[i] if kv_caches is not None else None
            x, new_kv = layer(x, cos, sin, kv_cache=lc, use_cache=use_cache)
            aux_sum = aux_sum + layer.moe.last_aux_loss
            if use_cache:
                new_caches.append(new_kv)

        self.last_aux_loss = aux_sum / max(1, len(self.layers))
        logits = self.lm_head(self.ln_f(x))
        loss = None
        if targets is not None:
            ce = F.cross_entropy(logits.view(-1, self.vocab_size), targets.view(-1), ignore_index=-100)
            loss = ce + self.aux_loss_coef * self.last_aux_loss

        if use_cache:
            return logits, loss, new_caches
        return logits, loss

    def arch_fingerprint(self) -> str:
        canon = {
            "class": "MiniMoEPro",
            "vocab_size": self.vocab_size,
            "n_embd": self.n_embd,
            "n_layer": len(self.layers),
            "num_experts": self.num_experts,
            "top_k": self.top_k,
        }
        return hashlib.sha256(json.dumps(canon, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def upcycle_dense_to_moe(dense: MiniLMPro, moe: MiniMoEPro) -> int:
    """Sparse Upcycling: copy embeddings, RMSNorms, GQA projections & slice dense SwiGLU into experts."""
    copied = 0
    with torch.no_grad():
        if dense.tok_embeddings.weight.shape == moe.tok_embeddings.weight.shape:
            moe.tok_embeddings.weight.copy_(dense.tok_embeddings.weight)
            copied += 1
        moe.ln_f.weight.copy_(dense.ln_f.weight)
        for d_blk, m_blk in zip(dense.layers, moe.layers):
            m_blk.ln_1.weight.copy_(d_blk.ln_1.weight)
            m_blk.ln_2.weight.copy_(d_blk.ln_2.weight)
            m_blk.attn.load_state_dict(d_blk.attn.state_dict(), strict=True)
            copied += 1
            h_m = m_blk.moe.experts[0].w1.out_features
            h_copy = min(h_m, d_blk.ffn.w1.out_features)
            for exp in m_blk.moe.experts:
                exp.w1.weight[:h_copy, :].copy_(d_blk.ffn.w1.weight[:h_copy, :])
                exp.w2.weight[:h_copy, :].copy_(d_blk.ffn.w2.weight[:h_copy, :])
                exp.w3.weight[:, :h_copy].copy_(d_blk.ffn.w3.weight[:, :h_copy])
    return copied
