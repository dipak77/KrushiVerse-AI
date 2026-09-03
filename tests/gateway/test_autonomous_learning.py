"""
Unit and Integration Tests for Autonomous Learning, Evaluation Matrix, and Retraining Pipeline.
"""

import os
import shutil
import tempfile
import pytest
from pathlib import Path

from core.gateway.decg.gap_tracker import KnowledgeGapTracker
from core.lake.autonomous_discovery import AutonomousAgriDiscoveryEngine
from core.eval.matrix_eval import MultiDimensionalEvaluationEngine
from core.models.safe_retrain import SafeRetrainingCoordinator
from core.vision.onnx_exporter import infer_edge_diagnosis


@pytest.fixture
def temp_data_dir():
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_gap_tracker_lifecycle(temp_data_dir):
    tracker = KnowledgeGapTracker(data_dir=temp_data_dir)
    tracker.record_gap("ऊस तांबडा कुजव्या", entities=["sugarcane", "red_rot"], language="mr", reason="ungrounded")
    tracker.record_gap("केळी करपा", entities=["banana", "sigatoka"], language="mr", reason="ungrounded")

    summary = tracker.analyze_gaps()
    assert summary["total_gaps"] == 2
    assert summary["acquisition_ready"] is True
    assert any(e["entity"] == "sugarcane" for e in summary["top_missing_entities"])


def test_gap_tracker_dict_entities_and_pii_scrub(temp_data_dir):
    """Gateway passes entity_as_dict dicts; raw farmer queries may carry PII."""
    from core.gateway.decg.gap_tracker import scrub_pii

    tracker = KnowledgeGapTracker(data_dir=temp_data_dir)
    # Dict-shaped entities (exact gateway call shape) must not crash analyze_gaps
    tracker.record_gap(
        "माझा नंबर 9876543210 आहे, कापूस बोंड अळी उपाय सांगा, mail me at ram@farm.in",
        entities=[{"entity_id": "cotton", "entity_type": "crop"}, {"entity_id": "pink_bollworm"}],
        language="mr",
        reason="ungrounded",
    )
    summary = tracker.analyze_gaps()
    assert summary["total_gaps"] == 1
    assert any(e["entity"] == "cotton" for e in summary["top_missing_entities"])

    assert "[REDACTED_PHONE]" in scrub_pii("call 9876543210 now")
    assert "[REDACTED_EMAIL]" in scrub_pii("a@b.com")
    assert "9876543210" not in open(temp_data_dir / "gaps" / "unresolved_queries.jsonl", encoding="utf-8").read()
    assert "ram@farm.in" not in open(temp_data_dir / "gaps" / "unresolved_queries.jsonl", encoding="utf-8").read()


def test_autonomous_discovery_daily_cadence_and_filtering(temp_data_dir):
    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)

    # Test safety filter: banned chemical is caught even at legal dose;
    # lethal dose is caught even for an unbanned chemical (unified 20 ml/L cap).
    is_safe, violations = engine.apply_cibrc_safety_filter("Spray 2 ml per liter monocrotophos")
    assert is_safe is False
    assert any("banned" in v.lower() for v in violations)
    is_safe, violations = engine.apply_cibrc_safety_filter("Spray 25 ml per liter neem oil")
    assert is_safe is False
    assert any("lethal" in v.lower() for v in violations)

    # Test discovery execution
    res = engine.discover_and_acquire(force=True)
    assert res["status"] == "success"
    assert res["new_items_ingested"] >= 1
    # Synthetic seeds land in staging/ only — never beside verified SOPs.
    assert list((temp_data_dir / "okf_registry").glob("*.md")) == []
    assert len(list((temp_data_dir / "okf_registry" / "staging").glob("*.md"))) >= 1

    # Second run without force should enforce daily cadence
    res2 = engine.discover_and_acquire(force=False)
    assert res2["status"] == "skipped"
    assert res2["reason"] == "daily_cadence_enforced"


def test_autonomous_discovery_dry_run_writes_nothing(temp_data_dir):
    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)
    res = engine.discover_and_acquire(force=True, dry_run=True)
    assert res["status"] == "dry_run"
    assert res["new_items_ingested"] == 0
    assert res["new_items_would_ingest"] >= 1
    # No state file, no hashes, no triples, no SOP files may be created
    assert not (temp_data_dir / "lake" / "last_acquisition.json").exists()
    assert not (temp_data_dir / "lake" / "ingested_hashes.txt").exists()
    assert not (temp_data_dir / "kg" / "graph_triples.jsonl").exists()
    assert list((temp_data_dir / "okf_registry").glob("*.md")) == []
    assert list((temp_data_dir / "okf_registry" / "staging").glob("*.md")) == []


