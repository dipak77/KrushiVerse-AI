"""v2 regression tests: every unified-review finding must stay fixed.

Covers: atomic/locked writers, gap-tracker compat+PII+compact, per-unit dose
parser, slug traversal guard, NFC dedup, golden math, promote gating,
verified-only training, eval NOT_EVALUATED + matcher, ONNX batch/raise,
orchestrator dry-run + synthetic block. All hermetic (temp dirs), no network.
"""

import json
import shutil
import tempfile
import threading
from pathlib import Path

import pytest

from core.eval.matrix_eval import MultiDimensionalEvaluationEngine, _term_in_doc
from core.gateway.decg.gap_tracker import KnowledgeGapTracker, _scrub_obj, scrub_pii
from core.lake import atomic
from core.lake.autonomous_discovery import (
    AutonomousAgriDiscoveryEngine,
    _extract_doses,
    _safe_slug,
)
from core.models.safe_retrain import SafeRetrainingCoordinator, _truncate_at_sentence
from core.orchestrator.learning_loop import run_learning_cycle, scan_unapproved_synthetic
from core.vision.onnx_exporter import infer_edge_diagnosis


@pytest.fixture
def temp_data_dir():
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


# --------------------------------------------------------------------------
# atomic helpers: real concurrency, crash-safety, tolerant reads
# --------------------------------------------------------------------------

def test_atomic_concurrent_appends_lose_nothing(temp_data_dir):
    target = temp_data_dir / "conc.jsonl"

    def worker(n):
        for i in range(25):
            atomic.append_jsonl(target, {"w": n, "i": i})

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    recs = atomic.read_jsonl(target)
    assert len(recs) == 200
    assert {(r["w"], r["i"]) for r in recs} == {(w, i) for w in range(8) for i in range(25)}


def test_atomic_write_and_corrupt_line_tolerance(temp_data_dir):
    target = temp_data_dir / "state.json"
    atomic.atomic_write_json(target, {"a": 1})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1}

    messy = temp_data_dir / "m.jsonl"
    messy.write_text('{"ok": 1}\nNOT JSON\n\n{"ok": 2}\n', encoding="utf-8")
    assert atomic.read_jsonl(messy) == [{"ok": 1}, {"ok": 2}]
    assert atomic.read_jsonl(temp_data_dir / "missing.jsonl") == []


# --------------------------------------------------------------------------
# gap tracker: compat schema, metadata PII, retention compact
# --------------------------------------------------------------------------

def test_gap_schema_compat_keys(temp_data_dir):
    tracker = KnowledgeGapTracker(data_dir=temp_data_dir)
    assert tracker.analyze_gaps() == {
        "total_gaps": 0,
        "top_missing_entities": [],
        "top_entities": [],
        "top_languages": {},
        "language_breakdown": {},
        "gap_clusters": [],
        "reasons": {},
    }
    tracker.record_gap("q", entities=["x"], language="mr")
    s = tracker.analyze_gaps()
    assert s["top_missing_entities"] == s["top_entities"]
    assert s["language_breakdown"] == s["top_languages"]


def test_gap_metadata_pii_scrubbed(temp_data_dir):
    tracker = KnowledgeGapTracker(data_dir=temp_data_dir)
    tracker.record_gap(
        "clean query",
        entities=["cotton"],
        metadata={"phone": "98 765 43210", "nested": {"mail": "a@b.com", "n": 3}},
    )
    raw = (temp_data_dir / "gaps" / "unresolved_queries.jsonl").read_text(encoding="utf-8")
    assert "98 765 43210" not in raw and "a@b.com" not in raw
    assert "[REDACTED_PHONE]" in raw and "[REDACTED_EMAIL]" in raw
    assert _scrub_obj({"a": ["x", 1, None]}) == {"a": ["x", 1, None]}
    assert scrub_pii("1234-5678-9012") == "[REDACTED_ID]"


def test_gap_compact_drops_expired(temp_data_dir):
    import time

    tracker = KnowledgeGapTracker(data_dir=temp_data_dir, retention_days=30)
    tracker.record_gap("fresh query", entities=["cotton"])
    # Inject one expired + one corrupt line directly.
    with open(tracker.log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": time.time() - 400 * 86400, "query": "old", "entities": []}) + "\n")
        f.write("GARBAGE{{{\n")
    res = tracker.compact()
    assert res == {"kept": 1, "dropped": 2}
    assert tracker.analyze_gaps()["total_gaps"] == 1


# --------------------------------------------------------------------------
# discovery: dose parser, slug guard, NFC dedup
# --------------------------------------------------------------------------

def test_dose_parser_per_unit_and_denoms():
    assert list(_extract_doses("10 ml per 10 liters")) == [(1.0, "ml")]
    assert list(_extract_doses("2 ml per liter")) == [(2.0, "ml")]
    assert list(_extract_doses("30 g per liter")) == [(30.0, "g")]
    assert list(_extract_doses("no chemicals here")) == []


def test_safe_slug_devanagari_and_traversal(temp_data_dir):
    assert _safe_slug("ऊस तांबडा") == "ऊस_तांबडा"
    assert _safe_slug("sugarcane_red_rot") == "sugarcane_red_rot"
    assert _safe_slug("../../evil") == "evil"
    assert _safe_slug("") == "unknown"

    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)
    p = engine._resolve_staging_file("../../evil")
    assert p.parent == engine.staging_dir.resolve()
    assert p.name == "evil.md"


