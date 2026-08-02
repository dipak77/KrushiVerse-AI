"""Phase B gold builder smoke tests (no GPU)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.data_ops.phase_b_gold_builder import (
    build_phase_b,
    keyword_coverage_ok,
    load_bulk_seeds,
    PHASE_B_DIR,
    OUT_TRAIN,
    OUT_HOLDOUT,
)


def test_seed_bulk30_has_30_and_keyword_coverage():
    seeds = load_bulk_seeds()
    assert len(seeds) == 30
    fails = []
    for s in seeds:
        ok = keyword_coverage_ok(
            {"answer": s["answer"], "expected_keywords": s.get("expected_keywords")},
            min_ratio=0.4,
        )
        if not ok:
            fails.append(s.get("bulk_id"))
    assert fails == [], f"Seed keyword gaps: {fails}"


def test_build_phase_b_mix_and_outputs():
    report = build_phase_b(target_agri=200, target_brand=40, seed=1, include_lake=False)
    assert OUT_TRAIN.exists()
    assert OUT_HOLDOUT.exists()
    assert report["counts"]["holdout_bulk30"] == 30
    assert report["counts"]["train_total"] >= 50
    # brand share roughly ~10-25% on small no-lake runs
    brand_pct = report["mix_pct"]["brand_identity_greeting_thanks"]
    assert brand_pct > 0
    # no weather domain
    assert "weather" not in report.get("domain_counts", {})
    # train lines parse
    n = 0
    with OUT_TRAIN.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                assert rec.get("phase") == "B"
                assert rec.get("instruction") or rec.get("question")
                assert rec.get("answer")
                n += 1
    assert n == report["counts"]["train_total"]
