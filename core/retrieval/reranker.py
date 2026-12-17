"""Compact Cross-Encoder Neural Sentence Reranker for KrushiVerse-AI (~2.1M params).

Jointly encodes `[CLS] query [SEP] candidate_sentence` with Segment-Type Embeddings
and 2 Transformer self-attention layers over the canonical 8,192 SentencePiece vocab.
Trains in ~1 minute inside <400 MB VRAM on RTX 2050 4 GB.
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
from core.retrieval.biencoder import _normalize_for_sp

logger = logging.getLogger("KrushiCrossReranker")

DEFAULT_RERANKER_CKPT = REPO_ROOT / "factory" / "checkpoints" / "retriever" / "krushi_reranker.pt"


class KrushiCrossReranker(nn.Module):
    """Joint [Query; Candidate] Cross-Attention Scorer."""

    def __init__(
        self,
        vocab_size: int = 8192,
        dim: int = 192,
        n_head: int = 4,
        max_len: int = 160,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.vocab_size = int(vocab_size)
        self.dim = int(dim)
        self.max_len = int(max_len)

        self.tok_emb = nn.Embedding(self.vocab_size, self.dim, padding_idx=0)
        self.pos_emb = nn.Embedding(self.max_len, self.dim)
        self.seg_emb = nn.Embedding(2, self.dim)  # 0 = query, 1 = candidate doc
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
        self.head = nn.Sequential(
            nn.Linear(self.dim, self.dim // 2),
            nn.GELU(),
            nn.Linear(self.dim // 2, 1),
        )

    def forward(self, input_ids: torch.Tensor, segment_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        bsz, seqlen = input_ids.shape
        pos = torch.arange(seqlen, device=input_ids.device).unsqueeze(0).expand(bsz, seqlen)
        x = self.tok_emb(input_ids) + self.pos_emb(pos) + self.seg_emb(segment_ids)
        pad_mask = attention_mask == 0
        x = self.encoder(x, src_key_padding_mask=pad_mask)
        x = self.norm(x)
        # BOS/token-0 representation (attends across both query and passage)
        return self.head(x[:, 0, :]).squeeze(-1)


def encode_pair(
    sp: object,
    query: str,
    passage: str,
    *,
    max_len: int = 160,
    vocab_size: int = 8192,
) -> tuple[list[int], list[int], list[int]]:
    vlim = vocab_size - 1
    q_ids = [min(int(t), vlim) for t in sp.encode(_normalize_for_sp(query), out_type=int)][:48]
    p_budget = max(16, max_len - len(q_ids) - 3)
    p_ids = [min(int(t), vlim) for t in sp.encode(_normalize_for_sp(passage), out_type=int)][:p_budget]

    # [BOS=2] + q_ids + [SEP/ANSWER=5] + p_ids + [EOS=3]
    ids = [2] + q_ids + [5] + p_ids + [3]
    segs = [0] * (1 + len(q_ids) + 1) + [1] * (len(p_ids) + 1)
    mask = [1] * len(ids)
    pad = max_len - len(ids)
    if pad > 0:
        ids.extend([0] * pad)
        segs.extend([1] * pad)
        mask.extend([0] * pad)
    return ids[:max_len], segs[:max_len], mask[:max_len]


class CrossRerankerRuntime:
    """Fast batched `(query, candidate_sentences) -> relevance probability` scorer."""

    def __init__(self, model: KrushiCrossReranker, sp: object, device: torch.device, max_len: int = 160) -> None:
        self.model = model.eval()
        self.sp = sp
        self.device = device
        self.max_len = int(max_len)

    def score_candidates(self, query: str, passages: Sequence[str], *, batch_size: int = 64) -> np.ndarray:
        if not passages:
            return np.zeros((0,), dtype=np.float32)
        all_scores: list[np.ndarray] = []
        with torch.no_grad():
            for i in range(0, len(passages), batch_size):
                chunk = passages[i : i + batch_size]
                b_ids, b_segs, b_masks = [], [], []
                for p in chunk:
                    ii, ss, mm = encode_pair(self.sp, query, str(p), max_len=self.max_len, vocab_size=self.model.vocab_size)
                    b_ids.append(ii)
                    b_segs.append(ss)
                    b_masks.append(mm)
                ti = torch.tensor(b_ids, dtype=torch.long, device=self.device)
                ts = torch.tensor(b_segs, dtype=torch.long, device=self.device)
                tm = torch.tensor(b_masks, dtype=torch.long, device=self.device)
                probs = torch.sigmoid(self.model(ti, ts, tm)).float().cpu().numpy()
                all_scores.append(probs.astype(np.float32))
        return np.concatenate(all_scores) if all_scores else np.zeros((0,), dtype=np.float32)


def load_cross_reranker(ckpt_path: Path | str | None = None, *, device: str | None = None) -> CrossRerankerRuntime | None:
    path = Path(ckpt_path) if ckpt_path else DEFAULT_RERANKER_CKPT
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
        model = KrushiCrossReranker(
            vocab_size=int(cfg.get("vocab_size", 8192)),
            dim=int(cfg.get("dim", 192)),
            n_head=int(cfg.get("n_head", 4)),
            max_len=int(cfg.get("max_len", 160)),
            dropout=0.0,
        ).to(dev)
        model.load_state_dict(state["model_state_dict"], strict=True)
        return CrossRerankerRuntime(model, sp, dev, max_len=int(cfg.get("max_len", 160)))
    except Exception as exc:
        logger.warning("Could not load KrushiCrossReranker %s: %s", path, exc)
        return None
