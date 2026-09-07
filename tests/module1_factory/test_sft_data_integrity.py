from __future__ import annotations

import json

import pytest

from factory.sft_18M_pro import SFTDataset, _resolve_sft_jsonl


def test_explicit_missing_sft_dataset_fails_loudly(tmp_path):
    with pytest.raises(FileNotFoundError):
        _resolve_sft_jsonl(tmp_path / "missing.jsonl")


def test_empty_sft_dataset_fails_loudly(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no valid question/answer"):
        SFTDataset(path, block_size=64, require_canonical_sp=False)


def test_sft_labels_mask_prompt_and_keep_answer_targets(tmp_path):
    path = tmp_path / "sft.jsonl"
    path.write_text(
        json.dumps(
            {
                "question": "How should cotton be irrigated?",
                "reasoning": "private chain of thought must not be supervised",
                "answer": "Use soil moisture and crop stage to schedule irrigation.",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    # This token-mask fixture intentionally uses the explicit non-production
    # fallback because the test environment does not install SentencePiece.
    dataset = SFTDataset(path, block_size=96, require_canonical_sp=False)
    _, labels = dataset[0]
    supervised = (labels != -100).nonzero().flatten()
    assert supervised.numel() > 0
    first_supervised = int(supervised[0])
    assert first_supervised > 0
    assert bool((labels[:first_supervised] == -100).all())
