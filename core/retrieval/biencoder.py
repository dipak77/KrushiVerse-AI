"""Compact Cross-Lingual Contrastive Bi-Encoder for KrushiVerse-AI (~2.1M params).

Encodes Marathi, Hindi, English, and Romanized agricultural queries and KB documents
into shared L2-normalized 192-d vectors using canonical SentencePiece (8,192 vocab).
Fits comfortably inside <400 MB VRAM on an RTX 2050 4 GB GPU and runs fast on CPU too.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Sequence

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from core.paths import REPO_ROOT

logger = logging.getLogger("KrushiBiEncoder")

DEFAULT_BIENCODER_CKPT = REPO_ROOT / "factory" / "checkpoints" / "retriever" / "krushi_biencoder.pt"


class KrushiBiEncoder(nn.Module):
    """Lightweight Transformer + Attention-Pooling Bi-Encoder (192-d L2 output)."""

    def __init__(
        self,
        vocab_size: int = 8192,
        dim: int = 192,
        n_head: int = 4,
        max_len: int = 128,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.vocab_size = int(vocab_size)
        self.dim = int(dim)
        self.max_len = int(max_len)

        self.tok_emb = nn.Embedding(self.vocab_size, self.dim, padding_idx=0)
        self.pos_emb = nn.Embedding(self.max_len, self.dim)
        enc_layer = nn.TransformerEncoderLayer(
            d_model=self.dim,
            nhead=n_head,
            dim_feedforward=self.dim * 2,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(enc_layer, num_layers=2)
        self.norm = nn.LayerNorm(self.dim)
        self.attn_pool = nn.Linear(self.dim, 1)
        self.proj = nn.Linear(self.dim, self.dim, bias=False)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        bsz, seqlen = input_ids.shape
        pos = torch.arange(seqlen, device=input_ids.device).unsqueeze(0).expand(bsz, seqlen)
        x = self.tok_emb(input_ids) + self.pos_emb(pos)
        pad_mask = attention_mask == 0
        x = self.encoder(x, src_key_padding_mask=pad_mask)
        x = self.norm(x)

        scores = self.attn_pool(x).squeeze(-1)
        scores = scores.masked_fill(pad_mask, -1e4)
        weights = F.softmax(scores, dim=-1).unsqueeze(-1)
        pooled = (x * weights).sum(dim=1)
        out = self.proj(pooled)
        return F.normalize(out, p=2, dim=-1)


def _normalize_for_sp(text: str) -> str:
    return (text or "").translate(str.maketrans("०१२३४५६७८९", "0123456789")).strip()


class BiEncoderRuntime:
    """Thread-friendly batch encoder wrapper over trained KrushiBiEncoder + SentencePiece."""

    def __init__(self, model: KrushiBiEncoder, sp: object, device: torch.device, max_len: int = 128) -> None:
        self.model = model.eval()
        self.sp = sp
        self.device = device
        self.max_len = int(max_len)
        self.dim = int(model.dim)

    def encode_texts(self, texts: Sequence[str], *, batch_size: int = 64) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        all_vecs: list[np.ndarray] = []
        vlim = self.model.vocab_size - 1
        with torch.no_grad():
            for i in range(0, len(texts), batch_size):
                chunk = texts[i : i + batch_size]
                batch_ids: list[list[int]] = []
                batch_mask: list[list[int]] = []
                for t in chunk:
                    ids = list(self.sp.encode(_normalize_for_sp(str(t)), out_type=int))[: self.max_len]
                    ids = [min(int(tok), vlim) for tok in ids] or [1]
                    pad = self.max_len - len(ids)
                    batch_ids.append(ids + [0] * pad)
                    batch_mask.append([1] * len(ids) + [0] * pad)
                t_ids = torch.tensor(batch_ids, dtype=torch.long, device=self.device)
                t_mask = torch.tensor(batch_mask, dtype=torch.long, device=self.device)
                vecs = self.model(t_ids, t_mask).float().cpu().numpy()
                all_vecs.append(vecs.astype(np.float32))
        return np.vstack(all_vecs) if all_vecs else np.zeros((0, self.dim), dtype=np.float32)


def load_biencoder(ckpt_path: Path | str | None = None, *, device: str | None = None) -> BiEncoderRuntime | None:
    """Load trained KrushiBiEncoder checkpoint + canonical SentencePiece, or return None."""
    path = Path(ckpt_path) if ckpt_path else DEFAULT_BIENCODER_CKPT
    if not path.exists():
        return None
    try:
        import sentencepiece as spm
        from core.tokenizer.canonical import resolve_canonical_sp_model

        sp_path = resolve_canonical_sp_model(strict=False)
        if sp_path is None or not sp_path.exists():
            return None
        sp = spm.SentencePieceProcessor(model_file=str(sp_path))

        dev = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        state = torch.load(path, map_location=dev, weights_only=True)
        cfg = state.get("config") or {}
        model = KrushiBiEncoder(
            vocab_size=int(cfg.get("vocab_size", 8192)),
            dim=int(cfg.get("dim", 192)),
            n_head=int(cfg.get("n_head", 4)),
            max_len=int(cfg.get("max_len", 128)),
            dropout=0.0,
        ).to(dev)
        model.load_state_dict(state["model_state_dict"], strict=True)
        return BiEncoderRuntime(model, sp, dev, max_len=int(cfg.get("max_len", 128)))
    except Exception as exc:
        logger.warning("Could not load KrushiBiEncoder %s: %s", path, exc)
        return None
