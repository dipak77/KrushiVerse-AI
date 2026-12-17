"""Fast Contrastive PyTorch Bi-Encoder Trainer for KrushiVerse-AI Retriever (RTX 2050 4 GB).

Trains `KrushiBiEncoder` (~2.1M params, 192-d L2 output) using symmetric in-batch
InfoNCE contrastive loss over clean holdout-free `(query, passage)` pairs mined from
structured KB documents + Stage-2 RAG training data.
"""

from __future__ import annotations

import json
import logging
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

from core.paths import REPO_ROOT
from core.retrieval.biencoder import DEFAULT_BIENCODER_CKPT, KrushiBiEncoder, _normalize_for_sp
from core.tokenizer.canonical import resolve_canonical_sp_model, tokenizer_digest
from factory.learning.eval_holdout import is_eval_overlap, require_holdout
from factory.state import atomic_write_json, utc_now

logger = logging.getLogger("TrainRetriever")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def _load_bulk30_strings() -> set[str]:
    out: set[str] = set()
    p = REPO_ROOT / "factory" / "eval" / "queries" / "bulk_queries_30.json"
    if p.exists():
        try:
            for item in json.loads(p.read_text(encoding="utf-8")):
                if isinstance(item, dict) and item.get("query"):
                    out.add(_normalize_for_sp(str(item["query"])).lower())
        except Exception:
            pass
    return out


class ContrastivePairsDataset(Dataset):
    def __init__(self, pairs: list[tuple[str, str]], sp: object, max_len: int = 128, vocab_size: int = 8192) -> None:
        self.pairs = pairs
        self.sp = sp
        self.max_len = max_len
        self.vlim = vocab_size - 1

    def __len__(self) -> int:
        return len(self.pairs)

    def _enc(self, text: str) -> tuple[list[int], list[int]]:
        ids = list(self.sp.encode(_normalize_for_sp(text), out_type=int))[: self.max_len]
        ids = [min(int(i), self.vlim) for i in ids] or [1]
        pad = self.max_len - len(ids)
        return ids + [0] * pad, [1] * len(ids) + [0] * pad

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        q, d = self.pairs[idx]
        qi, qm = self._enc(q)
        di, dm = self._enc(d)
        return (
            torch.tensor(qi, dtype=torch.long),
            torch.tensor(qm, dtype=torch.long),
            torch.tensor(di, dtype=torch.long),
            torch.tensor(dm, dtype=torch.long),
        )


def collect_retrieval_pairs(*, seed: int = 42) -> list[tuple[str, str]]:
    """Build diverse EN/MR/HI contrastive retrieval pairs without eval holdout leakage."""
    holdout = require_holdout()
    bulk30 = _load_bulk30_strings()
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def _add(q: str, d: str) -> None:
        q_c = _normalize_for_sp(q)
        d_c = _normalize_for_sp(d)
        if len(q_c) < 6 or len(d_c) < 25:
            return
        if q_c.lower() in bulk30 or is_eval_overlap(q_c, d_c, holdout=holdout):
            return
        key = (q_c.lower(), d_c[:120].lower())
        if key not in seen:
            seen.add(key)
            pairs.append((q_c, d_c[:480]))

    # 1. Stage-2 RAG clean records
    rag_jsonl = REPO_ROOT / "data" / "lake" / "gold_v3" / "sft_stage2_rag.jsonl"
    if rag_jsonl.exists():
        with rag_jsonl.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                _add(str(rec.get("question") or ""), str(rec.get("context") or ""))

    # 2. Structured KnowledgeBaseLoader documents -> natural multi-angle retrieval queries
    from products.farmer.knowledge.dataset_loader import KnowledgeBaseLoader

    docs = KnowledgeBaseLoader().get_all_documents()
    for doc in docs:
        title = str(doc.get("title") or "").strip()
        content = str(doc.get("content") or "").strip()
        crop = str(doc.get("crop") or "").strip()
        cat = str(doc.get("category") or "").strip()
        if not content or "stage checklist" in title.lower():
            continue
        full_doc = f"{title}. {content}"
        if title:
            _add(title, full_doc)
        if crop and cat:
            _add(f"{crop} {cat.lower()} management advisory", full_doc)
        meta = doc.get("metadata") or {}
        if isinstance(meta, dict):
            if meta.get("name_mr"):
                _add(f"{meta.get('crop_mr', crop)} {meta['name_mr']} उपाय आणि लक्षणे", full_doc)
            if meta.get("name_en"):
                _add(f"{meta.get('crop_en', crop)} {meta['name_en']} symptoms and control", full_doc)
            if meta.get("title_mr"):
                _add(str(meta["title_mr"]), full_doc)

    rng = random.Random(seed)
    rng.shuffle(pairs)
    return pairs


