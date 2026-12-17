"""Fast Contrastive Cross-Encoder Sentence Reranker Trainer for RTX 2050 4 GB.

Trains `KrushiCrossReranker` (~2.1M params) on `(query, positive_passage)` and
`(query, hard_negative_passage)` triples derived strictly without holdout/bulk30 leak.
"""

from __future__ import annotations

import json
import logging
import random
import time
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

from core.retrieval.reranker import DEFAULT_RERANKER_CKPT, KrushiCrossReranker, encode_pair
from core.tokenizer.canonical import resolve_canonical_sp_model, tokenizer_digest
from factory.state import atomic_write_json, utc_now
from factory.train_retriever import collect_retrieval_pairs

logger = logging.getLogger("TrainReranker")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class RerankDataset(Dataset):
    def __init__(self, samples: list[tuple[str, str, float]], sp: object, max_len: int = 160) -> None:
        self.samples = samples
        self.sp = sp
        self.max_len = max_len

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int):
        q, d, y = self.samples[idx]
        ids, segs, mask = encode_pair(self.sp, q, d, max_len=self.max_len)
        return (
            torch.tensor(ids, dtype=torch.long),
            torch.tensor(segs, dtype=torch.long),
            torch.tensor(mask, dtype=torch.long),
            torch.tensor(float(y), dtype=torch.float32),
        )


def train_cross_reranker(
    *,
    epochs: int = 4,
    batch_size: int = 64,
    lr: float = 6e-4,
    max_len: int = 160,
    dim: int = 192,
    save_path: Path | str = DEFAULT_RERANKER_CKPT,
    seed: int = 42,
) -> dict[str, Any]:
    import sentencepiece as spm

    torch.manual_seed(seed)
    rng = random.Random(seed)
    sp_path = resolve_canonical_sp_model(strict=True)
    sp = spm.SentencePieceProcessor(model_file=str(sp_path))
    tok_digest = tokenizer_digest(sp_path)

    pos_pairs = collect_retrieval_pairs(seed=seed)
    docs_pool = [d for _, d in pos_pairs]
    all_samples: list[tuple[str, str, float]] = []
    for q, pos_d in pos_pairs:
        all_samples.append((q, pos_d, 1.0))
        # 2 hard negatives per positive: wrong passages from pool
        for _ in range(2):
            neg_d = rng.choice(docs_pool)
            if neg_d[:60] != pos_d[:60]:
                all_samples.append((q, neg_d, 0.0))

    rng.shuffle(all_samples)
    val_n = max(128, min(800, int(len(all_samples) * 0.08)))
    val_ds = RerankDataset(all_samples[:val_n], sp, max_len=max_len)
    tr_ds = RerankDataset(all_samples[val_n:], sp, max_len=max_len)
    tr_loader = DataLoader(tr_ds, batch_size=batch_size, shuffle=True, drop_last=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, drop_last=False, num_workers=0)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = KrushiCrossReranker(vocab_size=8192, dim=dim, n_head=4, max_len=max_len, dropout=0.1).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs * len(tr_loader)), eta_min=lr * 0.05)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    t0 = time.time()
    best_val = float("inf")
    best_acc = 0.0
    best_sd: dict[str, Any] | None = None

    for ep in range(1, epochs + 1):
        model.train()
        tr_l = 0.0
        steps = 0
        for ii, ss, mm, yy in tr_loader:
            ii, ss, mm, yy = ii.to(device), ss.to(device), mm.to(device), yy.to(device)
            opt.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda"), dtype=torch.float16):
                logits = model(ii, ss, mm)
                loss = F.binary_cross_entropy_with_logits(logits, yy)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            tr_l += float(loss.item())
            steps += 1

        model.eval()
        vl = 0.0
        corr = 0
        tot = 0
        with torch.no_grad():
            for ii, ss, mm, yy in val_loader:
                ii, ss, mm, yy = ii.to(device), ss.to(device), mm.to(device), yy.to(device)
                logits = model(ii, ss, mm)
                vl += float(F.binary_cross_entropy_with_logits(logits, yy).item()) * ii.size(0)
                preds = (torch.sigmoid(logits) >= 0.5).float()
                corr += int((preds == yy).sum().item())
                tot += ii.size(0)
        mv = vl / max(1, tot)
        acc = corr / max(1, tot)
        logger.info("Epoch %d/%d | train_bce=%.4f | val_bce=%.4f | val_acc=%.1f%%", ep, epochs, tr_l / max(1, steps), mv, acc * 100.0)
        if mv < best_val:
            best_val = mv
            best_acc = acc
            best_sd = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    out_path = Path(save_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.parent / f".{out_path.name}.tmp"
    torch.save({
        "model_state_dict": best_sd or {k: v.detach().cpu() for k, v in model.state_dict().items()},
        "config": {"vocab_size": 8192, "dim": dim, "n_head": 4, "max_len": max_len},
        "tokenizer_digest": tok_digest,
        "best_val_bce": round(best_val, 4),
        "val_acc": round(best_acc, 4),
        "timestamp": utc_now(),
    }, tmp)
    tmp.replace(out_path)

    rep = {
        "status": "COMPLETED",
        "checkpoint": str(out_path),
        "params": sum(p.numel() for p in model.parameters()),
        "train_samples": len(tr_ds),
        "val_samples": len(val_ds),
        "best_val_bce": round(best_val, 4),
        "val_acc_pct": round(best_acc * 100.0, 2),
        "duration_sec": round(time.time() - t0, 2),
        "vram_peak_mb": round(torch.cuda.max_memory_allocated() / 1024**2, 1) if device.type == "cuda" else 0.0,
    }
    atomic_write_json(out_path.parent / "RERANKER_REPORT.json", rep)
    logger.info("Saved KrushiCrossReranker -> %s", rep)
    return rep


if __name__ == "__main__":
    print(json.dumps(train_cross_reranker(), indent=2))
