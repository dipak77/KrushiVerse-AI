"""Supervised Fine-Tuning (SFT) for KrushiVerseAI 18M Pro.

Fine-tunes pretrained MiniLMPro on instruct CoT JSONL with VRAM safety.
Prefer full synth_records.jsonl when synth_pro_30k is a tiny sample.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import random
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import torch
from torch.utils.data import DataLoader, Dataset

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.health_monitor import HealthMonitor
from factory.risk_manager import RiskManager
from factory.state import atomic_write_json, utc_now
from core.models.v3_18M_pro import _arch_fingerprint, build_18M_pro_model

PRETRAIN_CKPT_DIR = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro"
SFT_CKPT_DIR = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft"
GOLD_SFT = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct.jsonl"
SYNTH_FULL = REPO_ROOT / "data" / "lake" / "training" / "synth_records.jsonl"
STANDARD = REPO_ROOT / "data" / "lake" / "training" / "standard_records.jsonl"
LOG_DIR = REPO_ROOT / "factory" / "logs"
DEFAULT_CONFIG = REPO_ROOT / "configs" / "config_v3_18M_pro.json"
SP_MODEL = REPO_ROOT / "core" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model"
SP_MODEL_ALT = REPO_ROOT / "artifacts" / "tok_8k_unigram.model"

SFT_CKPT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("SFT18MPro")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _fh = logging.FileHandler(LOG_DIR / "sft_18M_pro.log", encoding="utf-8")
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_fh)
    _sh = logging.StreamHandler(sys.stdout)
    _sh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_sh)

_WORD = re.compile(r"[\w\u0900-\u097F]+|[^\s\w]", re.UNICODE)


def _atomic_torch_save(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{path.name}.{os.getpid()}.tmp"
    try:
        torch.save(payload, temporary)
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _resolve_sft_jsonl(prefer: str | Path | None = None) -> Path:
    """Prefer explicit path, then Phase B gold, then gapmix, then gold SFT, then raw lake."""
    if prefer is not None:
        p = Path(prefer)
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"Explicit SFT dataset does not exist: {p}")
        return p
    # Phase C super-quality (flagship) preferred over Phase B
    phase_c = REPO_ROOT / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_c_super.jsonl"
    if phase_c.exists() and phase_c.stat().st_size > 1000:
        return phase_c
    # Phase B: 90% agri / 10% brand, no synthetic live weather
    phase_b = REPO_ROOT / "data" / "lake" / "gold" / "phase_b" / "sft_instruct_phase_b.jsonl"
    if phase_b.exists() and phase_b.stat().st_size > 1000:
        return phase_b
    gapmix = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"
    if gapmix.exists() and gapmix.stat().st_size > 1000:
        return gapmix
    if GOLD_SFT.exists() and GOLD_SFT.stat().st_size > 1000:
        return GOLD_SFT
    for p in (SYNTH_FULL, STANDARD):
        if p.exists():
            return p
    return GOLD_SFT


def _pick_base_ckpt(*, prefer_sft: bool = True) -> Path | None:
    """Prefer existing SFT final for refresh; else pretrain latest."""
    sft_final = SFT_CKPT_DIR / "checkpoint_sft_final.pt"
    if prefer_sft and sft_final.exists():
        return sft_final
    latest = PRETRAIN_CKPT_DIR / "checkpoint_latest.pt"
    if latest.exists():
        return latest
    steps = sorted(
        PRETRAIN_CKPT_DIR.glob("checkpoint_step_*.pt"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return steps[0] if steps else None


class SFTDataset(Dataset):
    """Dataset for SFT Instruct CoT formatted records (SentencePiece when available)."""

    def __init__(self, jsonl_path: Path, block_size: int = 1024, max_records: int = 50000) -> None:
        self.block_size = block_size
        self.records: list[dict[str, Any]] = []
        self.sp = None
        self.tokenizer_source = "word-fallback"
        sp_candidates: list[Path] = []
        try:
            from core.tokenizer.canonical import CANONICAL_SP_MODEL

            sp_candidates.append(CANONICAL_SP_MODEL)
        except Exception:
            pass
        sp_candidates.append(SP_MODEL_ALT)
        for sp_path in sp_candidates:
            if sp_path.exists():
                try:
                    import sentencepiece as spm

                    self.sp = spm.SentencePieceProcessor(model_file=str(sp_path))
                    self.tokenizer_source = f"sentencepiece:{sp_path.name}"
                    logger.info("SFT using SentencePiece %s vocab=%s", sp_path, self.sp.vocab_size())
                    break
                except Exception as exc:
                    logger.warning("SP load failed %s: %s", sp_path, exc)
        self.bos_id = 2
        self.pad_id = 0
        self.unk_id = 1
        self.vocab: dict[str, int] = {}
        if self.sp is None:
            vocab_path = REPO_ROOT / "mini" / "tokenizer" / "v3-8k-pro" / "vocab.json"
            if vocab_path.exists():
                try:
                    self.vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
                except Exception:
                    self.vocab = {}
            self.bos_id = int(self.vocab.get("<bos>", self.vocab.get("<s>", 2)))
            self.pad_id = int(self.vocab.get("<pad>", 0))
            self.unk_id = int(self.vocab.get("<unk>", 1))

        if jsonl_path.exists():
            with jsonl_path.open(encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    question = rec.get("question") or rec.get("instruction") or rec.get("prompt")
                    answer = rec.get("answer") or rec.get("response") or rec.get("content_mr")
                    if str(question or "").strip() and str(answer or "").strip():
                        self.records.append(rec)
                    if len(self.records) >= max_records:
                        break

        if not self.records:
            raise ValueError(
                f"SFT dataset has no valid question/answer records: {jsonl_path}"
            )
        if len(self.records) < 200:
            logger.warning(
                "SFT corpus small (%s records from %s). Quality will be limited; expand synth before prod claim.",
                len(self.records),
                jsonl_path,
            )
        else:
            logger.info("SFT loaded %s records from %s", len(self.records), jsonl_path)

    def __len__(self) -> int:
        return len(self.records)

    def _encode(self, text: str, *, add_bos: bool = True) -> list[int]:
        if self.sp is not None:
            ids = list(self.sp.encode(text or "", out_type=int))
            # Clamp to model vocab 8192 if SP is smaller
            ids = [min(i, 8191) for i in ids]
            return ([self.bos_id] if add_bos else []) + ids
        words = _WORD.findall(text)
        ids = [self.vocab.get(w.lower(), self.vocab.get(w, self.unk_id)) for w in words]
        return ([self.bos_id] if add_bos else []) + ids

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        rec = self.records[idx % len(self.records)]
        q = rec.get("question") or rec.get("instruction") or rec.get("prompt") or ""
        ans = rec.get("answer") or rec.get("response") or rec.get("content_mr") or ""
        prompt = f"<|user|>\n{q}\n<|assistant|>\n"
        completion = f"<answer>\n{ans}\n</answer>"
        prompt_ids = self._encode(prompt)
        completion_ids = self._encode(completion, add_bos=False)

        # Keep enough prompt context while ensuring the supervised answer is
        # never truncated away. Hidden chain-of-thought fields are not trained.
        completion_ids = completion_ids[: max(8, (self.block_size * 2) // 3)]
        prompt_budget = max(2, self.block_size - len(completion_ids))
        if len(prompt_ids) > prompt_budget:
            prompt_ids = [self.bos_id] + prompt_ids[-(prompt_budget - 1) :]
        token_ids = prompt_ids + completion_ids
        if len(token_ids) < self.block_size:
            token_ids = token_ids + [self.pad_id] * (self.block_size - len(token_ids))
        x = torch.tensor(token_ids[: self.block_size - 1], dtype=torch.long)
        y = torch.tensor(token_ids[1 : self.block_size], dtype=torch.long)
        y = y.clone()
        # A label predicts token_ids[i + 1]. The first completion token is at
        # len(prompt_ids), so every earlier target belongs to the user prompt.
        y[: max(0, len(prompt_ids) - 1)] = -100
        y[y == self.pad_id] = -100
        return x, y


class SFTTrainer18MPro:
    """SFT Engine for 18M Pro Model."""

    def __init__(
        self,
        target_vram_mb: float = 3600.0,
        config_path: str | Path | None = None,
        *,
        prefer_sft_base: bool = True,
        lr: float | None = None,
    ) -> None:
        self.target_vram_mb = target_vram_mb
        self.config_path = Path(config_path or DEFAULT_CONFIG)
        self.health_monitor = HealthMonitor(target_vram_budget_mb=int(target_vram_mb))
        self.risk_manager = RiskManager(max_vram_mb=int(target_vram_mb))

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        # Force 8192 to match pretrain checkpoints / config_v3_18M_pro
        self.model = build_18M_pro_model(vocab_size=8192).to(self.device)
        self.arch_hash = _arch_fingerprint(self.model)

        base_ckpt = _pick_base_ckpt(prefer_sft=prefer_sft_base)
        if base_ckpt is not None:
            try:
                state = torch.load(base_ckpt, map_location=self.device, weights_only=True)
                sd = state.get("model_state_dict", state)
                base_arch = state.get("arch_hash")
                if base_arch and base_arch != self.arch_hash:
                    raise ValueError(
                        f"Base checkpoint {base_ckpt.name} arch_hash {base_arch} "
                        f"!= expected {self.arch_hash} (architecture drift; stop SFT)"
                    )
                missing, unexpected = self.model.load_state_dict(sd, strict=False)
                if missing or unexpected:
                    raise RuntimeError(
                        f"Base checkpoint {base_ckpt.name} has {len(missing)} missing / "
                        f"{len(unexpected)} unexpected tensors (architecture mismatch)"
                    )
                # F01: tokenizer lineage — a checkpoint trained under a different
                # vocabulary silently corrupts embedding rows. Mismatch fails
                # loudly; legacy checkpoints without a digest are flagged for
                # audit instead of being trusted.
                from core.tokenizer.canonical import assert_tokenizer_compatible, tokenizer_digest

                ckpt_tok_digest = state.get("tokenizer_digest")
                try:
                    verified_digest = assert_tokenizer_compatible(
                        ckpt_tok_digest, context=f"base checkpoint {base_ckpt.name}"
                    )
                except Exception:
                    raise
                if ckpt_tok_digest is None:
                    logger.warning(
                        "Base checkpoint %s carries no tokenizer_digest (legacy weights): "
                        "tokenizer lineage UNAUDITED — verify training tokenizer before release. "
                        "Current artifact digest: %s",
                        base_ckpt.name, verified_digest,
                    )
                    self.tokenizer_lineage = "unaudited_legacy"
                else:
                    logger.info("Base checkpoint tokenizer digest verified: %s", verified_digest)
                    self.tokenizer_lineage = "verified"
                logger.info(
                    "Loaded base weights from %s (step=%s) arch=%s",
                    base_ckpt,
                    state.get("step"),
                    self.arch_hash,
                )
            except Exception as e:
                logger.error("Could not load base checkpoint: %s", e)
                raise
        else:
            raise FileNotFoundError(f"No base checkpoint under {PRETRAIN_CKPT_DIR} or {SFT_CKPT_DIR}")

        # Gap-fill refresh uses lower LR than first SFT
        if lr is not None:
            use_lr = float(lr)
        else:
            use_lr = 1e-4
            if self.config_path.exists():
                try:
                    raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                    pt_lr = float(((raw.get("training") or {}).get("pretrain") or {}).get("lr") or 3e-4)
                    use_lr = pt_lr * 0.35
                except Exception:
                    pass
        try:
            from core.tokenizer.canonical import tokenizer_digest

            self.tokenizer_digest: str | None = tokenizer_digest()
        except Exception:
            self.tokenizer_digest = None
        if not hasattr(self, "tokenizer_lineage"):
            self.tokenizer_lineage = "verified" if self.tokenizer_digest else "unknown"

        self.optimizer = torch.optim.AdamW(self.model.parameters(), lr=use_lr, weight_decay=0.01)
        self.scaler = torch.amp.GradScaler("cuda", enabled=self.device.type == "cuda")

    def _eval_val_loss(self, val_dataset: SFTDataset, max_batches: int = 25) -> float:
        """Mean eval loss over a bounded slice of the validation set (no grad)."""
        self.model.eval()
        loader = DataLoader(val_dataset, batch_size=2, shuffle=False, num_workers=0, drop_last=False)
        total, n = 0.0, 0
        with torch.no_grad():
            for i, (x, y) in enumerate(loader):
                if i >= max_batches:
                    break
                x = x.to(self.device)
                y = y.to(self.device)
                with torch.amp.autocast("cuda", enabled=self.device.type == "cuda", dtype=torch.float16):
                    _, loss = self.model(x, targets=y)
                v = float(loss.item())
                if math.isfinite(v):
                    total += v
                    n += 1
        self.model.train()
        return total / max(1, n)

    def run_sft_training(
        self,
        total_steps: int = 9000,
        batch_size: int = 4,
        data_path: str | Path | None = None,
        *,
        ckpt_dir: Path | str | None = None,
        val_data_path: str | Path | None = None,
        val_every: int = 0,
        seed: int = 42,
    ) -> dict[str, Any]:
        """Runs SFT instruction tuning loop with VRAM budget monitoring.

        ckpt_dir overrides the shared SFT checkpoint dir so candidate/isolated
        runs never write production paths (F08). val_data_path enables a real
        validation loop with best-checkpoint selection; without it, "best" is
        honestly reported as last.
        """
        if total_steps <= 0:
            raise ValueError("total_steps must be greater than zero")
        if batch_size <= 0:
            raise ValueError("batch_size must be greater than zero")
        ckpt_dir = Path(ckpt_dir) if ckpt_dir else SFT_CKPT_DIR
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        jsonl = _resolve_sft_jsonl(prefer=data_path)
        logger.info("Starting SFT 18M Pro | steps=%s batch=%s data=%s ckpt_dir=%s", total_steps, batch_size, jsonl, ckpt_dir)

        dataset = SFTDataset(jsonl, block_size=1024)
        data_gen = torch.Generator().manual_seed(seed)

        def _make_loader(bs: int):
            return DataLoader(dataset, batch_size=bs, shuffle=True, num_workers=0, drop_last=False, generator=data_gen)

        # F17: effective batch is the invariant. Under VRAM pressure we halve
        # the micro-batch, DOUBLE accumulation, and REBUILD the loader — the
        # old code only changed the variable while the loader kept yielding
        # the original batch size (fake OOM mitigation).
        target_effective = batch_size
        micro_batch = batch_size
        accum_steps = 1
        dataloader = _make_loader(micro_batch)
        data_iter = iter(dataloader)

        val_dataset = SFTDataset(val_data_path, block_size=1024) if val_data_path else None
        if val_data_path and not len(val_dataset.records):
            raise ValueError(f"validation data empty: {val_data_path}")

        self.model.train()
        loss_history: list[dict[str, Any]] = []
        save_every = max(100, total_steps // 10)
        t0 = time.time()
        opt_steps = 0
        micro_steps = 0
        consec_nonfinite = 0
        best_val_loss: float | None = None
        best_ckpt_path: Path | None = None
        self.optimizer.zero_grad(set_to_none=True)

        for step in range(1, total_steps + 1):
            health = self.health_monitor.update_state()
            risk = self.risk_manager.evaluate_vram_risk(
                current_used_mb=float(health["gpu"]["vram_used_mb"]),
                est_task_mb=RiskManager.predict_vram_mb(batch_size=micro_batch, block_size=1024),
            )
            if risk["risk_level"] in {"HIGH", "CRITICAL"} and micro_batch > 1:
                # Halve micro-batch, double accumulation: effective batch stays
                # at target_effective AND the loader is rebuilt so allocation
                # actually drops (the old code only changed a variable).
                micro_batch = max(1, micro_batch // 2)
                accum_steps = max(1, target_effective // micro_batch)
                dataloader = _make_loader(micro_batch)
                data_iter = iter(dataloader)
                self.optimizer.zero_grad(set_to_none=True)
                logger.warning(
                    "VRAM pressure %s — micro-batch %s x accum %s (effective %s)",
                    risk["risk_level"], micro_batch, accum_steps, micro_batch * accum_steps,
                )

            try:
                x, y = next(data_iter)
            except StopIteration:
                data_iter = iter(dataloader)
                x, y = next(data_iter)
            micro_steps += 1

            x = x.to(self.device)
            y = y.to(self.device)

            with torch.amp.autocast("cuda", enabled=self.device.type == "cuda", dtype=torch.float16):
                _logits, loss = self.model(x, targets=y)

            scaled = loss / max(1, accum_steps)
            self.scaler.scale(scaled).backward()

            # Finite-loss guard: skip poisoned steps, abort on persistent NaN/Inf.
            loss_val = float(loss.item())
            if not math.isfinite(loss_val):
                consec_nonfinite += 1
                self.optimizer.zero_grad(set_to_none=True)
                logger.error("Non-finite loss at micro-step %s (%s in a row) — step skipped", micro_steps, consec_nonfinite)
                if consec_nonfinite >= 10:
                    raise RuntimeError(f"Training diverged: 10 consecutive non-finite losses (last micro-step {micro_steps})")
                continue
            consec_nonfinite = 0

            if micro_steps % max(1, accum_steps) != 0:
                continue  # accumulating gradients; no optimizer step yet
            opt_steps += 1
            self.scaler.unscale_(self.optimizer)
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            self.scaler.step(self.optimizer)
            self.scaler.update()
            self.optimizer.zero_grad(set_to_none=True)

            loss_history.append({"step": opt_steps, "micro_step": micro_steps, "loss": round(loss_val, 4), "vram_mb": health["gpu"]["vram_used_mb"], "micro_batch": micro_batch, "accum": accum_steps})

            if opt_steps % 20 == 0 or opt_steps == total_steps:
                tps = micro_steps * micro_batch * 1024 / max(time.time() - t0, 1e-6)
                logger.info(
                    "SFT Step %s/%s | loss=%.4f | VRAM=%sMB | ~%.0f tok/s",
                    opt_steps,
                    total_steps,
                    loss_val,
                    health["gpu"]["vram_used_mb"],
                    tps,
                )
                atomic_write_json(
                    ckpt_dir / "PROGRESS.json",
                    {
                        "step": opt_steps,
                        "micro_steps": micro_steps,
                        "steps": total_steps,
                        "pct": round(100.0 * opt_steps / max(1, total_steps), 2),
                        "train_loss": round(loss_val, 4),
                        "micro_batch": micro_batch,
                        "accum_steps": accum_steps,
                        "effective_batch": micro_batch * accum_steps,
                        "updated_at": utc_now(),
                    },
                )

            if opt_steps % save_every == 0 or opt_steps == total_steps:
                sft_ckpt_path = ckpt_dir / ("checkpoint_sft_final.pt" if opt_steps == total_steps else f"checkpoint_sft_step_{opt_steps}.pt")
                payload = {
                    "step": opt_steps,
                    "micro_steps": micro_steps,
                    "model_state_dict": self.model.state_dict(),
                    "optimizer_state_dict": self.optimizer.state_dict(),
                    "scaler_state_dict": self.scaler.state_dict(),
                    "torch_rng_state": torch.get_rng_state(),
                    "python_random_state": random.getstate(),
                    "data_gen_state": data_gen.get_state(),
                    "final_sft_loss": loss_val,
                    "data_path": str(jsonl),
                    "arch_hash": self.arch_hash,
                    "tokenizer_digest": getattr(self, "tokenizer_digest", None),
                    "tokenizer_lineage": getattr(self, "tokenizer_lineage", "unknown"),
                    "micro_batch": micro_batch,
                    "accum_steps": accum_steps,
                    "timestamp": utc_now(),
                }
                _atomic_torch_save(sft_ckpt_path, payload)
                logger.info("SFT checkpoint: %s", sft_ckpt_path)
                # Validation loop (when val data supplied): keep the best by
                # measured val loss instead of assuming last == best.
                if val_dataset is not None and len(val_dataset.records) > 0:
                    val_loss = self._eval_val_loss(val_dataset)
                    logger.info("SFT val_loss=%.4f at opt_step %s", val_loss, opt_steps)
                    if best_val_loss is None or val_loss < best_val_loss:
                        best_val_loss = val_loss
                        best_path = ckpt_dir / "checkpoint_sft_best.pt"
                        shutil.copy2(sft_ckpt_path, best_path)
                        best_ckpt_path = best_path
                try:
                    from factory.manifest import write_checkpoint_manifest

                    write_checkpoint_manifest(
                        sft_ckpt_path,
                        stage="sft",
                        config_path=DEFAULT_CONFIG,
                        metrics={"step": opt_steps, "micro_steps": micro_steps, "loss": loss_val, "total_steps": total_steps, "val_loss": best_val_loss},
                    )
                except Exception as exc:
                    logger.warning("SFT manifest skipped: %s", exc)
                try:
                    from factory.data_ops.checkpoint_gc import run_checkpoint_gc

                    run_checkpoint_gc(keep_recent=3, dry_run=False, include_pretrain=False, include_sft=True)
                except Exception as exc:
                    logger.warning("SFT checkpoint GC skipped: %s", exc)


        sft_ckpt_path = ckpt_dir / "checkpoint_sft_final.pt"
        summary = {
            "timestamp": utc_now(),
            "status": "COMPLETED",
            "sft_steps": total_steps,
            "optimizer_steps_completed": opt_steps,
            "micro_steps_completed": micro_steps,
            "final_sft_loss": loss_history[-1]["loss"] if loss_history else None,
            "best_val_loss": best_val_loss,
            "best_checkpoint_path": str(best_ckpt_path) if best_ckpt_path else None,
            "selection_basis": "validation_loss" if best_ckpt_path else "last_step_no_validation_data",
            "vram_budget_safe": health.get("vram_budget_safe", True),
            "sft_checkpoint_path": str(sft_ckpt_path),
            "data_path": str(jsonl),
            "n_records": len(dataset.records),
            "tokenizer_digest": getattr(self, "tokenizer_digest", None),
            "tokenizer_lineage": getattr(self, "tokenizer_lineage", "unknown"),
        }
        atomic_write_json(ckpt_dir / "sft_summary.json", summary)
        try:
            from factory.manifest import write_checkpoint_manifest

            write_checkpoint_manifest(
                sft_ckpt_path,
                stage="sft",
                config_path=DEFAULT_CONFIG,
                metrics={
                    "sft_steps": total_steps,
                    "final_sft_loss": summary.get("final_sft_loss"),
                    "n_records": summary.get("n_records"),
                },
            )
        except Exception as exc:
            logger.warning("Final SFT manifest skipped: %s", exc)
        return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="18M Pro SFT")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--steps", type=int, default=None)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--vram-budget-mb", type=float, default=3600.0)
    parser.add_argument("--data", default=None, help="JSONL path (default: gold/gapmix)")
    parser.add_argument("--lr", type=float, default=None)
    parser.add_argument("--from-pretrain", action="store_true", help="Load pretrain base instead of SFT final")
    parser.add_argument("--smoke", action="store_true", help="100-step smoke run")
    args = parser.parse_args(argv)

    trainer = SFTTrainer18MPro(
        target_vram_mb=args.vram_budget_mb,
        config_path=args.config,
        prefer_sft_base=not args.from_pretrain,
        lr=args.lr,
    )
    steps = 100 if args.smoke else (args.steps or 9000)
    summary = trainer.run_sft_training(total_steps=steps, batch_size=args.batch, data_path=args.data)
    print(json.dumps(summary, indent=2))
    return 0 if summary.get("status") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
