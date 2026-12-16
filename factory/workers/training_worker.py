"""Training Expert — factory adapter for v2 MiniLM and v3 18M Pro paths.

Routing:
- config_v3_18M_pro / MiniLMPro / 18M  → factory.pretrain_18M_pro / factory.sft_18M_pro
- otherwise (default)                 → mini.models.pretrain.train_domain_v2 (v0.6-base)

Writes live heartbeats + PROGRESS for monitor/dashboard.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


def _is_18m_pro_config(config_path: str) -> bool:
    p = Path(config_path)
    name = p.name.lower()
    if "18m" in name or "v3_18m" in name:
        return True
    if not p.exists():
        return False
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")
        return "MiniLMPro" in text or "18M" in text or "n_kv_head" in text
    except Exception:
        return False


class TrainingWorker(FactoryWorker):
    needs_gpu = True

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        stage = str(self.task_args.get("stage", "pretrain")).lower()
        is_sft = "sft" in stage

        config_path = (
            self.task_args.get("config_path")
            or self.task_args.get("config")
            or "configs/config_v3_18M_pro.json"
        )
        if not Path(config_path).exists():
            for cand in (
                "configs/config_v3_18M_pro.json",
                "configs/config_v2_12M_fixed.json",
            ):
                if Path(cand).exists():
                    config_path = cand
                    break

        use_18m = _is_18m_pro_config(str(config_path)) or bool(
            self.task_args.get("engine") in ("18m_pro", "v3_18m_pro", "minilm_pro")
        )

        max_steps = int(
            self.task_args.get("max_steps")
            or self.task_args.get("steps")
            or (15000 if use_18m else 10000)
        )
        batch_size = int(self.task_args.get("batch_size") or self.task_args.get("batch") or (8 if use_18m else 4))
        grad_accum = int(self.task_args.get("grad_accum") or self.task_args.get("accum") or 4)
        block_size = int(self.task_args.get("block_size") or (1024 if use_18m else 512))
        resume = bool(self.task_args.get("resume", True))
        seed = int(self.task_args.get("seed") or 42)
        vram_budget = float(self.task_args.get("vram_budget_mb") or 3600.0)

        if dry_run:
            return (
                True,
                [],
                {
                    "dry_run": True,
                    "config_path": config_path,
                    "stage": stage,
                    "engine": "18m_pro" if use_18m else "train_domain_v2",
                    "steps": max_steps,
                    "batch_size": batch_size,
                    "grad_accum": grad_accum,
                    "block_size": block_size,
                },
                f"Dry run {stage} engine={'18m_pro' if use_18m else 'v2'} config={config_path}",
            )

        self.heartbeat(
            message=(
                f"Starting {stage} engine={'18m_pro' if use_18m else 'v2'} "
                f"cfg={config_path} block={block_size} steps={max_steps} "
                f"batch={batch_size}x{grad_accum}"
            ),
            pct=0.0,
        )

        def progress_cb(step=0, loss=0.0, tokens_sec=0.0, eta="", pct=0.0, **_kw):
            self.heartbeat(
                step=int(step),
                loss=float(loss) if loss is not None else None,
                pct=float(pct),
                tokens_per_sec=float(tokens_sec) if tokens_sec else None,
                message=f"{eta} | {float(tokens_sec or 0):.0f} tok/s",
            )

        try:
            if use_18m and not is_sft:
                from factory.pretrain_18M_pro import Pretrainer18MPro

                trainer = Pretrainer18MPro(
                    config_path=config_path,
                    target_vram_mb=vram_budget,
                    progress_cb=progress_cb,
                    ckpt_dir=self.task_args.get("ckpt_dir"),
                )
                result = trainer.run_pretraining(
                    total_steps=max_steps,
                    batch_size=batch_size,
                    grad_accum=grad_accum,
                    seed=seed,
                    lr=self.task_args.get("lr"),
                )
                ok = result.get("status") == "COMPLETED"
                artifacts = [result.get("checkpoint_path")]
                artifacts = [a for a in artifacts if a]
                msg = (
                    f"18M Pro pretrain completed steps={result.get('total_steps')} "
                    f"loss={result.get('final_loss')} params={result.get('params')}"
                )
                return ok, artifacts, result, msg

            if use_18m and is_sft:
                from factory.sft_18M_pro import SFTTrainer18MPro

                sft_steps = int(
                    self.task_args.get("sft_steps")
                    or self.task_args.get("max_steps")
                    or self.task_args.get("steps")
                    or 9000
                )
                trainer = SFTTrainer18MPro(
                    target_vram_mb=vram_budget,
                    config_path=config_path,
                    prefer_sft_base=bool(self.task_args.get("prefer_sft_base", False)),
                    lr=self.task_args.get("lr"),
                    allow_unaudited_legacy=bool(self.task_args.get("allow_unaudited_legacy", False)),
                    base_ckpt_path=self.task_args.get("base_ckpt_path"),
                )
                result = trainer.run_sft_training(
                    total_steps=sft_steps,
                    batch_size=max(1, batch_size // 2 or 4),
                    data_path=self.task_args.get("data_path"),
                    ckpt_dir=self.task_args.get("ckpt_dir"),
                    val_data_path=self.task_args.get("val_data_path"),
                    val_every=int(self.task_args.get("val_every") or 0),
                    include_think=bool(self.task_args.get("include_think", False)),
                    stage=str(self.task_args.get("stage") or "instruct"),
                )
                ok = result.get("status") == "COMPLETED"
                artifacts = [result.get("selected_checkpoint_path") or result.get("sft_checkpoint_path")]
                artifacts = [a for a in artifacts if a]
                msg = f"18M Pro SFT completed steps={result.get('sft_steps')} loss={result.get('final_sft_loss')}"
                return ok, artifacts, result, msg

            # --- Legacy v2 path (MiniLM / train_domain_v2) ---
            from core.models.pretrain import train_domain_v2

            if not is_sft:
                result = train_domain_v2(
                    steps=max_steps,
                    batch_size=batch_size,
                    grad_accum=grad_accum,
                    block_size=block_size,
                    config_path=config_path,
                    out_version=self.task_args.get("out_version") or "v0.6-base",
                    resume=resume,
                    seed=seed,
                    lr=self.task_args.get("lr") or self.task_args.get("learning_rate"),
                    grad_checkpoint=bool(
                        self.task_args.get("grad_checkpoint")
                        or self.task_args.get("gradient_checkpointing")
                        or True
                    ),
                )
                artifacts = [result.get("checkpoint"), result.get("tokenizer"), result.get("report")]
                artifacts = [a for a in artifacts if a]
                ok = bool(result.get("ok", True))
                return (
                    ok,
                    artifacts,
                    result,
                    f"Pretrain v2 completed {result.get('steps')} steps loss {result.get('train', {}).get('last_loss')}",
                )

            from core.workers.base import get_worker

            result = get_worker("W-SFT").run(dry_run=False, config_path=config_path, **self.task_args)
            return result.ok, result.artifacts, result.metrics, result.message

        except ImportError as exc:
            try:
                from core.workers.base import get_worker

                worker_id = "W-SFT" if is_sft else "W-PRETRAIN"
                result = get_worker(worker_id).run(
                    dry_run=False,
                    config_path=config_path,
                    max_steps=max_steps,
                    batch_size=batch_size,
                    block_size=block_size,
                    resume=resume,
                    **{k: v for k, v in self.task_args.items() if k not in ("config_path", "max_steps", "batch_size", "block_size", "resume")},
                )
                return result.ok, result.artifacts, result.metrics, result.message
            except Exception as inner:
                return False, [], {"error": str(inner), "import_error": str(exc)}, f"Training failed: {inner}"
        except Exception as exc:
            return False, [], {"error": str(exc)}, f"Training failed: {exc}"


if __name__ == "__main__":
    raise SystemExit(module_main(TrainingWorker))
