"""Phase 6 Acceptance Tests — Pretrain V3 18M Pro Engine & CUDA Safety."""

import json
from pathlib import Path
import pytest
import torch

from mini.models.v3_18M_pro import build_18M_pro_model
from factory.pretrain_18M_pro import Pretrainer18MPro

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_minilm_pro_model_architecture():
    model = build_18M_pro_model()
    params = model.get_num_params()
    assert 15000000 <= params <= 20000000

    x = torch.randint(0, 8192, (2, 1024))
    logits, loss = model(x, targets=x)
    assert logits.shape == (2, 1024, 8192)
    assert loss is not None
    assert torch.isnan(loss).sum() == 0


def test_pretrainer_cuda_safe_execution(tmp_path):
    trainer = Pretrainer18MPro(target_vram_mb=3600.0, ckpt_dir=tmp_path / "ckpt")
    trainer.hparams["resume"] = False
    summary = trainer.run_pretraining(total_steps=10, batch_size=2)

    assert summary["status"] == "COMPLETED"
    assert summary["total_steps"] == 10
    assert summary["final_loss"] > 0
    assert summary["vram_budget_safe"] is True

    ckpt_path = Path(summary["checkpoint_path"])
    assert ckpt_path.exists()