def train_biencoder(
    *,
    epochs: int = 8,
    batch_size: int = 64,
    lr: float = 8e-4,
    max_len: int = 128,
    dim: int = 192,
    save_path: Path | str = DEFAULT_BIENCODER_CKPT,
    seed: int = 42,
) -> dict[str, Any]:
    import sentencepiece as spm

    torch.manual_seed(seed)
    random.seed(seed)
    sp_path = resolve_canonical_sp_model(strict=True)
    sp = spm.SentencePieceProcessor(model_file=str(sp_path))
    tok_digest = tokenizer_digest(sp_path)

    pairs = collect_retrieval_pairs(seed=seed)
    if len(pairs) < 50:
        raise RuntimeError(f"Insufficient clean retrieval pairs: {len(pairs)}")

    val_n = max(64, min(400, int(len(pairs) * 0.08)))
    val_pairs = pairs[:val_n]
    train_pairs = pairs[val_n:]

    train_ds = ContrastivePairsDataset(train_pairs, sp, max_len=max_len)
    val_ds = ContrastivePairsDataset(val_pairs, sp, max_len=max_len)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, drop_last=False, num_workers=0)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = KrushiBiEncoder(vocab_size=8192, dim=dim, n_head=4, max_len=max_len, dropout=0.1).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = max(1, epochs * max(1, len(train_loader)))
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=total_steps, eta_min=lr * 0.05)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    t0 = time.time()
    best_val_loss = float("inf")
    best_recall1 = 0.0
    best_sd: dict[str, Any] | None = None
    logit_scale = math.log(15.0)

    for ep in range(1, epochs + 1):
        model.train()
        tr_loss = 0.0
        n_steps = 0
        for qi, qm, di, dm in train_loader:
            qi, qm, di, dm = qi.to(device), qm.to(device), di.to(device), dm.to(device)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                qv = model(qi, qm)
                dv = model(di, dm)
                scale = math.exp(logit_scale)
                sim = (qv @ dv.T) * scale
                labels = torch.arange(sim.size(0), device=device)
                loss = 0.5 * (F.cross_entropy(sim, labels) + F.cross_entropy(sim.T, labels))
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            tr_loss += float(loss.item())
            n_steps += 1

        model.eval()
        val_loss = 0.0
        hits = 0
        tot = 0
        with torch.no_grad():
            for qi, qm, di, dm in val_loader:
                qi, qm, di, dm = qi.to(device), qm.to(device), di.to(device), dm.to(device)
                qv = model(qi, qm)
                dv = model(di, dm)
                sim = (qv @ dv.T) * math.exp(logit_scale)
                labels = torch.arange(sim.size(0), device=device)
                val_loss += float(F.cross_entropy(sim, labels).item()) * sim.size(0)
                preds = sim.argmax(dim=-1)
                hits += int((preds == labels).sum().item())
                tot += sim.size(0)

        mean_val = val_loss / max(1, tot)
        r1 = hits / max(1, tot)
        logger.info(
            "Epoch %d/%d | train_loss=%.4f | val_loss=%.4f | inbatch_R@1=%.1f%%",
            ep, epochs, tr_loss / max(1, n_steps), mean_val, r1 * 100.0,
        )
        if mean_val < best_val_loss:
            best_val_loss = mean_val
            best_recall1 = r1
            best_sd = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    out_path = Path(save_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model_state_dict": best_sd or {k: v.detach().cpu() for k, v in model.state_dict().items()},
        "config": {"vocab_size": 8192, "dim": dim, "n_head": 4, "max_len": max_len},
        "tokenizer_digest": tok_digest,
        "best_val_loss": round(best_val_loss, 4),
        "val_inbatch_recall1": round(best_recall1, 4),
        "train_pairs": len(train_pairs),
        "val_pairs": len(val_pairs),
        "timestamp": utc_now(),
    }
    tmp = out_path.parent / f".{out_path.name}.tmp"
    torch.save(payload, tmp)
    tmp.replace(out_path)

    report = {
        "status": "COMPLETED",
        "checkpoint": str(out_path),
        "params": sum(p.numel() for p in model.parameters()),
        "train_pairs": len(train_pairs),
        "val_pairs": len(val_pairs),
        "best_val_loss": round(best_val_loss, 4),
        "val_inbatch_recall1_pct": round(best_recall1 * 100.0, 2),
        "duration_sec": round(time.time() - t0, 2),
        "vram_peak_mb": round(torch.cuda.max_memory_allocated() / 1024**2, 1) if device.type == "cuda" else 0.0,
    }
    atomic_write_json(out_path.parent / "RETRIEVER_REPORT.json", report)
    logger.info("Saved KrushiBiEncoder -> %s (%s)", out_path, report)
    return report


if __name__ == "__main__":
    print(json.dumps(train_biencoder(), indent=2))
