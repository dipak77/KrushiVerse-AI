"""CUDA-safe pretrainer for KrushiVerseAI 18M Pro (config-driven, production path).

Canonical config: configs/config_v3_18M_pro.json
- Reads steps / batch / grad_accum / lr / warmup / save_every / resume from config
- MiniLMPro (GQA) via mini.models.v3_18M_pro
- VRAM budget via HealthMonitor + RiskManager
- Atomic checkpoints, resume, gradient accumulation, grad clip
- Intermediate checkpoints named by actual step (not hardcoded 10000)
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

import torch
from torch.utils.data import DataLoader

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.health_monitor import HealthMonitor
from factory.risk_manager import RiskManager
from factory.state import atomic_write_json, utc_now
from core.models.corpus import AgriCorpusDataset, MmapBinDataset, prepare_pretrain_data
from core.models.v3_18M_pro import _arch_fingerprint, build_18M_pro_model

CHECKPOINT_DIR = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro"
DEFAULT_CONFIG = REPO_ROOT / "configs" / "config_v3_18M_pro.json"
LOG_DIR = REPO_ROOT / "factory" / "logs"
PROGRESS_PATH = CHECKPOINT_DIR / "PROGRESS.json"
LATEST_CKPT = CHECKPOINT_DIR / "checkpoint_latest.pt"

CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("Pretrain18MPro")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _fh = logging.FileHandler(LOG_DIR / "pretrain_18M_pro.log", encoding="utf-8")
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_fh)
    _sh = logging.StreamHandler(sys.stdout)
    _sh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_sh)


def load_pretrain_hparams(config_path: Path | str) -> dict[str, Any]:
    """Load architecture + pretrain hyperparams from config_v3_18M_pro.json."""
    path = Path(config_path)
    if not path.exists():
        alt = REPO_ROOT / "configs" / "config_v3_18M_pro.json"
        path = alt if alt.exists() else path
    raw: dict[str, Any] = {}
    if path.exists():
        raw = json.loads(path.read_text(encoding="utf-8"))

    hp = raw.get("hyperparameters") or {}
    tr = (raw.get("training") or {}).get("pretrain") or {}

    # Support both "lr" and "learning_rate", "batch" and "batch_size", "steps" and "max_steps"
    lr = float(tr.get("lr") or tr.get("learning_rate") or 3e-4)
    batch = int(tr.get("batch") or tr.get("batch_size") or 8)
    steps = int(tr.get("steps") or tr.get("max_steps") or 15000)
    grad_accum = int(tr.get("grad_accum") or 4)
    warmup = int(tr.get("warmup") or max(100, steps // 15))
    weight_decay = float(tr.get("weight_decay") or 0.01)
    block_size = int(hp.get("block_size") or tr.get("block_size") or 1024)
    vocab_size = int(hp.get("vocab_size") or 8192)
    seed = int(tr.get("seed") or 42)
    eval_every = int(tr.get("eval_every") or 500)
    save_every = int(tr.get("save_every") or 500)
    resume = bool(tr.get("resume", True))
    grad_ckpt = bool(tr.get("gradient_checkpointing", True))
    use_compile = bool(tr.get("torch_compile") or hp.get("use_torch_compile") or False)
    dtype = str(tr.get("dtype") or "fp16").lower()

    return {
        "config_path": str(path),
        "raw": raw,
        "lr": lr,
        "batch": batch,
        "steps": steps,
        "grad_accum": grad_accum,
        "warmup": warmup,
        "weight_decay": weight_decay,
        "block_size": block_size,
        "vocab_size": vocab_size,
        "seed": seed,
        "eval_every": eval_every,
        "save_every": save_every,
        "resume": resume,
        "gradient_checkpointing": grad_ckpt,
        "torch_compile": use_compile and os.name != "nt",  # Triton rarely available on Windows
        "dtype": dtype,
        "vram_budget_mb": 3600.0,
    }


def _atomic_torch_save(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    torch.save(obj, tmp)
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except (PermissionError, OSError):
            time.sleep(0.05 * (attempt + 1))
    try:
        if tmp.exists():
            tmp.unlink()
    except Exception:
        pass
    raise OSError(f"Could not atomically replace checkpoint after retries: {path}")


class Pretrainer18MPro:
    """Pretrains 18M Pro Transformer with CUDA safety and VRAM budget controls."""

    def __init__(
        self,
        config_path: str | Path | None = None,
        target_vram_mb: float = 3600.0,
        progress_cb: Callable[..., None] | None = None,
        ckpt_dir: str | Path | None = None,
    ) -> None:
        self.config_path = Path(config_path or DEFAULT_CONFIG)
        self.hparams = load_pretrain_hparams(self.config_path)
        self.ckpt_dir = Path(ckpt_dir) if ckpt_dir else CHECKPOINT_DIR
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)
        self.progress_path = self.ckpt_dir / "PROGRESS.json"
        self.latest_ckpt = self.ckpt_dir / "checkpoint_latest.pt"
        # Prefer explicit target; fall back to config estimate (~3.6GB)
        self.target_vram_mb = target_vram_mb or float(self.hparams.get("vram_budget_mb") or 3600.0)
        self.health_monitor = HealthMonitor(target_vram_budget_mb=int(self.target_vram_mb))
        self.risk_manager = RiskManager(max_vram_mb=int(self.target_vram_mb))
        self.progress_cb = progress_cb

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = build_18M_pro_model(vocab_size=int(self.hparams["vocab_size"]), gradient_checkpointing=bool(self.hparams.get("gradient_checkpointing"))).to(self.device)
        self.arch_hash = _arch_fingerprint(self.model)

        # Soft gradient checkpointing via activation recompute if available
        if self.hparams.get("gradient_checkpointing"):
            try:
                for layer in self.model.layers:
                    layer._use_checkpoint = True  # type: ignore[attr-defined]
            except Exception:
                pass

        self.lr_max = float(self.hparams["lr"])
        self.lr_min = self.lr_max * 0.1
        self.warmup_steps = int(self.hparams["warmup"])
        self.weight_decay = float(self.hparams["weight_decay"])

        try:
            self.optimizer = torch.optim.AdamW(
                self.model.parameters(),
                lr=self.lr_max,
                betas=(0.9, 0.95),
                weight_decay=self.weight_decay,
                fused=self.device.type == "cuda",
            )
        except TypeError:
            self.optimizer = torch.optim.AdamW(
                self.model.parameters(),
                lr=self.lr_max,
                betas=(0.9, 0.95),
                weight_decay=self.weight_decay,
            )

        self.scaler = torch.amp.GradScaler("cuda", enabled=self.device.type == "cuda")
        self._compiled = False

    def get_lr(self, step: int, total_steps: int) -> float:
        """Cosine annealing with linear warmup (1-indexed step)."""
        if step < self.warmup_steps:
            return self.lr_max * (step + 1) / float(max(1, self.warmup_steps))
        if step >= total_steps:
            return self.lr_min
        decay_ratio = (step - self.warmup_steps) / float(max(1, total_steps - self.warmup_steps))
        coeff = 0.5 * (1.0 + math.cos(math.pi * decay_ratio))
        return self.lr_min + coeff * (self.lr_max - self.lr_min)

    def _write_progress(
        self,
        step: int,
        total_steps: int,
        loss: float,
        lr: float,
        vram_mb: float,
        tokens_per_sec: float,
        eta_s: float,
    ) -> None:
        pct = round(100.0 * step / max(1, total_steps), 2)
        eta_h = int(eta_s // 3600)
        eta_m = int((eta_s % 3600) // 60)
        payload = {
            "task": "pretrain_15k_v3",
            "step": step,
            "steps": total_steps,
            "pct": pct,
            "train_loss": round(loss, 4),
            "lr": round(lr, 8),
            "vram_mb": vram_mb,
            "tokens_per_sec": round(tokens_per_sec, 1),
            "eta_human": f"{eta_h}h{eta_m:02d}m",
            "updated_at": utc_now(),
            "config_path": self.hparams["config_path"],
        }
        atomic_write_json(self.progress_path, payload)
        if self.progress_cb:
            try:
                self.progress_cb(step=step, loss=loss, tokens_sec=tokens_per_sec, eta=payload["eta_human"], pct=pct)
            except Exception:
                pass

    def _save_checkpoint(
        self,
        step: int,
        total_steps: int,
        loss: float,
        loss_history: list[dict[str, Any]],
        *,
        final: bool = False,
        write_step_file: bool = True,
        run_gc: bool = True,
    ) -> Path:
        payload = {
            "step": step,
            "total_steps": total_steps,
            "model_state_dict": self.model.state_dict(),
            "optimizer_state_dict": self.optimizer.state_dict(),
            "scaler_state_dict": self.scaler.state_dict() if self.scaler is not None else None,
            "loss": loss,
            "hparams": {k: v for k, v in self.hparams.items() if k != "raw"},
            "config_path": self.hparams["config_path"],
            "arch_hash": self.arch_hash,
            # F01: tokenizer identity bound at write time (R6: full digest).
            "tokenizer_digest": getattr(self, "tokenizer_digest", None),
            "tokenizer_type": getattr(self, "tokenizer_type", None),
            "tokenizer_lineage": getattr(self, "tokenizer_lineage", "unknown"),
            "timestamp": utc_now(),
        }
        # Always refresh latest (resume). Named step files only on milestones to save disk.
        out_path = self.latest_ckpt
        _atomic_torch_save(self.latest_ckpt, payload)
        if write_step_file or final:
            step_path = self.ckpt_dir / f"checkpoint_step_{step}.pt"
            _atomic_torch_save(step_path, payload)
            out_path = step_path
        # Canonical main mirror (replaces wasteful legacy checkpoint_step_10000.pt)
        if final or write_step_file or step == int(self.hparams["steps"]):
            _atomic_torch_save(self.ckpt_dir / "checkpoint_main.pt", payload)
        if final:
            _atomic_torch_save(self.ckpt_dir / "checkpoint_early_stop.pt", payload)
            slim_payload = {
                k: v for k, v in payload.items()
                if k not in ("optimizer_state_dict", "scaler_state_dict")
            }
            _atomic_torch_save(self.ckpt_dir / "checkpoint_model_only.pt", slim_payload)
        if self.config_path.exists():
            (self.ckpt_dir / "config.json").write_text(
                self.config_path.read_text(encoding="utf-8"), encoding="utf-8"
            )
        atomic_write_json(
            self.ckpt_dir / "loss_history.json",
            {
                "steps": step,
                "total_steps": total_steps,
                "final_loss": loss,
                "history": loss_history[-2000:],
            },
        )
        # MWF Phase 2: write checkpoint manifest (config/tokenizer fingerprints)
        if final or write_step_file:
            try:
                from factory.manifest import write_checkpoint_manifest

                write_checkpoint_manifest(
                    out_path,
                    stage="base",
                    version=None,
                    config_path=self.config_path,
                    metrics={"step": step, "loss": loss, "total_steps": total_steps},
                )
            except Exception as exc:
                logger.warning("Manifest write skipped: %s", exc)
        # Trim intermediates: main + last 3 step files only
        if run_gc and (write_step_file or final) and self.ckpt_dir == CHECKPOINT_DIR:
            try:
                from factory.data_ops.checkpoint_gc import run_checkpoint_gc

                gc_rep = run_checkpoint_gc(
                    keep_recent=3, dry_run=False, include_pretrain=True, include_sft=False
                )
                if gc_rep.get("freed_mb", 0) > 0:
                    logger.info("Checkpoint GC freed %.1f MB", gc_rep.get("freed_mb"))
            except Exception as exc:
                logger.warning("Checkpoint GC skipped: %s", exc)
        return out_path


    def _try_resume(self, total_steps: int) -> tuple[int, list[dict[str, Any]]]:
        if not self.hparams.get("resume"):
            return 0, []
        candidates = [self.latest_ckpt]
        # Prefer highest step checkpoint if latest missing
        step_ckpts = sorted(self.ckpt_dir.glob("checkpoint_step_*.pt"), key=lambda p: p.stat().st_mtime, reverse=True)
        candidates.extend(step_ckpts)
        resume_errors: list[str] = []
        for ckpt in candidates:
            if not ckpt.exists():
                continue
            try:
                state = torch.load(ckpt, map_location=self.device, weights_only=False)
                sd = state.get("model_state_dict") or state.get("state_dict") or state
                checkpoint_arch = state.get("arch_hash")
                if checkpoint_arch and checkpoint_arch != self.arch_hash:
                    raise RuntimeError(
                        f"arch_hash mismatch {checkpoint_arch} != {self.arch_hash}"
                    )
                # F01: resume continues the SAME token stream — a digest change
                # means the corpus pipeline changed under a live run.
                current_digest = getattr(self, "tokenizer_digest", None)
                resumed_digest = state.get("tokenizer_digest")
                resumed_lineage = str(state.get("tokenizer_lineage") or "unaudited_legacy")
                if current_digest and resumed_digest != current_digest:
                    raise RuntimeError(
                        f"tokenizer_digest mismatch on resume: checkpoint trained "
                        f"with {resumed_digest}, current corpus uses {current_digest}"
                    )
                if resumed_lineage != "verified":
                    raise RuntimeError(
                        f"tokenizer lineage on resume is unaudited ({resumed_lineage}); "
                        "audit historical weights before continuing pretraining"
                    )
                missing, unexpected = self.model.load_state_dict(sd, strict=False)
                if missing or unexpected:
                    raise RuntimeError(
                        f"checkpoint has {len(missing)} missing and "
                        f"{len(unexpected)} unexpected tensors"
                    )
                if state.get("optimizer_state_dict"):
                    try:
                        self.optimizer.load_state_dict(state["optimizer_state_dict"])
                    except Exception as exc:
                        logger.warning("Optimizer resume skipped: %s", exc)
                if state.get("scaler_state_dict") and self.scaler is not None:
                    try:
                        self.scaler.load_state_dict(state["scaler_state_dict"])
                    except Exception:
                        pass
                start = int(state.get("step") or 0)
                if start >= total_steps:
                    logger.info("Checkpoint already at/above target steps (%s).", start)
                    return start, []
                hist_path = self.ckpt_dir / "loss_history.json"
                history: list[dict[str, Any]] = []
                if hist_path.exists():
                    try:
                        history = list(json.loads(hist_path.read_text(encoding="utf-8")).get("history") or [])
                    except Exception:
                        history = []
                logger.info("Resumed from %s at step %s", ckpt.name, start)
                return start, history
            except Exception as exc:
                logger.warning("Failed to resume %s: %s", ckpt, exc)
                resume_errors.append(f"{ckpt.name}: {exc}")
        if resume_errors:
            raise RuntimeError(
                "Refusing to train from incompatible/corrupt resume checkpoints: "
                + "; ".join(resume_errors)
            )
        return 0, []

    def run_pretraining(
        self,
        total_steps: int | None = None,
        batch_size: int | None = None,
        grad_accum: int | None = None,
        seed: int | None = None,
        *,
        lr: float | None = None,
        eval_every: int | None = None,
        early_stop_train_loss: float | None = 0.35,
        early_stop_val_patience: int = 3,
        chunk_id: str | None = None,
        bin_dir: str | Path | None = None,
        lr_horizon_steps: int | None = None,
    ) -> dict[str, Any]:
        """Runs pretraining until total_steps (absolute), resume-aware, with val early-stop.

        total_steps is the **end step index** (e.g. resume@600 + chunk 3000 => total_steps=3600).
        """
        total_steps = int(total_steps if total_steps is not None else self.hparams["steps"])
        batch_size = int(batch_size if batch_size is not None else self.hparams["batch"])
        grad_accum = int(grad_accum if grad_accum is not None else self.hparams["grad_accum"])
        seed = int(seed if seed is not None else self.hparams["seed"])
        block_size = int(self.hparams["block_size"])
        save_every = int(self.hparams["save_every"])
        vocab_size = int(self.hparams["vocab_size"])
        eval_every = int(eval_every if eval_every is not None else self.hparams.get("eval_every") or 100)
        if lr is not None:
            self.lr_max = float(lr)
            self.lr_min = self.lr_max * 0.1

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
            torch.set_float32_matmul_precision("high")
            torch.backends.cudnn.benchmark = True
            # RTX 20-series speed: TF32-style matmul paths + cuDNN autotune
            try:
                torch.backends.cuda.matmul.allow_tf32 = True
                torch.backends.cudnn.allow_tf32 = True
            except Exception:
                pass
            try:
                torch.backends.cuda.enable_flash_sdp(True)
                torch.backends.cuda.enable_mem_efficient_sdp(True)
                torch.backends.cuda.enable_math_sdp(True)
            except Exception:
                pass

        logger.info(
            "Pretrain 18M Pro | device=%s steps=%s batch=%s accum=%s eff=%s lr=%s block=%s SPEED_OPT",
            self.device,
            total_steps,
            batch_size,
            grad_accum,
            batch_size * grad_accum,
            self.lr_max,
            block_size,
        )

        if bin_dir is not None:
            from core.tokenizer.canonical import assert_tokenizer_compatible, resolve_canonical_sp_model

            bp = Path(bin_dir)
            man_path = bp / "pack_manifest.json"
            if not man_path.exists():
                raise FileNotFoundError(f"pack_manifest.json missing in bin_dir: {bp}")
            man = json.loads(man_path.read_text(encoding="utf-8"))
            if int(man.get("block_size") or 0) != block_size:
                raise ValueError(f"bin_dir block_size {man.get('block_size')} != {block_size}")
            if int(man.get("vocab_size") or 0) > vocab_size:
                raise ValueError(f"bin_dir vocab_size {man.get('vocab_size')} > model {vocab_size}")
            canonical_sp = resolve_canonical_sp_model(strict=True)
            verified_dig = assert_tokenizer_compatible(
                man.get("tokenizer_digest"), actual_path=canonical_sp, context=f"bin_dir {bp}"
            )
            dataset = MmapBinDataset(bp / "train.bin", block_size=block_size)
            if not len(dataset):
                raise RuntimeError(f"Mmap train.bin empty in {bp}")
            val_bin_path = bp / "val.bin"
            val_ds = MmapBinDataset(val_bin_path, block_size=block_size) if val_bin_path.exists() and val_bin_path.stat().st_size >= block_size * 2 else None
            self.tokenizer_digest = verified_dig
            self.tokenizer_type = "sentencepiece"
            self.tokenizer_lineage = "verified"
            data_info = {
                "lines": man.get("n_docs"),
                "docs": man.get("n_docs"),
                "blocks": man.get("blocks"),
                "train_blocks": len(dataset),
                "val_blocks": len(val_ds) if val_ds else 0,
                "tokenizer_digest": verified_dig,
                "tokenizer_type": "sentencepiece",
            }
        else:
            data_info = prepare_pretrain_data(vocab_size=vocab_size, block_size=block_size, seed=seed)
            train_blocks = data_info["train"]
            if not train_blocks:
                raise RuntimeError("No pretrain blocks prepared — corpus empty or packing failed")
            self.tokenizer_digest = data_info.get("tokenizer_digest")
            self.tokenizer_type = data_info.get("tokenizer_type")
            if not self.tokenizer_digest or data_info.get("tokenizer_type") != "sentencepiece":
                raise RuntimeError("Pretraining requires a verified canonical SentencePiece tokenizer")
            self.tokenizer_lineage = "verified"
            dataset = AgriCorpusDataset(train_blocks, block_size=block_size)
            val_blocks = data_info.get("val") or []
            val_ds = AgriCorpusDataset(val_blocks, block_size=block_size) if val_blocks else None

        logger.info(
            "Corpus: lines=%s docs=%s blocks=%s train=%s val=%s",
            data_info.get("lines"),
            data_info.get("docs"),
            data_info.get("blocks"),
            data_info.get("train_blocks"),
            data_info.get("val_blocks"),
        )
        if int(data_info.get("train_blocks") or 0) < 500:
            logger.warning(
                "Only %s train blocks at block_size=%s — high overfitting risk. Expand corpus before claiming prod quality.",
                data_info.get("train_blocks"),
                block_size,
            )
        # pin_memory + persistent_workers=false; num_workers=0 is correct on Windows
        dataloader = DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=True,
            num_workers=0,
            pin_memory=self.device.type == "cuda",
            drop_last=True,
        )
        data_iter = iter(dataloader)
        val_loader = None
        if val_ds is not None and len(val_ds) > 0:
            val_loader = DataLoader(
                val_ds,
                batch_size=max(1, min(batch_size, 4)),
                shuffle=False,
                num_workers=0,
                pin_memory=self.device.type == "cuda",
            )

        start_step, loss_history = self._try_resume(total_steps)
        current_batch_size = batch_size
        if start_step >= total_steps:
            logger.info("Already at/above target steps %s (start=%s)", total_steps, start_step)
            return {
                "timestamp": utc_now(),
                "status": "ALREADY_COMPLETE",
                "total_steps": total_steps,
                "started_from_step": start_step,
                "final_loss": None,
                "chunk_id": chunk_id,
            }

        # torch.compile is slow/unstable on Windows without Triton — skip by default
        if self.hparams.get("torch_compile") and os.name != "nt" and hasattr(torch, "compile") and not self._compiled:
            try:
                self.model = torch.compile(self.model, mode="reduce-overhead")  # type: ignore[assignment]
                self._compiled = True
                logger.info("torch.compile enabled")
            except Exception as exc:
                logger.warning("torch.compile skipped: %s", exc)

        self.model.train()
        t0 = time.time()
        tokens_seen = 0
        last_ckpt_path = self.latest_ckpt if self.latest_ckpt.exists() else None
        # Health telemetry every N steps only (no auto batch-cut that stalls ETA)
        health = {"gpu": {"vram_used_mb": 0}, "vram_budget_safe": True}
        risk = {"risk_level": "LOW"}
        health_every = 50
        oom_strikes = 0
        best_val = float("inf")
        val_worse = 0
        stop_reason = "completed_chunk"

        def _eval_val() -> float | None:
            if not val_loader:
                return None
            self.model.eval()
            total_l = 0.0
            n = 0
            with torch.no_grad():
                for i, (vx, vy) in enumerate(val_loader):
                    if i >= 40:  # cap eval cost
                        break
                    vx = vx.to(self.device, non_blocking=True)
                    vy = vy.to(self.device, non_blocking=True)
                    with torch.amp.autocast("cuda", enabled=self.device.type == "cuda", dtype=torch.float16):
                        _, vloss = self.model(vx, targets=vy)
                    total_l += float(vloss.item())
                    n += 1
            self.model.train()
            return total_l / max(1, n)

        for step in range(start_step + 1, total_steps + 1):
            if step == start_step + 1 or step % health_every == 0:
                health = self.health_monitor.update_state()
                risk = self.risk_manager.evaluate_vram_risk(
                    current_used_mb=float(health["gpu"].get("vram_reserved_mb") or health["gpu"]["vram_used_mb"]),
                    est_task_mb=None,
                )
                # Do NOT auto-reduce batch on noisy CRITICAL telemetry — only on real OOM

            lr = self.get_lr(step, int(lr_horizon_steps or total_steps))
            for param_group in self.optimizer.param_groups:
                param_group["lr"] = lr

            self.optimizer.zero_grad(set_to_none=True)
            accum_loss_t = None
            step_tokens = 0

            try:
                for _micro in range(grad_accum):
                    try:
                        x, y = next(data_iter)
                    except StopIteration:
                        data_iter = iter(dataloader)
                        x, y = next(data_iter)

                    if x.size(0) > current_batch_size:
                        x = x[:current_batch_size]
                        y = y[:current_batch_size]
                    x = x.to(self.device, non_blocking=True)
                    y = y.to(self.device, non_blocking=True)

                    with torch.amp.autocast("cuda", enabled=self.device.type == "cuda", dtype=torch.float16):
                        _logits, loss = self.model(x, targets=y)
                        loss = loss / grad_accum

                    self.scaler.scale(loss).backward()
                    # Defer .item() to avoid CUDA sync on every micro-step
                    accum_loss_t = loss.detach() if accum_loss_t is None else (accum_loss_t + loss.detach())
                    step_tokens += int(x.numel())

                self.scaler.unscale_(self.optimizer)
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                self.scaler.step(self.optimizer)
                self.scaler.update()
                tokens_seen += step_tokens
                oom_strikes = 0
            except torch.cuda.OutOfMemoryError:
                oom_strikes += 1
                self.optimizer.zero_grad(set_to_none=True)
                self.scaler.update()
                torch.cuda.empty_cache()
                current_batch_size = max(2, current_batch_size // 2)
                logger.warning(
                    "CUDA OOM at step %s — micro-batch reduced to %s (strike %s)",
                    step,
                    current_batch_size,
                    oom_strikes,
                )
                if oom_strikes >= 5:
                    raise
                continue

            loss_val = float(accum_loss_t.item()) if accum_loss_t is not None else 0.0
            elapsed = max(time.time() - t0, 1e-6)
            steps_done = max(1, step - start_step)
            tokens_per_sec = tokens_seen / elapsed
            eta_s = (elapsed / steps_done) * max(0, total_steps - step)

            if step % 20 == 0 or step == total_steps or step == start_step + 1:
                loss_history.append(
                    {
                        "step": step,
                        "loss": round(loss_val, 4),
                        "lr": round(lr, 6),
                        "vram_mb": health["gpu"]["vram_used_mb"],
                        "batch": current_batch_size,
                    }
                )
                logger.info(
                    "Step %s/%s | loss=%.4f | lr=%.6f | VRAM=%sMB | %.0f tok/s | risk=%s | batch=%s",
                    step,
                    total_steps,
                    loss_val,
                    lr,
                    health["gpu"]["vram_used_mb"],
                    tokens_per_sec,
                    risk["risk_level"],
                    current_batch_size,
                )
                self._write_progress(
                    step, total_steps, loss_val, lr, float(health["gpu"]["vram_used_mb"]), tokens_per_sec, eta_s
                )

            # Val eval + early stop (memorization / val rise)
            if step % eval_every == 0 or step == total_steps:
                vloss = _eval_val()
                if vloss is not None:
                    logger.info("Val @ step %s | val_loss=%.4f | train_loss=%.4f", step, vloss, loss_val)
                    loss_history.append({"step": step, "val_loss": round(vloss, 4), "train_loss": round(loss_val, 4)})
                    if vloss + 1e-4 < best_val:
                        best_val = vloss
                        val_worse = 0
                        _atomic_torch_save(
                            self.ckpt_dir / "checkpoint_best.pt",
                            {
                                "step": step,
                                "total_steps": total_steps,
                                "model_state_dict": self.model.state_dict(),
                                "val_loss": round(vloss, 4),
                                "loss": loss_val,
                                "config_path": self.hparams["config_path"],
                                "arch_hash": self.arch_hash,
                                "tokenizer_digest": getattr(self, "tokenizer_digest", None),
                                "tokenizer_type": getattr(self, "tokenizer_type", None),
                                "tokenizer_lineage": getattr(self, "tokenizer_lineage", "unknown"),
                                "timestamp": utc_now(),
                            },
                        )
                    else:
                        val_worse += 1
                    if val_worse >= early_stop_val_patience and step > start_step + eval_every:
                        stop_reason = f"early_stop_val_patience_{early_stop_val_patience}"
                        logger.warning("Early stop: val loss not improving (%s)", stop_reason)
                        last_ckpt_path = self._save_checkpoint(step, total_steps, loss_val, loss_history, final=True)
                        break
                # Memorization / overfit guards (MWF Phase 2)
                # 1) Catastrophic early collapse: loss < 0.5 within first 100 session steps
                session_steps = step - start_step
                if session_steps <= 100 and session_steps >= 50 and loss_val < 0.5:
                    stop_reason = "abort_overfit_early_collapse"
                    logger.error(
                        "OVERFIT ABORT: train loss %.4f < 0.5 by session step %s "
                        "(likely data leakage / tiny corpus / wrong block_size)",
                        loss_val,
                        session_steps,
                    )
                    last_ckpt_path = self._save_checkpoint(step, total_steps, loss_val, loss_history, final=True)
                    break
                # 2) Memorization stop (small packs only).
                # Large unique packs still hit low CE on an 18M agri model because of
                # distribution overlap — use val patience there, not train_loss floor.
                train_blocks_n = int(data_info.get("train_blocks") or 0)
                thr = early_stop_train_loss
                if thr is not None and train_blocks_n >= 18_000:
                    thr = None  # val early-stop only
                if (
                    thr is not None
                    and loss_val < thr
                    and session_steps >= 200
                ):
                    stop_reason = f"early_stop_train_loss_lt_{thr}"
                    logger.warning(
                        "Early stop: train loss %.4f < %.4f after +%s steps (blocks=%s)",
                        loss_val,
                        thr,
                        session_steps,
                        train_blocks_n,
                    )
                    last_ckpt_path = self._save_checkpoint(step, total_steps, loss_val, loss_history, final=True)
                    break



            # Named milestone every save_every; lightweight latest-only refresh more often
            latest_every = max(50, min(100, save_every // 5))
            if step % save_every == 0 or step == total_steps:
                last_ckpt_path = self._save_checkpoint(
                    step,
                    total_steps,
                    loss_val,
                    loss_history,
                    final=(step == total_steps),
                    write_step_file=True,
                    run_gc=True,
                )
                logger.info("Checkpoint saved: %s", last_ckpt_path)
            elif step % latest_every == 0:
                last_ckpt_path = self._save_checkpoint(
                    step,
                    total_steps,
                    loss_val,
                    loss_history,
                    final=False,
                    write_step_file=False,  # only latest — avoids 186MB step spam
                    run_gc=False,
                )
                logger.info("Resume checkpoint refreshed: %s (step %s)", self.latest_ckpt.name, step)


        final_loss = loss_history[-1]["loss"] if loss_history and "loss" in loss_history[-1] else (
            loss_history[-1].get("train_loss") if loss_history else float("nan")
        )
        # recover last train loss if needed
        for h in reversed(loss_history):
            if "loss" in h:
                final_loss = h["loss"]
                break
        status = "COMPLETED" if stop_reason == "completed_chunk" else "EARLY_STOP"
        summary = {
            "timestamp": utc_now(),
            "status": status,
            "stop_reason": stop_reason,
            "total_steps": total_steps,
            "ended_step": int(locals().get("step") or total_steps),
            "started_from_step": start_step,
            "final_loss": final_loss,
            "best_val_loss": None if best_val == float("inf") else round(best_val, 4),
            "vram_budget_safe": bool(health.get("vram_budget_safe", True)),
            "checkpoint_path": str(last_ckpt_path or self.latest_ckpt),
            "best_checkpoint_path": str(self.ckpt_dir / "checkpoint_best.pt") if (self.ckpt_dir / "checkpoint_best.pt").exists() else None,
            "params": self.model.get_num_params(),
            "config_path": self.hparams["config_path"],
            "batch": batch_size,
            "grad_accum": grad_accum,
            "lr": self.lr_max,
            "train_blocks": data_info.get("train_blocks"),
            "val_blocks": data_info.get("val_blocks"),
            "chunk_id": chunk_id,
        }
        atomic_write_json(self.ckpt_dir / "pretrain_summary.json", summary)
        return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KrushiVerseAI 18M Pro config-driven pretrainer")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Path to config_v3_18M_pro.json")
    parser.add_argument("--steps", type=int, default=None, help="Absolute end step (e.g. 3600 for chunk ending at 3600)")
    parser.add_argument("--chunk-steps", type=int, default=None, help="Train +N steps from current resume (e.g. 3000)")
    parser.add_argument("--batch", type=int, default=None, help="Override micro-batch size")
    parser.add_argument("--grad-accum", type=int, default=None, help="Override gradient accumulation")
    parser.add_argument("--lr", type=float, default=None, help="Override max LR for this chunk")
    parser.add_argument("--eval-every", type=int, default=100)
    parser.add_argument("--no-early-stop", action="store_true")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--vram-budget-mb", type=float, default=3600.0)
    parser.add_argument("--chunk-id", default=None)
    parser.add_argument("--log-file", default=None, help="Chunk-specific log file path")
    parser.add_argument("--ckpt-dir", default=None, help="Override checkpoint directory")
    parser.add_argument("--bin-dir", default=None, help="Directory with prepacked train.bin / val.bin / pack_manifest.json")
    parser.add_argument("--lr-horizon", type=int, default=None, help="Planned total steps for cosine LR schedule across chunks")
    parser.add_argument("--smoke", action="store_true", help="Short smoke run (50 steps) for CI")
    args = parser.parse_args(argv)

    if args.log_file:
        lf_path = Path(args.log_file)
        lf_path.parent.mkdir(parents=True, exist_ok=True)
        chunk_fh = logging.FileHandler(lf_path, encoding="utf-8")
        chunk_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(chunk_fh)

    ckpt_dir = args.ckpt_dir
    if args.smoke and not ckpt_dir:
        ckpt_dir = str(REPO_ROOT / "factory" / "checkpoints" / "_smoke_v3_18M_pro")
    trainer = Pretrainer18MPro(config_path=args.config, target_vram_mb=args.vram_budget_mb, ckpt_dir=ckpt_dir)
    if args.smoke:
        trainer.hparams["resume"] = False
    # Resolve absolute end step
    if args.smoke:
        end_steps = 50
    elif args.chunk_steps is not None:
        import torch as _torch

        cur = 0
        if trainer.latest_ckpt.exists():
            try:
                cur = int(_torch.load(trainer.latest_ckpt, map_location="cpu", weights_only=False).get("step") or 0)
            except Exception:
                cur = 0
        end_steps = cur + int(args.chunk_steps)
        logger.info("Chunk train: resume@%s + %s => end@%s", cur, args.chunk_steps, end_steps)
    else:
        end_steps = args.steps

    summary = trainer.run_pretraining(
        total_steps=end_steps,
        batch_size=args.batch,
        grad_accum=args.grad_accum,
        seed=args.seed,
        lr=args.lr,
        eval_every=args.eval_every,
        early_stop_train_loss=None if args.no_early_stop else 0.35,
        early_stop_val_patience=3 if not args.no_early_stop else 10**9,
        chunk_id=args.chunk_id,
        bin_dir=args.bin_dir,
        lr_horizon_steps=args.lr_horizon,
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary.get("status") in ("COMPLETED", "ALREADY_COMPLETE", "EARLY_STOP") else 1


if __name__ == "__main__":
    raise SystemExit(main())