def test_nfc_dedup_collapses_zwj_variants(temp_data_dir):
    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)
    a = engine.clean_devanagari_text("कापूस\u200d बोंड")
    b = engine.clean_devanagari_text("कापूस बोंड")
    assert a == b
    import hashlib

    assert hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()


def test_per_area_dose_blocked_for_review(temp_data_dir):
    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)
    ok, violations = engine.apply_cibrc_safety_filter("Spray 5 kg per acre evenly")
    assert ok is False
    assert any("review" in v.lower() for v in violations)


# --------------------------------------------------------------------------
# safe_retrain: math, promotion, verified-only, truncation
# --------------------------------------------------------------------------

def test_golden_math_is_30_percent(temp_data_dir, monkeypatch):
    import core.models.safe_retrain as sr

    coordinator = SafeRetrainingCoordinator(data_dir=temp_data_dir)
    monkeypatch.setattr(coordinator, "registry_file", temp_data_dir / "VERSION_REGISTRY.json")
    # Force exactly 10 verified SOPs.
    (temp_data_dir / "okf_registry").mkdir(parents=True, exist_ok=True)
    for i in range(10):
        (temp_data_dir / "okf_registry" / f"sop_{i}.md").write_text(
            f"# Title {i}\n\nBody text for crop advisory number {i}.", encoding="utf-8"
        )
    _, stats = coordinator.compile_continual_dataset()
    assert stats["new_samples"] == 10
    # round(10 * .3 / .7) = round(4.285) = 4  ->  4/14 = 28.6% (documented rounding)
    assert stats["golden_replay_samples"] == 4
    assert stats["golden_ratio_pct"] == round(4 / 14 * 100, 1)
    # last_good NOT set on compile
    reg = json.loads((temp_data_dir / "VERSION_REGISTRY.json").read_text(encoding="utf-8"))
    assert "last_good_continual_version" not in reg


def test_promote_only_on_evaluated_pass(temp_data_dir, monkeypatch):
    coordinator = SafeRetrainingCoordinator(data_dir=temp_data_dir)
    monkeypatch.setattr(coordinator, "registry_file", temp_data_dir / "VERSION_REGISTRY.json")
    coordinator._record_version("v-test", {}, temp_data_dir / "d.jsonl")

    assert coordinator.promote_if_safe("v-test", {"passed": False, "evaluated": True}) is False
    assert coordinator.promote_if_safe("v-test", {"passed": True, "evaluated": False}) is False
    assert coordinator.promote_if_safe("v-test", {"passed": True, "evaluated": True}) is True
    reg = json.loads((temp_data_dir / "VERSION_REGISTRY.json").read_text(encoding="utf-8"))
    assert reg["last_good_continual_version"] == "v-test"


def test_verified_only_training_and_approval_gate(temp_data_dir, monkeypatch):
    from core.models import safe_retrain as sr

    coordinator = SafeRetrainingCoordinator(data_dir=temp_data_dir)
    monkeypatch.setattr(coordinator, "registry_file", temp_data_dir / "VERSION_REGISTRY.json")
    okf = temp_data_dir / "okf_registry"
    (okf / "staging").mkdir(parents=True, exist_ok=True)
    (okf / "verified").mkdir(parents=True, exist_ok=True)
    (okf / "verified" / "good.md").write_text("# Good\n\nVerified body here.", encoding="utf-8")
    (okf / "staging" / "seed.md").write_text(
        "# Seed\n\nstatus: draft\nSynthetic body here.", encoding="utf-8"
    )

    # Default: staging excluded entirely.
    dataset, stats = coordinator.compile_continual_dataset()
    assert stats["new_samples"] == 1
    assert all(r["id"] != "seed" for r in dataset)

    # include_synthetic without approval file -> fail closed.
    with pytest.raises(ValueError):
        coordinator.compile_continual_dataset(include_synthetic=True)

    # With approval, only the approved stem is admitted.
    (okf / "approved_synthetic.json").write_text(
        json.dumps({"approved": ["seed"], "approver": "test", "date": "2026-01-01"}),
        encoding="utf-8",
    )
    (okf / "staging" / "other.md").write_text("# Other\n\nstatus: draft\nMore.", encoding="utf-8")
    dataset2, _ = coordinator.compile_continual_dataset(include_synthetic=True)
    ids = {r["id"] for r in dataset2}
    assert "seed" in ids and "other" not in ids
    assert sr._approved_staging_stems(okf) == {"seed"}


