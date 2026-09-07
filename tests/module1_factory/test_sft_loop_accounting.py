"""R1/F17 regression: SFT loop terminates on optimizer steps, never reports
COMPLETED without a reloadable final checkpoint, and honors val_every with
best-checkpoint selection.

Tiny CPU fixtures only; no production weights, no GPU.
"""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch

from factory import sft_18M_pro as sft


class _TinyDataset(torch.utils.data.Dataset):
    records = [{"question": "fixture", "answer": "fixture"}] * 8
    # The fixture models the verified canonical-tokenizer contract used by
    # the production dataset; the loop tests exercise accounting, not tokenization.
    tokenizer_lineage = "verified"
    tokenizer_digest = "fixture-tokenizer"

    def __init__(self, *args, **kwargs):
        pass

    def __len__(self):
        return 8

    def __getitem__(self, idx):
        return torch.ones(4, dtype=torch.long), torch.ones(4, dtype=torch.long)


class _TinyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.w = torch.nn.Parameter(torch.tensor(1.0))

    def forward(self, x, targets=None):
        return x, self.w.square()


def _trainer(risk: str = "HIGH"):
    t = sft.SFTTrainer18MPro.__new__(sft.SFTTrainer18MPro)
    t.device = torch.device("cpu")
    t.model = _TinyModel()
    t.arch_hash = "fixture"
    t.health_monitor = SimpleNamespace(
        update_state=lambda: {"gpu": {"vram_used_mb": 1}, "vram_budget_safe": True}
    )
    t.risk_manager = SimpleNamespace(
        evaluate_vram_risk=lambda **kwargs: {"risk_level": risk}
    )
    t.optimizer = torch.optim.SGD(t.model.parameters(), lr=0.01)
    t.scaler = torch.amp.GradScaler("cuda", enabled=False)
    return t


def _patched(tmp_path: Path):
    return (
        patch.object(sft, "SFTDataset", _TinyDataset),
        patch.object(sft, "_resolve_sft_jsonl", return_value=tmp_path / "fixture.jsonl"),
        patch("factory.manifest.write_checkpoint_manifest"),
        patch("factory.data_ops.checkpoint_gc.run_checkpoint_gc"),
    )


def test_r1_pressure_completes_optimizer_steps_with_final_checkpoint(tmp_path):
    """Review repro: HIGH pressure from step 1 must still yield 4 opt steps
    and an existing, reloadable final checkpoint."""
    from contextlib import ExitStack

    with ExitStack() as stack:
        for ctx in _patched(tmp_path):
            stack.enter_context(ctx)
        summary = _trainer("HIGH").run_sft_training(
            total_steps=4, batch_size=4, ckpt_dir=tmp_path / "ckpt"
        )
    assert summary["status"] == "COMPLETED"
    assert summary["optimizer_steps_completed"] == 4
    assert summary["sft_steps"] == 4
    assert Path(summary["sft_checkpoint_path"]).exists()
    assert Path(summary["selected_checkpoint_path"]).exists()


def test_r1_calm_run_uses_exact_microbatch_count(tmp_path):
    from contextlib import ExitStack

    with ExitStack() as stack:
        for ctx in _patched(tmp_path):
            stack.enter_context(ctx)
        summary = _trainer("LOW").run_sft_training(
            total_steps=4, batch_size=4, ckpt_dir=tmp_path / "ckpt"
        )
    assert summary["status"] == "COMPLETED"
    assert summary["optimizer_steps_completed"] == 4
    assert summary["micro_steps_completed"] == 4


def test_r1_val_every_selects_and_propagates_best(tmp_path):
    from contextlib import ExitStack

    with ExitStack() as stack:
        for ctx in _patched(tmp_path):
            stack.enter_context(ctx)
        summary = _trainer("LOW").run_sft_training(
            total_steps=4,
            batch_size=4,
            ckpt_dir=tmp_path / "ckpt",
            val_data_path=tmp_path / "val.jsonl",
            val_every=2,
        )
    assert summary["status"] == "COMPLETED"
    assert summary["selection_basis"] == "validation_loss"
    assert summary["selected_checkpoint_path"] == summary["best_checkpoint_path"]
    assert Path(summary["selected_checkpoint_path"]).exists()


def test_r1_gradscaler_overflow_is_not_counted_as_an_optimizer_update(tmp_path):
    from contextlib import ExitStack

    class _OverflowScaler:
        def __init__(self): self.scale_value = 1024.0
        def scale(self, loss): return loss
        def unscale_(self, optimizer): pass
        def step(self, optimizer): pass
        def update(self): self.scale_value /= 2
        def get_scale(self): return self.scale_value
        def state_dict(self): return {"scale": self.scale_value}

    trainer = _trainer("LOW")
    trainer.scaler = _OverflowScaler()
    with ExitStack() as stack:
        for ctx in _patched(tmp_path):
            stack.enter_context(ctx)
        import pytest
        with pytest.raises(RuntimeError, match="overflowed"):
            trainer.run_sft_training(total_steps=2, batch_size=4, ckpt_dir=tmp_path / "ckpt")
    assert trainer.model.w.item() == 1.0
