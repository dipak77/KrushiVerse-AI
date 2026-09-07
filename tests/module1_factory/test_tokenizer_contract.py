"""R6/F01 regression: strict tokenizer contract — no silent word fallback,
full-file digests, unverifiable lineage rejected.
"""

import pytest

from core.tokenizer import canonical


def test_canonical_model_resolves_strict():
    p = canonical.resolve_canonical_sp_model(strict=True)
    assert p == canonical.CANONICAL_SP_MODEL
    assert p.exists()


def test_digest_covers_full_file(tmp_path):
    a = tmp_path / "a.model"
    a.write_bytes(b"0" * (3 * 1024 * 1024) + b"TAIL-A")
    b = tmp_path / "b.model"
    b.write_bytes(b"0" * (3 * 1024 * 1024) + b"TAIL-B")
    # Same 2MB prefix, different tails: a prefix-only hash would collide.
    assert canonical.tokenizer_digest(a) != canonical.tokenizer_digest(b)


def test_missing_actual_with_expected_digest_raises(tmp_path):
    with pytest.raises(Exception):
        canonical.assert_tokenizer_compatible(
            "sha256:expected", actual_path=tmp_path / "absent.model"
        )


def test_mismatch_raises(tmp_path):
    a = tmp_path / "a.model"
    a.write_bytes(b"model-bytes-a")
    with pytest.raises(Exception):
        canonical.assert_tokenizer_compatible("sha256:deadbeef", actual_path=a)


def test_legacy_missing_expected_returns_unknown(tmp_path):
    assert (
        canonical.assert_tokenizer_compatible(None, actual_path=tmp_path / "absent.model")
        == "unknown"
    )


def test_corpus_strict_never_word_falls_back():
    from unittest.mock import patch

    from core.models import corpus

    fake_docs = [
        ("one-source", f"Document {i} describes cotton irrigation for local farms.")
        for i in range(60)
    ]
    with (
        patch.object(corpus, "_iter_agri_text_docs", return_value=fake_docs),
        patch.object(
            corpus,
            "SentencePieceDomainTokenizer",
            side_effect=RuntimeError("corrupt SP fixture"),
        ),
    ):
        with pytest.raises(RuntimeError):
            corpus.prepare_pretrain_data(block_size=32, require_canonical_sp=True)
        fallback = corpus.prepare_pretrain_data(block_size=32, require_canonical_sp=False)
        assert fallback["tokenizer_type"] == "word"


def test_sft_strict_never_word_falls_back(tmp_path):
    import json
    from unittest.mock import patch

    from factory.sft_18M_pro import SFTDataset

    rows = tmp_path / "sft.jsonl"
    rows.write_text(json.dumps({"question": "fixture question", "answer": "fixture answer with enough words"}) + "\n", encoding="utf-8")
    with patch.dict("sys.modules", {"sentencepiece": None}):
        with pytest.raises(RuntimeError, match="canonical SentencePiece"):
            SFTDataset(rows, require_canonical_sp=True)
