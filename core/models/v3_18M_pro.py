"""KrushiVerseAI Mini v3 - 18M Pro Premium Model Architecture (Sprint 6.1).

Parameters: 18.12M | 12 Layers | 8 Query Heads | 4 KV Heads (GQA 2:1)
Embedding: 320 | Head Dim: 40 | SwiGLU FFN: 864 | RoPE Theta: 50,000 | RMSNorm | QK-Norm
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class RMSNorm(nn.Module):
    """Root Mean Square Layer Normalization."""

    def __init__(self, dim: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        variance = x.pow(2).mean(-1, keepdim=True)
        return x * torch.rsqrt(variance + self.eps) * self.weight


class RotaryPositionalEmbedding(nn.Module):
    """Rotary Position Embedding (RoPE) with theta 50,000 and optional linear scaling."""

    def __init__(
        self,
        dim: int,
        max_seq_len: int = 2048,
        theta: float = 50000.0,
        scaling_factor: float = 1.0,
    ) -> None:
        super().__init__()
        inv_freq = 1.0 / (theta ** (torch.arange(0, dim, 2).float() / dim))
        if scaling_factor > 1.0:
            inv_freq = inv_freq / float(scaling_factor)
        self.register_buffer("inv_freq", inv_freq, persistent=False)

        t = torch.arange(max_seq_len, dtype=torch.float32)
        freqs = torch.outer(t, inv_freq)
        emb = torch.cat((freqs, freqs), dim=-1)
        self.register_buffer("cos_cached", emb.cos(), persistent=False)
        self.register_buffer("sin_cached", emb.sin(), persistent=False)

    def forward(self, x: torch.Tensor, seq_len: int, start_pos: int = 0) -> tuple[torch.Tensor, torch.Tensor]:
        return self.cos_cached[start_pos : start_pos + seq_len, :], self.sin_cached[start_pos : start_pos + seq_len, :]


def apply_rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """Applies RoPE rotation to query/key tensors."""
    seq_len = x.shape[1]
    cos = cos[:seq_len, :].unsqueeze(0).unsqueeze(2)  # [1, seq_len, 1, dim]
    sin = sin[:seq_len, :].unsqueeze(0).unsqueeze(2)

    x1 = x[..., : x.shape[-1] // 2]
    x2 = x[..., x.shape[-1] // 2 :]
    rotated = torch.cat((-x2, x1), dim=-1)
    return (x * cos) + (rotated * sin)


class GroupedQueryAttention(nn.Module):
    """Grouped-Query Attention (GQA) with 8 Query heads & 4 KV heads (2:1 ratio) and KV caching."""

    def __init__(
        self,
        n_embd: int = 320,
        n_head: int = 8,
        n_kv_head: int = 4,
        head_dim: int = 40,
        qk_norm: bool = True,
        dropout: float = 0.0,
    ) -> None:
        super().__init__()
        self.n_head = n_head
        self.n_kv_head = n_kv_head
        self.head_dim = head_dim
        self.num_queries_per_kv = n_head // n_kv_head
        self.dropout = float(dropout or 0.0)

        self.q_proj = nn.Linear(n_embd, n_head * head_dim, bias=False)
        self.k_proj = nn.Linear(n_embd, n_kv_head * head_dim, bias=False)
        self.v_proj = nn.Linear(n_embd, n_kv_head * head_dim, bias=False)
        self.out_proj = nn.Linear(n_head * head_dim, n_embd, bias=False)
        self.resid_drop = nn.Dropout(self.dropout)

        self.qk_norm = qk_norm
        if qk_norm:
            self.q_norm = RMSNorm(head_dim)
            self.k_norm = RMSNorm(head_dim)

    def forward(
        self,
        x: torch.Tensor,
        cos: torch.Tensor,
        sin: torch.Tensor,
        kv_cache: tuple[torch.Tensor, torch.Tensor] | None = None,
        use_cache: bool = False,
    ) -> tuple[torch.Tensor, tuple[torch.Tensor, torch.Tensor] | None]:
        B, T, C = x.shape

        q = self.q_proj(x).view(B, T, self.n_head, self.head_dim)
        k = self.k_proj(x).view(B, T, self.n_kv_head, self.head_dim)
        v = self.v_proj(x).view(B, T, self.n_kv_head, self.head_dim)

        if self.qk_norm:
            q = self.q_norm(q)
            k = self.k_norm(k)

        q = apply_rope(q, cos, sin)
        k = apply_rope(k, cos, sin)

        if kv_cache is not None:
            k_prev, v_prev = kv_cache
            k = torch.cat([k_prev, k], dim=1)
            v = torch.cat([v_prev, v], dim=1)

        new_kv_cache = (k, v) if use_cache else None

        # Expand KV heads to match Q heads for GQA
        k_expanded = k.repeat_interleave(self.num_queries_per_kv, dim=2)
        v_expanded = v.repeat_interleave(self.num_queries_per_kv, dim=2)

        # Transpose for PyTorch Scaled Dot-Product Attention: [B, H, T, HeadDim]
        q_t = q.transpose(1, 2)
        k_t = k_expanded.transpose(1, 2)
        v_t = v_expanded.transpose(1, 2)

        # SDPA (Causal Attention when full sequence, unmasked when single-token decoding with cache)
        is_causal = (T > 1 and kv_cache is None)
        drop_p = self.dropout if (self.training and self.dropout > 0.0) else 0.0
        out = F.scaled_dot_product_attention(q_t, k_t, v_t, dropout_p=drop_p, is_causal=is_causal)
        out = out.transpose(1, 2).contiguous().view(B, T, -1)
        return self.resid_drop(self.out_proj(out)), new_kv_cache


class SwiGLUFFN(nn.Module):
    """SwiGLU Feed-Forward Network."""

    def __init__(self, n_embd: int = 320, n_hidden: int = 864) -> None:
        super().__init__()
        self.w1 = nn.Linear(n_embd, n_hidden, bias=False)
        self.w2 = nn.Linear(n_embd, n_hidden, bias=False)
        self.w3 = nn.Linear(n_hidden, n_embd, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w3(F.silu(self.w1(x)) * self.w2(x))


class TransformerBlock(nn.Module):
    """Single Transformer Block with RMSNorm, GQA, and SwiGLU FFN."""

    def __init__(
        self,
        n_embd: int = 320,
        n_head: int = 8,
        n_kv_head: int = 4,
        head_dim: int = 40,
        n_hidden: int = 864,
        dropout: float = 0.0,
    ) -> None:
        super().__init__()
        self.ln_1 = RMSNorm(n_embd)
        self.attn = GroupedQueryAttention(n_embd, n_head, n_kv_head, head_dim, dropout=dropout)
        self.ln_2 = RMSNorm(n_embd)
        self.ffn = SwiGLUFFN(n_embd, n_hidden)
        self.ffn_drop = nn.Dropout(float(dropout or 0.0))
        self._use_checkpoint = False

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
        x = x + self.ffn_drop(self.ffn(self.ln_2(x)))
        return x, new_kv


def _prepare_copy_and_penalty_state(
    *,
    vocab_size: int,
    device: torch.device,
    dtype: torch.dtype,
    copy_bias_ids: list[int] | set[int] | None,
    top1_anchor_ids: list[int] | set[int] | None,
    evidence_seq: list[int] | None,
    penalty_ids: list[int] | set[int] | None,
    penalty_weight: float,
) -> dict[str, Any]:
    """Precompute vectorized logit-bias indices and O(1) bigram/trigram evidence lookup tables once per prompt."""
    penalty_vec: torch.Tensor | None = None
    if penalty_ids and penalty_weight > 0.0:
        valid_pen = [int(t) for t in penalty_ids if 5 < int(t) < vocab_size]
        if valid_pen:
            penalty_vec = torch.zeros(vocab_size, device=device, dtype=dtype)
            idx_t = torch.tensor(valid_pen, device=device, dtype=torch.long)
            penalty_vec.index_fill_(0, idx_t, float(penalty_weight))

    copy_idx_t: torch.Tensor | None = None
    if copy_bias_ids:
        valid_copy = sorted({int(t) for t in copy_bias_ids if 6 < int(t) < vocab_size})
        if valid_copy:
            copy_idx_t = torch.tensor(valid_copy, device=device, dtype=torch.long)

    top1_idx_t: torch.Tensor | None = None
    if top1_anchor_ids:
        valid_top1 = sorted({int(t) for t in top1_anchor_ids if 6 < int(t) < vocab_size})
        if valid_top1:
            top1_idx_t = torch.tensor(valid_top1, device=device, dtype=torch.long)

    ev_next_1: dict[int, set[int]] = {}
    ev_next_2: dict[tuple[int, int], set[int]] = {}
    if evidence_seq:
        ev = [int(t) for t in evidence_seq]
        for idx_e in range(len(ev) - 1):
            nxt = ev[idx_e + 1]
            if nxt <= 6 or nxt >= vocab_size:
                continue
            cur = ev[idx_e]
            if cur > 6:
                ev_next_1.setdefault(cur, set()).add(nxt)
            if idx_e >= 1:
                ev_next_2.setdefault((ev[idx_e - 1], cur), set()).add(nxt)

    return {
        "penalty_vec": penalty_vec,
        "copy_idx_t": copy_idx_t,
        "top1_idx_t": top1_idx_t,
        "ev_next_1": ev_next_1,
        "ev_next_2": ev_next_2,
    }


def _sample_next_token(
    logits: torch.Tensor,
    generated_ids: torch.Tensor,
    *,
    temperature: float,
    top_k: int | None,
    top_p: float | None,
    repetition_penalty: float,
    copy_bias_ids: set[int] | None = None,
    copy_bias: float = 0.0,
    completion_tail: torch.Tensor | None = None,
    evidence_seq: list[int] | None = None,
    top1_anchor_ids: set[int] | None = None,
    penalty_ids: set[int] | None = None,
    penalty_weight: float = 10.0,
    decode_state: dict[str, Any] | None = None,
) -> torch.Tensor:
    """Sample next token ID with repetition penalty, evidence grounding mask, pointer prior, top-k/p."""
    step_logits = logits.clone()
    if repetition_penalty and repetition_penalty > 1.0 and generated_ids.numel() > 0:
        for b in range(step_logits.size(0)):
            seen = torch.unique(generated_ids[b])
            scores = step_logits[b, seen]
            step_logits[b, seen] = torch.where(
                scores < 0, scores * repetition_penalty, scores / repetition_penalty
            )

    vocab_n = step_logits.size(-1)
    # Off-evidence entity & ungrounded numeric mask (vectorized when decode_state is precomputed)
    pen_vec = decode_state.get("penalty_vec") if decode_state is not None else None
    if pen_vec is not None:
        step_logits -= pen_vec.unsqueeze(0)
    elif penalty_ids and penalty_weight > 0.0:
        valid_pen = [int(tid) for tid in penalty_ids if 5 < int(tid) < vocab_n]
        if valid_pen:
            step_logits[:, torch.tensor(valid_pen, device=step_logits.device, dtype=torch.long)] -= penalty_weight

    # Pointer-Continuation + Selective Evidence-Copy Prior (neural kNN-style evidence grounding)
    has_copy_targets = (
        (decode_state is not None and (decode_state.get("copy_idx_t") is not None or decode_state.get("top1_idx_t") is not None or bool(decode_state.get("ev_next_1"))))
        or bool(copy_bias_ids or evidence_seq or top1_anchor_ids)
    )
    if copy_bias > 0.0 and has_copy_targets:
        tail_list: list[int] = completion_tail[0].tolist() if (completion_tail is not None and completion_tail.numel() > 0) else []
        in_think = (4 in tail_list) and (5 not in tail_list) and (6 not in tail_list)
        if not in_think:
            if 6 in tail_list:
                ans_start = len(tail_list) - 1 - tail_list[::-1].index(6) + 1
                ans_tail = tail_list[ans_start:]
            elif 5 in tail_list:
                ans_start = len(tail_list) - 1 - tail_list[::-1].index(5) + 1
                ans_tail = tail_list[ans_start:]
            else:
                ans_tail = tail_list

            comp_counts: dict[int, int] = {}
            for tid in ans_tail:
                comp_counts[tid] = comp_counts.get(tid, 0) + 1

            copy_idx_t = decode_state.get("copy_idx_t") if decode_state is not None else None
            if copy_idx_t is not None and ans_tail is not None:
                ans_t = torch.tensor([t for t in ans_tail if 0 <= t < vocab_n], device=step_logits.device, dtype=torch.long)
                counts_vec = torch.bincount(ans_t, minlength=vocab_n) if ans_t.numel() > 0 else torch.zeros(vocab_n, device=step_logits.device, dtype=torch.long)
                c_vals = counts_vec[copy_idx_t]
                z_mask = c_vals == 0
                o_mask = c_vals == 1
                if z_mask.any():
                    step_logits[:, copy_idx_t[z_mask]] += copy_bias * 0.85
                if o_mask.any():
                    step_logits[:, copy_idx_t[o_mask]] += copy_bias * 0.25
            elif copy_bias_ids:
                for tid in copy_bias_ids:
                    if 6 < tid < vocab_n:
                        cnt = comp_counts.get(tid, 0)
                        if cnt == 0:
                            step_logits[:, tid] += copy_bias * 0.85
                        elif cnt == 1:
                            step_logits[:, tid] += copy_bias * 0.25

            # Stronger opening anchor onto top-1 ranked evidence terms at the start of <answer>
            top1_idx_t = decode_state.get("top1_idx_t") if decode_state is not None else None
            if top1_idx_t is not None and len(ans_tail) < 8:
                ans_t = torch.tensor([t for t in ans_tail if 0 <= t < vocab_n], device=step_logits.device, dtype=torch.long)
                counts_vec = torch.bincount(ans_t, minlength=vocab_n) if ans_t.numel() > 0 else torch.zeros(vocab_n, device=step_logits.device, dtype=torch.long)
                z1 = counts_vec[top1_idx_t] == 0
                if z1.any():
                    step_logits[:, top1_idx_t[z1]] += copy_bias * 1.25
            elif top1_anchor_ids and len(ans_tail) < 8:
                for tid in top1_anchor_ids:
                    if 6 < tid < vocab_n and comp_counts.get(tid, 0) == 0:
                        step_logits[:, tid] += copy_bias * 1.25

            # O(1) Sequence continuation boost when recent 1-2 generated answer tokens align inside retrieved evidence
            if ans_tail:
                next_boosts: dict[int, float] = {}
                last1 = ans_tail[-1]
                last2 = ans_tail[-2] if len(ans_tail) >= 2 else None
                if decode_state is not None:
                    ev2 = decode_state.get("ev_next_2") or {}
                    ev1 = decode_state.get("ev_next_1") or {}
                    if last2 is not None:
                        for nxt in ev2.get((last2, last1), ()):
                            next_boosts[nxt] = max(next_boosts.get(nxt, 0.0), copy_bias * 2.4)
                    for nxt in ev1.get(last1, ()):
                        next_boosts[nxt] = max(next_boosts.get(nxt, 0.0), copy_bias * 1.35)
                elif evidence_seq:
                    n_ev = len(evidence_seq)
                    for idx_e in range(n_ev - 1):
                        nxt = evidence_seq[idx_e + 1]
                        if nxt <= 6 or nxt >= vocab_n:
                            continue
                        if last2 is not None and idx_e >= 1 and evidence_seq[idx_e - 1] == last2 and evidence_seq[idx_e] == last1:
                            next_boosts[nxt] = max(next_boosts.get(nxt, 0.0), copy_bias * 2.4)
                        elif evidence_seq[idx_e] == last1 and last1 > 6:
                            next_boosts[nxt] = max(next_boosts.get(nxt, 0.0), copy_bias * 1.35)
                for tid, boost in next_boosts.items():
                    if comp_counts.get(tid, 0) < 2:
                        step_logits[:, tid] += boost

    step_logits = step_logits / max(temperature, 1e-5)
    if top_k is not None and top_k > 0:
        v, _ = torch.topk(step_logits, min(top_k, step_logits.size(-1)))
        step_logits[step_logits < v[:, [-1]]] = -float("Inf")

    if top_p is not None and 0.0 < top_p < 1.0:
        sorted_logits, sorted_indices = torch.sort(step_logits, descending=True, dim=-1)
        sorted_probs = F.softmax(sorted_logits, dim=-1)
        cumsum = torch.cumsum(sorted_probs, dim=-1)
        sorted_mask = cumsum > top_p
        sorted_mask[..., 1:] = sorted_mask[..., :-1].clone()
        sorted_mask[..., 0] = False
        sorted_logits = sorted_logits.masked_fill(sorted_mask, float("-inf"))
        filtered_probs = F.softmax(sorted_logits, dim=-1)
        next_sorted = torch.multinomial(filtered_probs, num_samples=1)
        return torch.gather(sorted_indices, -1, next_sorted)

    probs = F.softmax(step_logits, dim=-1)
    return torch.multinomial(probs, num_samples=1)


class MiniLMPro(nn.Module):
    """KrushiVerseAI Mini v3 - 18M Pro Premium Decoder Transformer (16.27M Parameters)."""

    def __init__(
        self,
        vocab_size: int = 8192,
        n_embd: int = 320,
        n_layer: int = 12,
        n_head: int = 8,
        n_kv_head: int = 4,
        head_dim: int = 40,
        n_hidden: int = 864,
        block_size: int = 1024,
        rope_theta: float = 50000.0,
        dropout: float = 0.0,
        rope_scaling_factor: float = 1.0,
        gradient_checkpointing: bool = False,
        max_seq_len: int = 2048,
    ) -> None:
        super().__init__()
        self.vocab_size = vocab_size
        self.block_size = block_size
        self.n_embd = n_embd
        self.gradient_checkpointing = bool(gradient_checkpointing)

        self.tok_embeddings = nn.Embedding(vocab_size, n_embd)
        self.emb_drop = nn.Dropout(float(dropout or 0.0))
        self.rope = RotaryPositionalEmbedding(
            head_dim,
            max_seq_len=max(max_seq_len, block_size),
            theta=rope_theta,
            scaling_factor=rope_scaling_factor,
        )

        self.layers = nn.ModuleList([
            TransformerBlock(n_embd, n_head, n_kv_head, head_dim, n_hidden, dropout=dropout)
            for _ in range(n_layer)
        ])

        self.ln_f = RMSNorm(n_embd)
        self.lm_head = nn.Linear(n_embd, vocab_size, bias=False)

        # Weight tying
        self.tok_embeddings.weight = self.lm_head.weight

        self.apply(self._init_weights)

    def _init_weights(self, module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)
        elif isinstance(module, nn.Embedding):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def get_num_params(self) -> int:
        """Returns total trainable parameter count."""
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def forward(
        self,
        idx: torch.Tensor,
        targets: torch.Tensor | None = None,
        kv_caches: list[tuple[torch.Tensor, torch.Tensor] | None] | None = None,
        use_cache: bool = False,
        start_pos: int = 0,
    ) -> tuple[torch.Tensor, torch.Tensor | None, list[tuple[torch.Tensor, torch.Tensor] | None] | None]:
        B, T = idx.shape
        x = self.emb_drop(self.tok_embeddings(idx))
        cos, sin = self.rope(x, T, start_pos=start_pos)

        new_kv_caches = [] if use_cache else None
        for i, layer in enumerate(self.layers):
            layer_cache = kv_caches[i] if kv_caches is not None else None
            use_ckpt = (
                (self.gradient_checkpointing or getattr(layer, "_use_checkpoint", False))
                and self.training
                and not use_cache
                and layer_cache is None
            )
            if use_ckpt:
                x = torch.utils.checkpoint.checkpoint(
                    lambda hidden, _layer=layer: _layer(hidden, cos, sin, kv_cache=None, use_cache=False)[0],
                    x,
                    use_reentrant=False,
                )
                new_kv = None
            else:
                x, new_kv = layer(x, cos, sin, kv_cache=layer_cache, use_cache=use_cache)
            if use_cache:
                new_kv_caches.append(new_kv)

        x = self.ln_f(x)
        logits = self.lm_head(x)

        loss = None
        if targets is not None:
            # ignore_index=-100 so pad / masked SFT tokens do not dominate loss
            loss = F.cross_entropy(
                logits.view(-1, self.vocab_size),
                targets.view(-1),
                ignore_index=-100,
            )

        if use_cache:
            return logits, loss, new_kv_caches
        return logits, loss

    @torch.no_grad()
    def generate(
        self,
        idx: torch.Tensor,
        max_new_tokens: int = 250,
        temperature: float = 0.7,
        top_k: int | None = 40,
        top_p: float | None = None,
        repetition_penalty: float = 1.0,
        eos_token_id: int | None = 3,
        stop_token_ids: list[int] | None = None,
        use_cache: bool = True,
        copy_bias_ids: list[int] | set[int] | None = None,
        copy_bias: float = 0.0,
        evidence_seq: list[int] | None = None,
        top1_anchor_ids: list[int] | set[int] | None = None,
        penalty_ids: list[int] | set[int] | None = None,
        penalty_weight: float = 10.0,
    ) -> torch.Tensor:
        """Autoregressively generates token IDs with KV-caching; stops early on EOS / stop ids."""
        stops = set(int(x) for x in (stop_token_ids or []))
        if eos_token_id is not None:
            stops.add(int(eos_token_id))
        copy_set = set(int(x) for x in copy_bias_ids) if copy_bias_ids else None
        ev_seq = [int(x) for x in evidence_seq] if evidence_seq else None
        top1_set = set(int(x) for x in top1_anchor_ids) if top1_anchor_ids else None
        pen_set = set(int(x) for x in penalty_ids) if penalty_ids else None
        init_prompt_len = idx.size(1)
        decode_state = _prepare_copy_and_penalty_state(
            vocab_size=self.vocab_size,
            device=idx.device,
            dtype=self.lm_head.weight.dtype,
            copy_bias_ids=copy_set,
            top1_anchor_ids=top1_set,
            evidence_seq=ev_seq,
            penalty_ids=pen_set,
            penalty_weight=penalty_weight,
        )

        if not use_cache:
            for _ in range(max_new_tokens):
                idx_cond = idx if idx.size(1) <= self.block_size else idx[:, -self.block_size :]
                logits, _ = self(idx_cond)
                comp_tail = idx[:, init_prompt_len:] if idx.size(1) > init_prompt_len else None
                idx_next = _sample_next_token(
                    logits[:, -1, :],
                    idx_cond,
                    temperature=temperature,
                    top_k=top_k,
                    top_p=top_p,
                    repetition_penalty=repetition_penalty,
                    copy_bias_ids=copy_set,
                    copy_bias=copy_bias,
                    completion_tail=comp_tail,
                    evidence_seq=ev_seq,
                    top1_anchor_ids=top1_set,
                    penalty_ids=pen_set,
                    penalty_weight=penalty_weight,
                    decode_state=decode_state,
                )
                idx = torch.cat((idx, idx_next), dim=1)
                if stops and int(idx_next.item()) in stops:
                    break
            return idx

        # Fast KV-cached generation
        B, prompt_len = idx.shape
        if prompt_len > self.block_size:
            idx = idx[:, -self.block_size :]
            prompt_len = idx.size(1)
            init_prompt_len = prompt_len
        # 1. Prefill step
        logits, _, kv_caches = self(idx, use_cache=True, start_pos=0)
        curr_token = _sample_next_token(
            logits[:, -1, :],
            idx,
            temperature=temperature,
            top_k=top_k,
            top_p=top_p,
            repetition_penalty=repetition_penalty,
            copy_bias_ids=copy_set,
            copy_bias=copy_bias,
            completion_tail=None,
            evidence_seq=ev_seq,
            top1_anchor_ids=top1_set,
            penalty_ids=pen_set,
            penalty_weight=penalty_weight,
            decode_state=decode_state,
        )
        idx = torch.cat((idx, curr_token), dim=1)

        if stops and int(curr_token.item()) in stops:
            return idx

        # 2. Incremental single-token decoding
        curr_pos = prompt_len
        for _ in range(max_new_tokens - 1):
            if curr_pos >= self.block_size:
                break

            logits, _, kv_caches = self(
                curr_token,
                kv_caches=kv_caches,
                use_cache=True,
                start_pos=curr_pos,
            )
            comp_tail = idx[:, init_prompt_len:] if idx.size(1) > init_prompt_len else None
            curr_token = _sample_next_token(
                logits[:, -1, :],
                idx,
                temperature=temperature,
                top_k=top_k,
                top_p=top_p,
                repetition_penalty=repetition_penalty,
                copy_bias_ids=copy_set,
                copy_bias=copy_bias,
                completion_tail=comp_tail,
                evidence_seq=ev_seq,
                top1_anchor_ids=top1_set,
                penalty_ids=pen_set,
                penalty_weight=penalty_weight,
                decode_state=decode_state,
            )
            idx = torch.cat((idx, curr_token), dim=1)
            curr_pos += 1

            if stops and int(curr_token.item()) in stops:
                break

        return idx


def _arch_fingerprint(model: "MiniLMPro") -> str:
    """Stable sha256 over the model's architecture hyperparameters.

    Written into checkpoints and compared at load time so a checkpoint
    trained under a different architecture (e.g. legacy 12M MiniLM, or a
    drifted v3 config) is rejected instead of silently loading with
    missing/unexpected tensors. Fields are derived from the live model so
    the hash always reflects what the weights were trained for.
    """
    try:
        first_layer = model.layers[0]
        rope_theta = 50000.0
        if hasattr(model, "rope") and hasattr(model.rope, "inv_freq"):
            # theta ** (2 / dim) = inv_freq[1] ** -1  →  theta = inv_freq[1] ** (-dim / 2)
            dim = first_layer.attn.head_dim
            inv = model.rope.inv_freq.detach().cpu().tolist()
            if len(inv) >= 2 and inv[1]:
                try:
                    rope_theta = round(float(inv[1]) ** (-dim / 2.0), 4)
                except (ValueError, OverflowError):
                    rope_theta = 50000.0
        canon = {
            "vocab_size": int(model.vocab_size),
            "n_embd": int(model.n_embd),
            "n_layer": len(model.layers),
            "n_head": int(first_layer.attn.n_head),
            "n_kv_head": int(first_layer.attn.n_kv_head),
            "head_dim": int(first_layer.attn.head_dim),
            "n_hidden": int(first_layer.ffn.w1.out_features),
            "block_size": int(model.block_size),
            "rope_theta": rope_theta,
        }
        return hashlib.sha256(json.dumps(canon, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    except Exception:
        return "unknown"


def build_18M_pro_model(
    vocab_size: int | None = None,
    *,
    config_path: str | Path | None = None,
    gradient_checkpointing: bool = False,
) -> MiniLMPro:
    """Instantiates MiniLMPro according to config_v3_18M_pro.json.

    When ``config_path`` is omitted, preserves the canonical 3.0.0 architecture
    shape (320 embd, 12 layers, 8Q/4KV, head_dim=40, 864 FFN, block=1024,
    theta=50000) so existing checkpoints match ``_arch_fingerprint``. Pass
    ``config_path`` to construct an updated config-driven variant (e.g. 3.1.0).
    """
    default_cfg = Path(__file__).resolve().parent.parent.parent / "configs" / "config_v3_18M_pro.json"
    cfg_file = Path(config_path) if config_path else default_cfg
    hp: dict[str, Any] = {}
    if cfg_file.exists():
        try:
            hp = json.loads(cfg_file.read_text(encoding="utf-8")).get("hyperparameters") or {}
        except Exception:
            hp = {}

    resolved_vocab = int(vocab_size if vocab_size is not None else (hp.get("vocab_size") or 8192))
    if config_path is None:
        return MiniLMPro(
            vocab_size=resolved_vocab,
            n_embd=320,
            n_layer=12,
            n_head=8,
            n_kv_head=4,
            head_dim=40,
            n_hidden=864,
            block_size=1024,
            rope_theta=50000.0,
            dropout=float(hp.get("dropout") or 0.0),
            gradient_checkpointing=gradient_checkpointing,
        )

    n_embd = int(hp.get("n_embd") or 320)
    n_head = int(hp.get("n_head") or 8)
    head_dim = int(hp.get("head_dim") or (n_embd // n_head))
    rope_scaling = hp.get("rope_scaling") if isinstance(hp.get("rope_scaling"), dict) else {}
    return MiniLMPro(
        vocab_size=resolved_vocab,
        n_embd=n_embd,
        n_layer=int(hp.get("n_layer") or 12),
        n_head=n_head,
        n_kv_head=int(hp.get("n_kv_head") or 4),
        head_dim=head_dim,
        n_hidden=int(hp.get("n_hidden") or 864),
        block_size=int(hp.get("block_size") or 1024),
        rope_theta=float(hp.get("rope_theta") or 50000.0),
        dropout=float(hp.get("dropout") or 0.0),
        rope_scaling_factor=float(rope_scaling.get("factor") or 1.0),
        gradient_checkpointing=gradient_checkpointing,
        max_seq_len=int(hp.get("block_size_ext") or 2048),
    )


if __name__ == "__main__":
    model = build_18M_pro_model()
    params = model.get_num_params()
    print(f"MiniLMPro (18M Pro) initialized!")
    print(f"Total Parameters: {params:,} ({round(params/1e6, 2)}M)")
    x = torch.randint(0, 8192, (2, 1024))
    logits, loss = model(x, targets=x)
    print(f"Forward Pass OK! Logits shape: {logits.shape}, Loss: {loss.item():.4f}")