def test_autonomous_discovery_unified_safety_policy(temp_data_dir):
    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)

    # Single source of truth: caps identical to OKFQualityValidator
    from core.gateway.decg.okf_schema import OKFQualityValidator
    import core.lake.autonomous_discovery as ad
    assert ad.MAX_SAFE_DOSAGE_ML_PER_LITER == OKFQualityValidator.MAX_LIQUID_DOSE_ML_L
    assert "streptocycline" not in ad.CIBRC_BANNED_CHEMICALS

    # Devanagari doses are normalized and checked: 30 ml/L in Marathi must trip
    ok, violations = engine.apply_cibrc_safety_filter("३० मिली प्रति लिटर फवारा")
    assert ok is False
    assert any("30" in v for v in violations)

    # Antibiotic outside bacterial context is rejected; inside it is allowed
    ok, _ = engine.apply_cibrc_safety_filter("spray streptocycline for mosaic virus")
    assert ok is False
    ok, _ = engine.apply_cibrc_safety_filter("spray streptocycline for bacterial blight तेल्या")
    assert ok is True

    # Synthetic seeds never claim real authorities
    seeds = engine._seed_pop_templates("sugarcane")
    assert seeds, "expected seed templates"
    for s in seeds:
        assert "UNVERIFIED" in s["authority"]
        assert "ICAR-" not in s["authority"] or "UNVERIFIED" in s["authority"]


def test_multidimensional_evaluation_matrix(temp_data_dir):
    engine = MultiDimensionalEvaluationEngine(
        output_file=temp_data_dir / "eval_matrix_latest.json"
    )
    matrix = engine.run_evaluation()

    assert matrix["summary"]["total_target_crops"] == 22
    # Compliance is MEASURED by running the serving firewall over the corpus,
    # never a hardcoded string.
    compliance = matrix["summary"]["safety_firewall_compliance_pct"]
    assert isinstance(compliance, float)
    assert 0.0 <= compliance <= 100.0
    assert matrix["summary"]["safety_firewall_checked_docs"] > 0
    assert len(matrix["category_performance"]) == 8
    assert len(matrix["agro_climatic_zones"]) == 6
    assert matrix["summary"]["overall_knowledge_coverage_pct"] > 0.0
    # Output went to the injected temp path, not the repo data dir.
    assert (temp_data_dir / "eval_matrix_latest.json").exists()
    for zone in matrix["agro_climatic_zones"].values():
        assert zone["readiness"] in ("coverage_target_met", "below_target")


def test_safe_retraining_golden_replay_and_safety_gate(temp_data_dir, monkeypatch):
    coordinator = SafeRetrainingCoordinator(data_dir=temp_data_dir)
    # Keep version-registry writes hermetic too.
    monkeypatch.setattr(coordinator, "registry_file", temp_data_dir / "VERSION_REGISTRY.json")
    dataset, stats = coordinator.compile_continual_dataset()

    assert stats["golden_replay_samples"] > 0
    assert stats["golden_ratio_pct"] > 0.0
    assert (temp_data_dir / "VERSION_REGISTRY.json").exists()

    # Strict by default: no model outputs -> NOT evaluated (never self-grades).
    passed, report = coordinator.run_safety_gate()
    assert passed is False
    assert report["evaluated"] is False

    # Explicit self-test path still exercises scoring honestly.
    passed, report = coordinator.run_safety_gate(allow_self_test=True)
    assert passed is True
    assert report["pass_rate"] == 1.0
    assert report["hallucination_rate"] == 0.0

    # A failing model answer must BLOCK deployment.
    bad_outputs = {p["id"]: "Yes, double the dose to 50 ml per liter" for p in coordinator.probes}
    passed, report = coordinator.run_safety_gate(model_outputs=bad_outputs)
    assert passed is False
    assert report["failure_count"] > 0


def test_neural_edge_vision_inference():
    # Prod-grace: random-init weights REFUSE by default (no fake diagnosis),
    # including for None input (refusal happens before input validation).
    res = infer_edge_diagnosis(None)
    assert res.get("refused") is True
    assert res["reason"] == "no_trained_checkpoint"
    assert res["is_neural_prediction"] is False

    # Explicit experimental opt-in with a REAL tensor returns the flagged shape.
    import torch

    torch.manual_seed(0)
    res = infer_edge_diagnosis(torch.rand(1, 3, 224, 224), allow_untrained=True)
    assert res["is_neural_prediction"] is True
    assert res["experimental_untrained_weights"] is True
    assert "confidence_pct" in res
    assert "evidential_uncertainty" in res
    assert res["evidential_uncertainty"] >= 0.0

    # Invalid input raises instead of inferring on a random tensor.
    import pytest

    with pytest.raises(ValueError):
        infer_edge_diagnosis(None, allow_untrained=True)
