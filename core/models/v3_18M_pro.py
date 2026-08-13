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
    """Rotary Position Embedding (RoPE) with theta 50,000 for block sizes up to 2048."""

    def __init__(self, dim: int, max_seq_len: int = 2048, theta: float = 50000.0) -> None:
        super().__init__()
        inv_freq = 1.0 / (theta ** (torch.arange(0, dim, 2).float() / dim))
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

    def __init__(self, n_embd: int = 320, n_head: int = 8, n_kv_head: int = 4, head_dim: int = 40, qk_norm: bool = True) -> None:
        super().__init__()
        self.n_head = n_head
        self.n_kv_head = n_kv_head
        self.head_dim = head_dim
        self.num_queries_per_kv = n_head // n_kv_head

        self.q_proj = nn.Linear(n_embd, n_head * head_dim, bias=False)
        self.k_proj = nn.Linear(n_embd, n_kv_head * head_dim, bias=False)
        self.v_proj = nn.Linear(n_embd, n_kv_head * head_dim, bias=False)
        self.out_proj = nn.Linear(n_head * head_dim, n_embd, bias=False)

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
        out = F.scaled_dot_product_attention(q_t, k_t, v_t, is_causal=is_causal)
        out = out.transpose(1, 2).contiguous().view(B, T, -1)
        return self.out_proj(out), new_kv_cache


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

    def __init__(self, n_embd: int = 320, n_head: int = 8, n_kv_head: int = 4, head_dim: int = 40, n_hidden: int = 864) -> None:
        super().__init__()
        self.ln_1 = RMSNorm(n_embd)
        self.attn = GroupedQueryAttention(n_embd, n_head, n_kv_head, head_dim)
        self.ln_2 = RMSNorm(n_embd)
        self.ffn = SwiGLUFFN(n_embd, n_hidden)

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
        x = x + self.ffn(self.ln_2(x))
        return x, new_kv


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
    ) -> None:
        super().__init__()
        self.vocab_size = vocab_size
        self.block_size = block_size
        self.n_embd = n_embd

        self.tok_embeddings = nn.Embedding(vocab_size, n_embd)
        self.rope = RotaryPositionalEmbedding(head_dim, max_seq_len=2048, theta=rope_theta)

        self.layers = nn.ModuleList([
            TransformerBlock(n_embd, n_head, n_kv_head, head_dim, n_hidden)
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
        x = self.tok_embeddings(idx)
        cos, sin = self.rope(x, T, start_pos=start_pos)

        new_kv_caches = [] if use_cache else None
        for i, layer in enumerate(self.layers):
            layer_cache = kv_caches[i] if kv_caches is not None else None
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
        top_k: int = 40,
        eos_token_id: int | None = 3,
        stop_token_ids: list[int] | None = None,
        use_cache: bool = True,
    ) -> torch.Tensor:
        """Autoregressively generates token IDs with KV-caching; stops early on EOS / stop ids."""
        stops = set(int(x) for x in (stop_token_ids or []))
        if eos_token_id is not None:
            stops.add(int(eos_token_id))

        if not use_cache:
            for _ in range(max_new_tokens):
                idx_cond = idx if idx.size(1) <= self.block_size else idx[:, -self.block_size :]
                logits, _ = self(idx_cond)
                logits = logits[:, -1, :] / max(temperature, 1e-5)
                if top_k is not None and top_k > 0:
                    v, _ = torch.topk(logits, min(top_k, logits.size(-1)))
                    logits[logits < v[:, [-1]]] = -float("Inf")
                probs = F.softmax(logits, dim=-1)
                idx_next = torch.multinomial(probs, num_samples=1)
                idx = torch.cat((idx, idx_next), dim=1)
                if stops and int(idx_next.item()) in stops:
                    break
            return idx

        # Fast KV-cached generation
        B, prompt_len = idx.shape
        # 1. Prefill step
        logits, _, kv_caches = self(idx, use_cache=True, start_pos=0)
        last_logits = logits[:, -1, :] / max(temperature, 1e-5)

        if top_k is not None and top_k > 0:
            v, _ = torch.topk(last_logits, min(top_k, last_logits.size(-1)))
            last_logits[last_logits < v[:, [-1]]] = -float("Inf")

        probs = F.softmax(last_logits, dim=-1)
        curr_token = torch.multinomial(probs, num_samples=1)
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
            last_logits = logits[:, -1, :] / max(temperature, 1e-5)

            if top_k is not None and top_k > 0:
                v, _ = torch.topk(last_logits, min(top_k, last_logits.size(-1)))
                last_logits[last_logits < v[:, [-1]]] = -float("Inf")

            probs = F.softmax(last_logits, dim=-1)
            curr_token = torch.multinomial(probs, num_samples=1)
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


def build_18M_pro_model(vocab_size: int | None = None) -> MiniLMPro:
    """Instantiates MiniLMPro according to config_v3_18M_pro.json.

    Default vocab_size is always 8192 (config). Do not infer from partial
    vocab.json files — that breaks checkpoint load vs pretrain.
    """
    if vocab_size is None:
        cfg_path = Path(__file__).resolve().parent.parent.parent / "configs" / "config_v3_18M_pro.json"
        vocab_size = 8192
        if cfg_path.exists():
            try:
                hp = json.loads(cfg_path.read_text(encoding="utf-8")).get("hyperparameters") or {}
                vocab_size = int(hp.get("vocab_size") or 8192)
            except Exception:
                vocab_size = 8192

    return MiniLMPro(
        vocab_size=int(vocab_size),
        n_embd=320,
        n_layer=12,
        n_head=8,
        n_kv_head=4,
        head_dim=40,
        n_hidden=864,
        block_size=1024,
        rope_theta=50000.0,
    )


if __name__ == "__main__":
    model = build_18M_pro_model()
    params = model.get_num_params()
    print(f"MiniLMPro (18M Pro) initialized!")
    print(f"Total Parameters: {params:,} ({round(params/1e6, 2)}M)")
    x = torch.randint(0, 8192, (2, 1024))
    logits, loss = model(x, targets=x)
    print(f"Forward Pass OK! Logits shape: {logits.shape}, Loss: {loss.item():.4f}")
