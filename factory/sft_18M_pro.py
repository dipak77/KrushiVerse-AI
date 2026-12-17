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
    """Prefer explicit path, then Phase C gold, then Phase B, then gold SFT, then raw lake.

    F16: the release-eval file (sft_instruct_gapmix.jsonl) is NEVER training
    data — it is not consulted here at all. Evaluation-only content entering
    SFT is a contamination defect, not a fallback.
    """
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
    """Dataset for SFT records under the canonical tokenizer contract.

    Production SFT never falls back to a word vocabulary: the checkpoint's
    embedding rows have meaning only under the exact SentencePiece model used
    in pretraining. ``require_canonical_sp=False`` exists solely for isolated
    fixture tests and exploratory non-production work.
    """

    def __init__(
        self,
        jsonl_path: Path,
        block_size: int = 1024,
        max_records: int = 50000,
        *,
        require_canonical_sp: bool = True,
        enforce_eval_holdout: bool = True,
        include_think: bool = False,
        stage: str = "instruct",
    ) -> None:
        self.block_size = block_size
        self.records: list[dict[str, Any]] = []
        self.sp = None
        self.tokenizer_source = "word-fallback-nonprod"
        self.tokenizer_digest: str | None = None
        self.tokenizer_lineage = "word_fallback_nonprod"
        try:
            from core.tokenizer.canonical import resolve_canonical_sp_model, tokenizer_digest
            import sentencepiece as spm

            sp_path = resolve_canonical_sp_model(strict=require_canonical_sp)
            if sp_path is not None:
                self.sp = spm.SentencePieceProcessor(model_file=str(sp_path))
                self.tokenizer_source = f"sentencepiece:{sp_path.name}"
                self.tokenizer_digest = tokenizer_digest(sp_path)
                self.tokenizer_lineage = "verified"
                logger.info("SFT using canonical SentencePiece %s vocab=%s", sp_path, self.sp.vocab_size())
        except Exception as exc:
            if require_canonical_sp:
                raise RuntimeError(
                    "SFT requires a loadable canonical SentencePiece tokenizer; "
                    "refusing word-tokenizer fallback"
                ) from exc
            logger.warning("Non-production SFT tokenizer fallback: %s", exc)
        self.bos_id = 2
        self.pad_id = 0
        self.unk_id = 1
        self.eos_id = 3
        self.include_think = bool(include_think)
        self.stage = str(stage or "instruct")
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
            self.eos_id = int(self.vocab.get("<eos>", self.vocab.get("</s>", 3)))

        jsonl_path = Path(jsonl_path)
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

        if enforce_eval_holdout:
            from factory.learning.eval_holdout import filter_eval_overlap, require_holdout

            protected = require_holdout()
            self.records, dropped = filter_eval_overlap(self.records, holdout=protected)
            if dropped:
                raise RuntimeError(
                    f"SFT input contains {len(dropped)} protected release-evaluation rows; "
                    "use a train-designated dataset"
                )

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
        ctx = rec.get("context") or rec.get("rag_context") or rec.get("excerpts") or ""
        think = rec.get("think") or rec.get("thought") or ""
        from core.inference.language_policy import grounded_prompt_ids, resolve_response_language

        try:
            lang = resolve_response_language(str(q), rec.get("language"))
        except Exception:
            lang = resolve_response_language(str(q), "auto")
        if (self.include_think or self.stage in ("reasoning", "cot")) and str(think).strip():
            completion = f"<think>\n{str(think).strip()}\n</think>\n<answer>\n{ans}\n</answer>"
        else:
            completion = f"<answer>\n{ans}\n</answer>"
        completion_ids = self._encode(completion, add_bos=False) + [self.eos_id]

        # Compute completion first, then build prompt within remaining budget so
        # instruction + Question are always preserved and only excess context is trimmed.
        max_comp = max(8, (self.block_size * 2) // 3)
        if len(completion_ids) > max_comp:
            completion_ids = completion_ids[: max_comp - 1] + [self.eos_id]
        prompt_budget = max(32, self.block_size - len(completion_ids))
        prompt_ids = grounded_prompt_ids(self._encode, str(q), lang, str(ctx).strip() if ctx else "", budget=prompt_budget)
        if len(prompt_ids) > prompt_budget:
            prompt_ids = prompt_ids[: prompt_budget - 1] + prompt_ids[-1:]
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
        allow_unaudited_legacy: bool = False,
        base_ckpt_path: str | Path | None = None,
    ) -> None:
        self.target_vram_mb = target_vram_mb
        self.config_path = Path(config_path or DEFAULT_CONFIG)
        self.health_monitor = HealthMonitor(target_vram_budget_mb=int(target_vram_mb))
        self.risk_manager = RiskManager(max_vram_mb=int(target_vram_mb))

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if self.device.type == "cuda":
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.benchmark = True
        # Force 8192 to match pretrain checkpoints / config_v3_18M_pro
        use_gc = False
        try:
            if self.config_path.exists():
                cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
                use_gc = bool(cfg.get("sft", {}).get("gradient_checkpointing", cfg.get("gradient_checkpointing", False)))
        except Exception:
            use_gc = False
        self.model = build_18M_pro_model(vocab_size=8192, gradient_checkpointing=use_gc).to(self.device)
        self.arch_hash = _arch_fingerprint(self.model)

        base_ckpt = Path(base_ckpt_path) if base_ckpt_path else _pick_base_ckpt(prefer_sft=prefer_sft_base)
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
                base_lineage = str(state.get("tokenizer_lineage") or "unaudited_legacy")
                if ckpt_tok_digest is None or base_lineage != "verified":
                    if not allow_unaudited_legacy:
                        raise RuntimeError(
                            f"Base checkpoint {base_ckpt.name} has unaudited tokenizer lineage "
                            f"({base_lineage}); run an explicit tokenizer-lineage audit before SFT"
                        )
                    logger.warning(
                        "Base checkpoint %s has unaudited tokenizer lineage (%s); "
                        "non-production override is active. Descendant checkpoints remain unaudited.",
                        base_ckpt.name,
                        base_lineage,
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
        from core.tokenizer.canonical import resolve_canonical_sp_model, tokenizer_digest

        canonical_path = resolve_canonical_sp_model(strict=True)
        self.tokenizer_digest: str | None = tokenizer_digest(canonical_path)
        if not self.tokenizer_digest:
            raise RuntimeError("Canonical tokenizer digest unavailable for SFT")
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
        if n == 0:
            raise RuntimeError("Validation produced no finite losses; refusing best-checkpoint selection")
        return total / n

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
        include_think: bool = False,
        stage: str = "instruct",
        grad_accum: int = 1,
        block_size: int = 1024,
        copy_loss_weight: float = 1.0,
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
        ckpt_dir = Path(ckpt_dir).resolve() if ckpt_dir else SFT_CKPT_DIR
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        jsonl = _resolve_sft_jsonl(prefer=data_path)
        logger.info("Starting SFT 18M Pro | steps=%s batch=%s data=%s ckpt_dir=%s", total_steps, batch_size, jsonl, ckpt_dir)

        eff_block = max(128, min(1024, int(block_size)))
        dataset = SFTDataset(
            jsonl,
            block_size=eff_block,
            require_canonical_sp=True,
            include_think=include_think,
            stage=stage,
        )
        if isinstance(dataset, SFTDataset):
            dataset_lineage = getattr(dataset, "tokenizer_lineage", "verified")
            dataset_digest = getattr(dataset, "tokenizer_digest", getattr(self, "tokenizer_digest", None))
            if dataset_lineage != "verified" or not dataset_digest:
                raise RuntimeError("SFT dataset tokenizer lineage is not verified")
            if dataset_digest != getattr(self, "tokenizer_digest", dataset_digest):
                raise RuntimeError(
                    "SFT tokenizer digest differs from the checkpoint contract: "
                    f"dataset={dataset_digest} checkpoint={getattr(self, 'tokenizer_digest', None)}"
                )
        data_gen = torch.Generator().manual_seed(seed)

        def _make_loader(bs: int):
            return DataLoader(dataset, batch_size=bs, shuffle=True, num_workers=0, drop_last=False, generator=data_gen)

        # F17: effective batch is the invariant. Under VRAM pressure we halve
        # the micro-batch, DOUBLE accumulation, and REBUILD the loader — the
        # old code only changed the variable while the loader kept yielding
        # the original batch size (fake OOM mitigation).
        micro_batch = batch_size
        accum_steps = max(1, int(grad_accum))
        target_effective = micro_batch * accum_steps
        dataloader = _make_loader(micro_batch)
        data_iter = iter(dataloader)

        val_dataset = SFTDataset(
            val_data_path,
            block_size=eff_block,
            require_canonical_sp=True,
            enforce_eval_holdout=False,
            include_think=include_think,
            stage=stage,
        ) if val_data_path else None
        if val_data_path and not len(val_dataset.records):
            raise ValueError(f"validation data empty: {val_data_path}")

        self.model.train()
        loss_history: list[dict[str, Any]] = []
        save_every = max(100, total_steps // 10)
        t0 = time.time()
        opt_steps = 0
        micro_steps = 0
        consec_nonfinite = 0
        consecutive_overflows = 0
        overflow_skips = 0
        best_val_loss: float | None = None
        best_ckpt_path: Path | None = None
        self.optimizer.zero_grad(set_to_none=True)

        # R1: the loop terminates on COMPLETED OPTIMIZER updates, not on
        # microbatch iterations. Under accumulation pressure one optimizer step
        # costs several microbatches; counting microbatches reported COMPLETED
        # while the final checkpoint was never written. micro_budget bounds the
        # loop independently so runaway accumulation aborts loudly instead.
        micro_budget = total_steps * max(1, target_effective) + total_steps
        accum_window = 0  # successful microbatches banked toward next opt step

        def _fail_summary(reason: str) -> dict[str, Any]:
            return {
                "timestamp": utc_now(),
                "status": "FAILED",
                "failure_reason": reason,
                "sft_steps_requested": total_steps,
                "optimizer_steps_completed": opt_steps,
                "micro_steps_completed": micro_steps,
                "overflow_skips": overflow_skips,
                "final_sft_loss": loss_history[-1]["loss"] if loss_history else None,
                "best_val_loss": best_val_loss,
                "best_checkpoint_path": str(best_ckpt_path) if best_ckpt_path else None,
                "data_path": str(jsonl),
                "n_records": len(dataset.records),
            }

        def _sft_payload(loss_val: float) -> dict[str, Any]:
            return {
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

        def _maybe_eval_and_track_best(step_ckpt: Path | None) -> Path | None:
            """Evaluate and snapshot a new best; materializes the step ckpt if needed."""
            nonlocal best_val_loss, best_ckpt_path
            assert val_dataset is not None
            val_loss = self._eval_val_loss(val_dataset)
            logger.info("SFT val_loss=%.4f at opt_step %s", val_loss, opt_steps)
            if best_val_loss is None or val_loss < best_val_loss:
                best_val_loss = val_loss
                if step_ckpt is None:
                    step_ckpt = ckpt_dir / f"checkpoint_sft_step_{opt_steps}.pt"
                    _atomic_torch_save(step_ckpt, _sft_payload(loss_val))
                    logger.info("SFT checkpoint (val-triggered): %s", step_ckpt)
                best_path = ckpt_dir / "checkpoint_sft_best.pt"
                shutil.copy2(step_ckpt, best_path)
                best_ckpt_path = best_path
            return step_ckpt

        while opt_steps < total_steps:
            if micro_steps >= micro_budget:
                summary = _fail_summary(
                    f"microbatch budget exhausted ({micro_steps}/{micro_budget}) "
                    f"with only {opt_steps}/{total_steps} optimizer steps; "
                    "accumulation grew faster than progress — aborting, not COMPLETED"
                )
                atomic_write_json(ckpt_dir / "sft_summary.json", summary)
                raise RuntimeError(summary["failure_reason"])
            health = self.health_monitor.update_state()
            risk = self.risk_manager.evaluate_vram_risk(
                current_used_mb=float(health["gpu"]["vram_used_mb"]),
                est_task_mb=RiskManager.predict_vram_mb(batch_size=micro_batch, block_size=eff_block),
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
                accum_window = 0  # partial window discarded with its grads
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
                if copy_loss_weight > 1.0:
                    logits, _ = self.model(x, targets=None)
                    valid = y != -100
                    tok_losses = torch.nn.functional.cross_entropy(
                        logits.view(-1, logits.size(-1)),
                        y.view(-1),
                        ignore_index=-100,
                        reduction="none",
                    ).view_as(y)
                    # Emphasize exact factual copy of prompt/evidence numbers & entity tokens
                    in_prompt = ((x > 5).unsqueeze(-1) & (x.unsqueeze(-1) == y.unsqueeze(1))).any(dim=1) & (y > 5) & valid
                    tok_w = torch.where(in_prompt, float(copy_loss_weight), 1.0) * valid.float()
                    loss = (tok_losses * tok_w).sum() / tok_w.sum().clamp(min=1.0)
                else:
                    _logits, loss = self.model(x, targets=y)

            scaled = loss / max(1, accum_steps)
            self.scaler.scale(scaled).backward()

            # Finite-loss guard: skip poisoned steps, abort on persistent NaN/Inf.
            # A skipped microbatch does not advance the accumulation window.
            loss_val = float(loss.item())
            if not math.isfinite(loss_val):
                consec_nonfinite += 1
                self.optimizer.zero_grad(set_to_none=True)
                accum_window = 0
                logger.error("Non-finite loss at micro-step %s (%s in a row) — step skipped", micro_steps, consec_nonfinite)
                if consec_nonfinite >= 10:
                    summary = _fail_summary(f"Training diverged: 10 consecutive non-finite losses (last micro-step {micro_steps})")
                    atomic_write_json(ckpt_dir / "sft_summary.json", summary)
                    raise RuntimeError(summary["failure_reason"])
                continue
            consec_nonfinite = 0

            accum_window += 1
            if accum_window % max(1, accum_steps) != 0:
                continue  # accumulating gradients; no optimizer step yet
            accum_window = 0
            self.scaler.unscale_(self.optimizer)
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            # GradScaler may skip optimizer.step() after an overflow even when
            # the forward loss itself was finite. Count only actual updates.
            # PyTorch GradScaler lowers its scale on an overflow; the disabled
            # CPU scaler keeps it unchanged.
            scale_before = self.scaler.get_scale() if hasattr(self.scaler, "get_scale") else None
            self.scaler.step(self.optimizer)
            self.scaler.update()
            scale_after = self.scaler.get_scale() if hasattr(self.scaler, "get_scale") else scale_before
            self.optimizer.zero_grad(set_to_none=True)
            if scale_before is not None and scale_after is not None and scale_after < scale_before:
                overflow_skips += 1
                consecutive_overflows += 1
                logger.warning(
                    "GradScaler overflow at micro-step %s (%s consecutive); optimizer update skipped",
                    micro_steps,
                    consecutive_overflows,
                )
                if consecutive_overflows >= 10:
                    summary = _fail_summary(
                        f"Training overflowed for 10 consecutive optimizer windows (last micro-step {micro_steps})"
                    )
                    atomic_write_json(ckpt_dir / "sft_summary.json", summary)
                    raise RuntimeError(summary["failure_reason"])
                continue
            consecutive_overflows = 0
            opt_steps += 1

            loss_history.append({"step": opt_steps, "micro_step": micro_steps, "loss": round(loss_val, 4), "vram_mb": health["gpu"]["vram_used_mb"], "micro_batch": micro_batch, "accum": accum_steps})

            if opt_steps % 20 == 0 or opt_steps == total_steps:
                tps = micro_steps * micro_batch * eff_block / max(time.time() - t0, 1e-6)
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

            do_save = opt_steps % save_every == 0 or opt_steps == total_steps
            # val_every wires the previously unused parameter: evaluate on its own
            # cadence even at non-checkpoint steps; checkpoint steps always evaluate.
            do_val = (
                val_dataset is not None
                and len(val_dataset.records) > 0
                and ((val_every and val_every > 0 and opt_steps % val_every == 0) or do_save)
            )
            step_ckpt_path: Path | None = None
            if do_save:
                step_ckpt_path = ckpt_dir / ("checkpoint_sft_final.pt" if opt_steps == total_steps else f"checkpoint_sft_step_{opt_steps}.pt")
                _atomic_torch_save(step_ckpt_path, _sft_payload(loss_val))
                logger.info("SFT checkpoint: %s", step_ckpt_path)
                # Validation loop (when val data supplied): keep the best by
                # measured val loss instead of assuming last == best.
                if do_val:
                    step_ckpt_path = _maybe_eval_and_track_best(step_ckpt_path)
            elif do_val:
                assert val_dataset is not None
                step_ckpt_path = _maybe_eval_and_track_best(None)
            if do_save and step_ckpt_path is not None:
                try:
                    from factory.manifest import write_checkpoint_manifest

                    write_checkpoint_manifest(
                        step_ckpt_path,
                        stage="sft",
                        config_path=self.config_path,
                        metrics={"step": opt_steps, "micro_steps": micro_steps, "loss": loss_val, "total_steps": total_steps, "val_loss": best_val_loss},
                    )
                except Exception as exc:
                    logger.warning("SFT manifest skipped: %s", exc)
                try:
                    from factory.data_ops.checkpoint_gc import run_checkpoint_gc

                    # R3: GC is scoped to THIS run's ckpt_dir — a candidate run
                    # must never sweep the shared production trees.
                    run_checkpoint_gc(keep_recent=3, dry_run=False, scope_dirs=[ckpt_dir])
                except Exception as exc:
                    logger.warning("SFT checkpoint GC skipped: %s", exc)


        # Loop exits only with opt_steps == total_steps, so the final checkpoint
        # was written above. R1: prove it is present and reloadable BEFORE
        # reporting COMPLETED — never return a path to a missing artifact.
        final_path = ckpt_dir / "checkpoint_sft_final.pt"
        try:
            chk = torch.load(str(final_path), map_location="cpu", weights_only=False)
            if not isinstance(chk, dict) or "model_state_dict" not in chk:
                raise ValueError("final checkpoint payload missing model_state_dict")
            if int(chk.get("step", -1)) != total_steps:
                raise ValueError(f"final checkpoint step {chk.get('step')} != {total_steps}")
            self.model.load_state_dict(chk["model_state_dict"])  # arch-compat proof
            logger.info("SFT final checkpoint verified reloadable: %s", final_path)
        except Exception as exc:
            summary = _fail_summary(f"final checkpoint missing or unloadable: {exc}")
            atomic_write_json(ckpt_dir / "sft_summary.json", summary)
            raise RuntimeError(summary["failure_reason"]) from exc
        selected_path = best_ckpt_path if best_ckpt_path else final_path
        slim_path = ckpt_dir / "checkpoint_sft_model_only.pt"
        try:
            sel_payload = torch.load(str(selected_path), map_location="cpu", weights_only=False)
            if isinstance(sel_payload, dict) and "model_state_dict" in sel_payload:
                slim_payload = {
                    k: v for k, v in sel_payload.items()
                    if k not in ("optimizer_state_dict", "scaler_state_dict", "rng_state", "cuda_rng_state")
                }
                _atomic_torch_save(slim_path, slim_payload)
        except Exception as exc:
            logger.warning("Slim SFT export skipped: %s", exc)
        summary = {
            "timestamp": utc_now(),
            "status": "COMPLETED",
            "sft_steps_requested": total_steps,
            "sft_steps": opt_steps,
            "optimizer_steps_completed": opt_steps,
            "micro_steps_completed": micro_steps,
            "overflow_skips": overflow_skips,
            "micro_budget": micro_budget,
            "final_sft_loss": loss_history[-1]["loss"] if loss_history else None,
            "best_val_loss": best_val_loss,
            "best_checkpoint_path": str(best_ckpt_path) if best_ckpt_path else None,
            "selected_checkpoint_path": str(selected_path),
            "selection_basis": "validation_loss" if best_ckpt_path else "last_step_no_validation_data",
            "vram_budget_safe": health.get("vram_budget_safe", True),
            "sft_checkpoint_path": str(final_path),
            "data_path": str(jsonl),
            "n_records": len(dataset.records),
            "tokenizer_digest": getattr(self, "tokenizer_digest", None),
            "tokenizer_lineage": getattr(self, "tokenizer_lineage", "unknown"),
        }
        atomic_write_json(ckpt_dir / "sft_summary.json", summary)
        try:
            from factory.manifest import write_checkpoint_manifest

            write_checkpoint_manifest(
                selected_path,
                stage="sft",
                config_path=self.config_path,
                metrics={
                    "sft_steps": opt_steps,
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
    parser.add_argument("--grad-accum", type=int, default=1)
    parser.add_argument("--vram-budget-mb", type=float, default=3600.0)
    parser.add_argument("--data", default=None, help="JSONL path (default: train gold; release-eval gapmix is never training data)")
    parser.add_argument("--lr", type=float, default=None)
    parser.add_argument("--from-pretrain", action="store_true", help="Load pretrain base instead of SFT final")
    parser.add_argument("--base-ckpt", default=None, help="Explicit base/init checkpoint path")
    parser.add_argument("--ckpt-dir", default=None, help="Override SFT checkpoint directory")
    parser.add_argument("--val-data", default=None, help="Optional validation JSONL path")
    parser.add_argument("--val-every", type=int, default=0, help="Validation cadence in optimizer steps")
    parser.add_argument("--stage", default="instruct", help="SFT stage (instruct, reasoning, cot, safety)")
    parser.add_argument("--include-think", action="store_true", help="Supervise explicit <think> traces when present")
    parser.add_argument("--block-size", type=int, default=1024, help="SFT sequence length (512 is 2x faster on 4GB GPUs)")
    parser.add_argument("--copy-weight", type=float, default=1.0, help="Extra loss weight (>1.0) on grounded tokens copied from prompt")
    parser.add_argument("--smoke", action="store_true", help="100-step smoke run")
    parser.add_argument("--allow-unaudited-legacy", action="store_true", help="non-production override for audited tokenizer lineage checks")
    args = parser.parse_args(argv)

    trainer = SFTTrainer18MPro(
        target_vram_mb=args.vram_budget_mb,
        config_path=args.config,
        prefer_sft_base=not args.from_pretrain,
        lr=args.lr,
        allow_unaudited_legacy=args.allow_unaudited_legacy,
        base_ckpt_path=args.base_ckpt,
    )
    steps = 100 if args.smoke else (args.steps or 9000)
    ckpt_dir = args.ckpt_dir
    if args.smoke and not ckpt_dir:
        ckpt_dir = str(REPO_ROOT / "factory" / "checkpoints" / "_smoke_v3_18M_pro_sft")
    summary = trainer.run_sft_training(
        total_steps=steps,
        batch_size=args.batch,
        data_path=args.data,
        ckpt_dir=ckpt_dir,
        val_data_path=args.val_data,
        val_every=args.val_every,
        include_think=args.include_think,
        stage=args.stage,
        grad_accum=args.grad_accum,
        block_size=args.block_size,
        copy_loss_weight=args.copy_weight,
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary.get("status") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
