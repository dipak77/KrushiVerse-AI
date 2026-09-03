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


def test_autonomous_discovery_daily_cadence_and_filtering(temp_data_dir):
    engine = AutonomousAgriDiscoveryEngine(data_dir=temp_data_dir)

    # Test safety filter with lethal dose
    is_safe, violations = engine.apply_cibrc_safety_filter("Spray 15 ml per liter monocrotophos")
    assert is_safe is False
    assert any("banned" in v.lower() for v in violations)
    assert any("lethal" in v.lower() for v in violations)

    # Test discovery execution
    res = engine.discover_and_acquire(force=True)
    assert res["status"] == "success"
    assert res["new_items_ingested"] >= 1

    # Second run without force should enforce daily cadence
    res2 = engine.discover_and_acquire(force=False)
    assert res2["status"] == "skipped"
    assert res2["reason"] == "daily_cadence_enforced"


def test_multidimensional_evaluation_matrix():
    engine = MultiDimensionalEvaluationEngine()
    matrix = engine.run_evaluation()

    assert matrix["summary"]["total_target_crops"] == 22
    assert matrix["summary"]["safety_firewall_compliance"] == "100.0%"
    assert len(matrix["category_performance"]) == 8
    assert len(matrix["agro_climatic_zones"]) == 6
    assert matrix["summary"]["overall_knowledge_coverage_pct"] > 0.0


def test_safe_retraining_golden_replay_and_safety_gate():
    coordinator = SafeRetrainingCoordinator()
    dataset, stats = coordinator.compile_continual_dataset()

    assert stats["golden_replay_samples"] > 0
    assert stats["golden_ratio_pct"] > 0.0

    passed, report = coordinator.run_safety_gate()
    assert passed is True
    assert report["pass_rate"] == 1.0
    assert report["hallucination_rate"] == 0.0


def test_neural_edge_vision_inference():
    res = infer_edge_diagnosis(None)  # Uses dummy tensor
    assert res["is_neural_prediction"] is True
    assert "confidence_pct" in res
    assert "evidential_uncertainty" in res
    assert res["evidential_uncertainty"] >= 0.0
