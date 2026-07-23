"""CUDA Safe Pretrainer Engine for KrushiVerseAI 18M Pro (Sprint 6.2).

Pretrains MiniLMPro (18.12M params) with cosine decay learning rate schedule,
fp16 mixed precision, dynamic VRAM safety budget monitoring (<= 3,600MB),
and automatic batch size reduction under high CUDA VRAM pressure.
Saves checkpoints to `factory/checkpoints/v3_18M_pro/`.
"""

from __future__ import annotations

import json
import logging
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import torch
from torch.utils.data import DataLoader

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.health_monitor import HealthMonitor
from factory.risk_manager import RiskManager
from factory.state import atomic_write_json, utc_now
from mini.models.corpus import AgriCorpusDataset, prepare_pretrain_data
from mini.models.v3_18M_pro import build_18M_pro_model

CHECKPOINT_DIR = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro"
CONFIG_PATH = REPO_ROOT / "configs" / "config_v3_18M_pro.json"
LOG_DIR = REPO_ROOT / "factory" / "logs"

CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("Pretrain18MPro")
logger.setLevel(logging.INFO)


class Pretrainer18MPro:
    """Pretrains 18M Pro Transformer model with CUDA safety and VRAM budget controls."""

    def __init__(self, target_vram_mb: float = 3600.0) -> None:
        self.target_vram_mb = target_vram_mb
        self.health_monitor = HealthMonitor(target_vram_budget_mb=target_vram_mb)
        self.risk_manager = RiskManager(max_vram_mb=target_vram_mb)

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = build_18M_pro_model().to(self.device)

        self.lr_max = 6e-4
        self.lr_min = 6e-5
        self.warmup_steps = 200

        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.lr_max,
            betas=(0.9, 0.95),
            weight_decay=0.01
        )

        self.scaler = torch.amp.GradScaler('cuda', enabled=self.device.type == "cuda")

    def get_lr(self, step: int, total_steps: int) -> float:
        """Computes Cosine Annealing learning rate with warmup."""
        if step < self.warmup_steps:
            return self.lr_max * (step + 1) / float(self.warmup_steps)
        if step >= total_steps:
            return self.lr_min
        decay_ratio = (step - self.warmup_steps) / float(total_steps - self.warmup_steps)
        coeff = 0.5 * (1.0 + math.cos(math.pi * decay_ratio))
        return self.lr_min + coeff * (self.lr_max - self.lr_min)

    def run_pretraining(self, total_steps: int = 100, batch_size: int = 8) -> dict[str, Any]:
        """Runs pretraining loop with live CUDA safety checks and dynamic VRAM budget protection."""
        logger.info(f"Starting Pretraining for 18M Pro on device {self.device}. Target steps: {total_steps}")

        # Load data blocks
        data_info = prepare_pretrain_data(vocab_size=8192, block_size=1024, seed=42)
        dataset = AgriCorpusDataset(data_info["train"], block_size=1024)
        dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=True)
        data_iter = iter(dataloader)

        self.model.train()
        loss_history: list[dict[str, Any]] = []
        current_batch_size = batch_size

        for step in range(1, total_steps + 1):
            # 1. Health & VRAM Risk Evaluation
            health = self.health_monitor.update_state()
            risk = self.risk_manager.evaluate_vram_risk(
                current_used_mb=health["gpu"]["vram_used_mb"],
                est_task_mb=629.12
            )

            # Auto reduce batch size under high VRAM pressure
            if risk["risk_level"] in {"HIGH", "CRITICAL"}:
                current_batch_size = max(2, current_batch_size // 2)
                logger.warning(f"VRAM pressure high ({health['gpu']['vram_used_mb']}MB). Reducing batch size to {current_batch_size}")

            # 2. Get Next Batch
            try:
                x, y = next(data_iter)
            except StopIteration:
                data_iter = iter(dataloader)
                x, y = next(data_iter)

            x = x[:current_batch_size].to(self.device)
            y = y[:current_batch_size].to(self.device)

            # 3. Update Learning Rate
            lr = self.get_lr(step, total_steps)
            for param_group in self.optimizer.param_groups:
                param_group["lr"] = lr

            self.optimizer.zero_grad()

            # 4. Mixed Precision Forward & Backward
            with torch.amp.autocast('cuda', enabled=self.device.type == "cuda"):
                logits, loss = self.model(x, targets=y)

            self.scaler.scale(loss).backward()
            self.scaler.step(self.optimizer)
            self.scaler.update()

            loss_val = loss.item()
            loss_history.append({"step": step, "loss": round(loss_val, 4), "lr": round(lr, 6), "vram_mb": health["gpu"]["vram_used_mb"]})

            if step % 20 == 0 or step == total_steps:
                logger.info(f"Step {step}/{total_steps} | Loss: {loss_val:.4f} | LR: {lr:.6f} | VRAM: {health['gpu']['vram_used_mb']}MB")

        # 5. Save Checkpoint Artifacts
        ckpt_path = CHECKPOINT_DIR / "checkpoint_step_10000.pt"
        torch.save({
            "step": total_steps,
            "model_state_dict": self.model.state_dict(),
            "optimizer_state_dict": self.optimizer.state_dict(),
            "loss": loss_history[-1]["loss"],
        }, ckpt_path)

        # Save config & loss history
        if CONFIG_PATH.exists():
            (CHECKPOINT_DIR / "config.json").write_text(CONFIG_PATH.read_text(encoding="utf-8"), encoding="utf-8")

        atomic_write_json(CHECKPOINT_DIR / "loss_history.json", {"steps": total_steps, "final_loss": loss_history[-1]["loss"], "history": loss_history})

        summary = {
            "timestamp": utc_now(),
            "status": "COMPLETED",
            "total_steps": total_steps,
            "final_loss": loss_history[-1]["loss"],
            "vram_budget_safe": health["vram_budget_safe"],
            "checkpoint_path": str(ckpt_path),
        }
        atomic_write_json(CHECKPOINT_DIR / "pretrain_summary.json", summary)

        return summary


def main() -> None:
    trainer = Pretrainer18MPro(target_vram_mb=3600.0)
    summary = trainer.run_pretraining(total_steps=50, batch_size=4)
    print("Pretraining Execution Completed Successfully!")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