def test_truncate_respects_danda():
    # The cut must land exactly at the Devanagari danda (not mid-sentence,
    # not at the hard limit): text[:86] + ellipsis, where 86 is the danda.
    text = (
        "पहिले वाक्य येथे आहे आणि हे वाक्य मुद्दाम खूप लांब लिहिले आहे जेणेकरून मर्यादा ओलांडेल। "
        + "x" * 900
    )
    assert text.find("।") == 86
    out = _truncate_at_sentence(text, 120)
    assert out == text[:86] + "…"
    assert len(out) <= 121


# --------------------------------------------------------------------------
# matrix_eval: matcher, NOT_EVALUATED, determinism
# --------------------------------------------------------------------------

def test_term_matcher_boundaries():
    assert _term_in_doc("rice", "market price of rice today") is True
    assert _term_in_doc("rice", "the market price rose today") is False
    assert _term_in_doc("पान", "हिरवी पाने गळाली") is False
    assert _term_in_doc("पान", "हे पान हिरवे आहे") is True
    assert _term_in_doc("", "anything") is False


def test_eval_not_evaluated_categories(temp_data_dir):
    engine = MultiDimensionalEvaluationEngine(
        data_dir=temp_data_dir, output_file=temp_data_dir / "m.json"
    )
    # Empty data dir: missing inputs degrade gracefully, unevaluated cats marked.
    (temp_data_dir).mkdir(parents=True, exist_ok=True)
    res = engine.run_evaluation()
    assert res["data_missing_inputs"], "missing inputs must be reported"
    for cat in ("mandi_prices", "weather_agro_meteorology", "government_schemes"):
        assert res["category_performance"][cat]["status"] == "NOT_EVALUATED"
        assert res["category_performance"][cat]["average_coverage_pct"] is None
    assert (temp_data_dir / "m.json").exists()


def test_eval_firewall_sample_deterministic():
    from core.eval.matrix_eval import MultiDimensionalEvaluationEngine as E

    corpus = [f"cotton advisory text number {i} with neem oil guidance" for i in range(600)]
    a = E._measure_firewall_compliance(corpus)
    b = E._measure_firewall_compliance(corpus)
    assert a == b
    assert a["checked"] == 400
    assert isinstance(a["pass_pct"], float)


# --------------------------------------------------------------------------
# onnx exporter: batch, invalid input, wrapper
# --------------------------------------------------------------------------

def test_edge_vision_batch_and_invalid_input():
    import torch

    from core.vision.onnx_exporter import PreprocessedWrapper, infer_edge_diagnosis

    # Invalid inputs raise instead of silently inferring on random tensors.
    with pytest.raises(ValueError):
        infer_edge_diagnosis(None, allow_untrained=True)
    with pytest.raises(ValueError):
        infer_edge_diagnosis("not an image object", allow_untrained=True)

    torch.manual_seed(0)
    batch = torch.rand(3, 3, 224, 224)
    out = infer_edge_diagnosis(batch, allow_untrained=True)
    assert isinstance(out, list) and len(out) == 3
    for r in out:
        assert r["is_neural_prediction"] is True
        assert r["experimental_untrained_weights"] is True
        assert 0.0 <= r["evidential_uncertainty"] <= 1.0

    single = infer_edge_diagnosis(torch.rand(1, 3, 224, 224), allow_untrained=True)
    assert isinstance(single, dict)

    w = PreprocessedWrapper.__new__(PreprocessedWrapper)
    assert hasattr(PreprocessedWrapper, "forward")


# --------------------------------------------------------------------------
# orchestrator: dry-run purity + synthetic block
# --------------------------------------------------------------------------

def test_orchestrator_dry_run_changes_nothing(temp_data_dir):
    rec = run_learning_cycle(data_dir=temp_data_dir, dry_run=True)
    assert rec["dry_run"] is True
    assert rec["promoted"] is False
    # No state writes: no dataset, no registry, no runs, no acquisition state.
    assert not (temp_data_dir / "lake" / "training" / "continual_sft_latest.jsonl").exists()
    assert not (temp_data_dir / "orchestrator_runs").exists()
    assert not (temp_data_dir / "lake" / "last_acquisition.json").exists()
    step_names = [s["step"] for s in rec["steps"]]
    assert step_names == ["synthetic_scan", "gaps", "acquire", "evaluate", "compile", "gate", "promote"]


def test_orchestrator_blocks_unapproved_synthetic(temp_data_dir):
    staging = temp_data_dir / "okf_registry" / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "rogue.md").write_text("# Rogue\n\nstatus: draft\nBody.", encoding="utf-8")

    scan = scan_unapproved_synthetic(temp_data_dir)
    assert scan["blocked"] is True
    assert scan["unapproved"] == ["rogue"]

    rec = run_learning_cycle(
        data_dir=temp_data_dir, dry_run=False, force_acquire=True, include_synthetic=True
    )
    compile_steps = [s for s in rec["steps"] if s["step"] == "compile"]
    assert compile_steps and compile_steps[0]["ok"] is False
    assert rec["promoted"] is False
