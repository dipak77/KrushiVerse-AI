"""F16/R7 regression: protected release-eval content never enters training.

Hermetic fixtures plus one integration check against the real committed
release-eval file (fast: gram-index build over ~8k rows).
"""

import json
from pathlib import Path

from factory.learning.eval_holdout import (
    filter_eval_overlap,
    is_eval_overlap,
    load_holdout,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GAPMIX = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"


def _holdout(tmp_path: Path) -> dict:
    p = tmp_path / "eval.jsonl"
    p.write_text(
        json.dumps(
            {
                "question": "How should cotton be irrigated during flowering?",
                "answer": "Maintain steady soil moisture with drip lines in place.",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return load_holdout(str(p))


def test_exact_eval_question_is_overlap(tmp_path):
    hold = _holdout(tmp_path)
    assert is_eval_overlap(
        "How should cotton be irrigated during flowering?",
        "something else entirely here",
        holdout=hold,
    )


def test_paraphrase_with_shared_span_is_overlap(tmp_path):
    hold = _holdout(tmp_path)
    assert is_eval_overlap(
        "Please tell me how should cotton be irrigated during flowering season now",
        "unrelated answer text here",
        holdout=hold,
    )


def test_topical_but_distinct_is_not_overlap(tmp_path):
    hold = _holdout(tmp_path)
    assert not is_eval_overlap(
        "Wheat rust treatment with sulphur dust in winter",
        "Spray sulphur at dawn for best results here",
        holdout=hold,
    )


def test_filter_splits_records(tmp_path):
    hold = _holdout(tmp_path)
    recs = [
        {"question": "How should cotton be irrigated during flowering?", "answer": "x"},
        {"question": "Onion seed rate for rabi season planting work", "answer": "y"},
    ]
    kept, dropped = filter_eval_overlap(recs, holdout=hold)
    assert len(kept) == 1 and len(dropped) == 1


def test_real_gapmix_row_is_overlap():
    if not GAPMIX.exists():
        return
    row = json.loads(GAPMIX.read_text(encoding="utf-8").splitlines()[0])
    assert is_eval_overlap(row.get("question", ""), row.get("answer", ""))


def test_delta_drops_eval_overlapping_correction(tmp_path, monkeypatch):
    if not GAPMIX.exists():
        return
    from unittest.mock import patch

    import factory.learning.reviewers as reviewers_mod
    from factory.learning import delta

    (tmp_path / "reviewers.json").write_text(
        json.dumps(
            {
                "auth_mode": "registry_allowlist",
                "reviewers": {"agro-x": {"role": "agronomist"}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("KRUSHI_REVIEWERS", str(tmp_path / "reviewers.json"))
    reviewers_mod.load_registry.cache_clear()
    try:
        row = json.loads(GAPMIX.read_text(encoding="utf-8").splitlines()[0])
        fb = [
            {
                "id": "trap1",
                "query": row.get("question", ""),
                "answer": "farmer rejected text here, long enough",
                "rating": 1,
                "correction": "An expert reviewed correction long enough for gates.",
                "reviewer": "agro-x",
                "evidence": "https://icar.gov.in/e",
                "consent_training": True,
            }
        ]
        with (
            patch.object(delta, "list_feedback", return_value=fb),
            patch.object(delta, "mark_used", side_effect=lambda ids: len(ids)),
        ):
            r = delta.build_sft_delta(
                min_rows=1,
                max_rows=10,
                include_gold_sample=0,
                mark_feedback_used=True,
                out_name="test_holdout_trap.jsonl",
                enforce_min_rows=False,
            )
    finally:
        reviewers_mod.load_registry.cache_clear()
    assert r["eval_overlap_dropped"] == 1
    assert r["n_records"] == 0
    assert r["feedback_marked"] == 0


def test_corpus_families_unify_copies_and_variants():
    from core.models.corpus import _cluster_families

    texts = [
        "Cotton irrigation needs steady moisture during flowering stage today.",
        "Cotton irrigation needs steady moisture during flowering stage today.",
        "Cotton irrigation needs steady moisture during flowering stage now.",
        "Wheat rust appears as orange pustules on leaves in humid weather.",
    ]
    srcs = ["corpus:a", "corpus:b", "kb:crops", "kb:other"]
    fams, info = _cluster_families(srcs, texts)
    assert fams[0] == fams[1] == fams[2]
    assert fams[3] != fams[0]
    assert not info["degraded_verification_cap"]


def test_corpus_holdout_drops_planted_leak():
    if not GAPMIX.exists():
        return
    from unittest.mock import patch

    from core.models import corpus

    row = json.loads(GAPMIX.read_text(encoding="utf-8").splitlines()[0])
    docs = [
        (f"src{i % 5}", f"Advisory {i} about crop management and soil health.")
        for i in range(60)
    ]
    docs.append(("kb:fileA", row.get("question", "")))
    with patch.object(corpus, "_iter_agri_text_docs", return_value=docs):
        d = corpus.prepare_pretrain_data(
            block_size=16, seed=7, require_canonical_sp=False, max_qa=100000
        )
    assert d["held_out_dropped"] >= 1
