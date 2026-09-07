"""Phase 4 Acceptance Tests — Tokenizer V3 Pro & 50MB Balanced Corpus."""

import json
from pathlib import Path
import pytest
import torch

from mini.tokenizer.train import train_v3_pro_tokenizer
from mini.models.corpus import AgriCorpusDataset, build_balanced_lake_50mb, prepare_pretrain_data

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_tokenizer_v3_pro_training():
    res = train_v3_pro_tokenizer(vocab_size=8192, version="v3-8k-pro")
    assert res["ok"] is True
    assert res["version"] == "v3-8k-pro"

    from core.paths import TOKENIZER_DIR
    tok_dir = TOKENIZER_DIR / "v3-8k-pro"
    assert (tok_dir / "vocab.json").exists()
    assert (tok_dir / "tokenizer_config.json").exists()
    assert (tok_dir / "manifest.json").exists()

    vocab = json.loads((tok_dir / "vocab.json").read_text(encoding="utf-8"))
    assert "<think>" in vocab
    assert "</think>" in vocab
    assert "<answer>" in vocab
    assert "</answer>" in vocab
    assert len(vocab) <= 8192

    latest_file = TOKENIZER_DIR / "TOKENIZER_LATEST.json"
    assert latest_file.exists()


def test_balanced_lake_50mb_build():
    corpus_file = build_balanced_lake_50mb()
    assert corpus_file.exists()
    lines = corpus_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 50


def test_agri_corpus_dataset_loader():
    res = prepare_pretrain_data(vocab_size=8192, block_size=1024, seed=42)
    assert res["blocks"] > 0

    dataset = AgriCorpusDataset(res["train"], block_size=1024)
    assert len(dataset) > 0

    x, y = dataset[0]
    assert isinstance(x, torch.Tensor)
    assert isinstance(y, torch.Tensor)
    assert x.shape[0] == 1023
    assert y.shape[0] == 1023
    assert torch.isnan(x.float()).sum() == 0
    assert torch.isnan(y.float()).sum() == 0
