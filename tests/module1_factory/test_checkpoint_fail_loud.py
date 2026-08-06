"""Regression tests for fail-loud checkpoint loading + architecture fingerprint (2A).

A generator must refuse to load a checkpoint whose arch_hash does not match the
architecture it was built for, and must fail loudly (raise) instead of serving
from random/uninitialized weights.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pytest
import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import core.inference.standalone_generator as sg
from core.models.v3_18M_pro import _arch_fingerprint, build_18M_pro_model


def _save_temp_ckpt(tmpdir: Path, *, arch_hash: str | None, suffix: str) -> Path:
    model = build_18M_pro_model(vocab_size=8192)
    payload = {"model_state_dict": model.state_dict(), "step": 1}
    if arch_hash is not None:
        payload["arch_hash"] = arch_hash
    path = tmpdir / f"ckpt_{suffix}.pt"
    torch.save(payload, path)
    return path


def test_arch_fingerprint_is_stable():
    h1 = _arch_fingerprint(build_18M_pro_model(vocab_size=8192))
    h2 = _arch_fingerprint(build_18M_pro_model(vocab_size=8192))
    assert h1 == h2
    assert len(h1) == 16


def test_legacy_checkpoint_without_hash_still_loads(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        ckpt = _save_checkpoint_without_hash(tmp)
        monkeypatch.setattr(sg, "SFT_CKPT_PATH", tmp / "missing.pt")
        monkeypatch.setattr(sg, "PRETRAIN_CKPT_PATH", tmp / "missing2.pt")
        gen = sg.StandaloneModelGenerator(ckpt_path=ckpt)
        assert gen.model_ready is True
        assert gen.ckpt_loaded == str(ckpt)


def _save_checkpoint_without_hash(tmp: Path) -> Path:
    model = build_18M_pro_model(vocab_size=8192)
    path = tmp / "legacy.pt"
    torch.save({"model_state_dict": model.state_dict(), "step": 1}, path)
    return path


def test_mismatched_arch_hash_raises(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        ckpt = _save_checkpoint_without_hash(tmp)
        # Corrupt the arch_hash after the fact (simulate drift between train/serve)
        payload = torch.load(ckpt, map_location="cpu", weights_only=False)
        payload["arch_hash"] = "deadbeef00000000"
        torch.save(payload, ckpt)
        monkeypatch.setattr(sg, "SFT_CKPT_PATH", tmp / "missing.pt")
        monkeypatch.setattr(sg, "PRETRAIN_CKPT_PATH", tmp / "missing2.pt")
        with pytest.raises(RuntimeError, match="arch_hash mismatch"):
            sg.StandaloneModelGenerator(ckpt_path=ckpt)


def test_no_valid_checkpoint_raises(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        monkeypatch.setattr(sg, "SFT_CKPT_PATH", tmp / "missing.pt")
        monkeypatch.setattr(sg, "PRETRAIN_CKPT_PATH", tmp / "missing2.pt")
        with pytest.raises(RuntimeError, match="no valid 18M Pro checkpoint"):
            sg.StandaloneModelGenerator(ckpt_path=tmp / "absent.pt")


def test_mismatch_falls_through_to_valid_default(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        bad = _save_temp_ckpt(tmp, arch_hash="deadbeef00000000", suffix="bad")
        good = tmp / "good.pt"
        torch.save(
            {
                "model_state_dict": build_18M_pro_model(vocab_size=8192).state_dict(),
                "step": 2,
                "arch_hash": _arch_fingerprint(build_18M_pro_model(vocab_size=8192)),
            },
            good,
        )
        monkeypatch.setattr(sg, "SFT_CKPT_PATH", good)
        monkeypatch.setattr(sg, "PRETRAIN_CKPT_PATH", tmp / "missing.pt")
        gen = sg.StandaloneModelGenerator(ckpt_path=bad)
        assert gen.ckpt_loaded == str(good)