"""Candidate evaluation must not substitute shared production weights."""

from pathlib import Path

import pytest
import torch

from core.inference import standalone_generator as gen_mod
from core.tokenizer.canonical import tokenizer_digest


class _Tiny(torch.nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.w = torch.nn.Parameter(torch.tensor(1.0))


def test_explicit_candidate_rejection_does_not_fall_back_to_shared_checkpoint(tmp_path, monkeypatch):
    tok = tmp_path / "tok.model"
    tok.write_bytes(b"tokenizer fixture")
    candidate = tmp_path / "candidate.pt"
    production = tmp_path / "production.pt"
    torch.save({"model_state_dict": _Tiny().state_dict(), "tokenizer_digest": "sha256:mismatch"}, candidate)
    torch.save({"model_state_dict": _Tiny().state_dict(), "tokenizer_digest": tokenizer_digest(tok)}, production)

    instance = gen_mod.StandaloneModelGenerator.__new__(gen_mod.StandaloneModelGenerator)
    instance.model = _Tiny()
    instance.device = torch.device("cpu")
    instance.arch_hash = "fixture"
    instance.sp_path = tok
    monkeypatch.setattr(gen_mod, "SFT_CKPT_PATH", production)
    monkeypatch.setattr(gen_mod, "PRETRAIN_CKPT_PATH", tmp_path / "missing.pt")

    with pytest.raises(RuntimeError, match="no valid 18M Pro checkpoint"):
        instance._load_checkpoint(candidate)
