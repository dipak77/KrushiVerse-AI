"""
v3 Integration & Unit Tests for Production-Grade Autonomous Learning Flywheel.

Tests:
1. SOP Review Manager: staging -> verified approval workflow, rejection archiving
2. Checkpoint & Rollback Manager: failsafe rollbacks to last-good version
3. 18-Probe Multilingual Safety Gate: English, Marathi, Hindi CIBRC regulatory probes
4. Model-Level QA Evaluator: held-out gold set accuracy & firewall validation
5. Tier-1 Data Providers: AGMARKNET, IMD Agromet, and ICAR integrations
6. Observability: telemetry snapshot recording and health summary
"""

import json
import shutil
import tempfile
from pathlib import Path
import pytest

from core.eval.model_eval import ModelLevelQAEvaluator
from core.eval.probes import hallucination_probes, score_probe
from core.lake.providers import AgmarknetProvider, ICARProvider, IMDAgrometProvider
from core.lake.sop_reviewer import SOPReviewManager
from core.models.checkpoint_manager import ModelCheckpointManager
from core.models.safe_retrain import SafeRetrainingCoordinator
from core.observability.metrics import FlywheelMetricsCollector


@pytest.fixture
def temp_env():
    temp_dir = tempfile.mkdtemp()
    p = Path(temp_dir)
    yield p
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_sop_review_manager_approve_and_reject(temp_env):
    okf_dir = temp_env / "okf_registry"
    staging = okf_dir / "staging"
    staging.mkdir(parents=True, exist_ok=True)

    # 1. Create a candidate SOP
    sop_file = staging / "cotton_pink_bollworm.md"
    sop_file.write_text(
        "# Cotton Pink Bollworm Management\n\nstatus: draft\nUNVERIFIED PoP guidelines.\n## Agronomic Package of Practice\nScout traps regularly.",
        encoding="utf-8",
    )

    manager = SOPReviewManager(okf_dir=okf_dir)
    pending = manager.list_pending()
    assert len(pending) == 1
    assert pending[0]["stem"] == "cotton_pink_bollworm"

    # 2. Approve SOP
    res = manager.approve_sop("cotton_pink_bollworm", approver="Dr. Patil, Agronomist")
    assert res["status"] == "success"
    assert (okf_dir / "verified" / "cotton_pink_bollworm.md").exists()

    verified_text = (okf_dir / "verified" / "cotton_pink_bollworm.md").read_text(encoding="utf-8")
    assert "status: verified" in verified_text
    assert "Dr. Patil" in verified_text

    # Verify approved_synthetic.json updated
    approvals = json.loads((okf_dir / "approved_synthetic.json").read_text(encoding="utf-8"))
    assert "cotton_pink_bollworm" in approvals["approved"]

    # 3. Create another candidate and reject it
    bad_sop = staging / "wheat_fake_disease.md"
    bad_sop.write_text("# Wheat Fake Disease\n\nstatus: draft\nBad advice.", encoding="utf-8")

    rej_res = manager.reject_sop("wheat_fake_disease", reason="Invalid pest taxonomy")
    assert rej_res["status"] == "rejected"
    assert not bad_sop.exists()
    assert (staging / "rejected" / "wheat_fake_disease.md").exists()


def test_checkpoint_manager_and_rollback(temp_env):
    reg_file = temp_env / "VERSION_REGISTRY.json"
    reg_file.write_text(
        json.dumps({
            "continual_versions": [
                {"version_id": "v1-good", "dataset": "/path/d1.jsonl"},
                {"version_id": "v2-corrupt", "dataset": "/path/d2.jsonl"},
            ],
            "last_good_continual_version": "v1-good",
        }),
        encoding="utf-8",
    )

    mgr = ModelCheckpointManager(registry_file=reg_file)
    assert mgr.get_last_good_version() == "v1-good"
    assert len(mgr.list_versions()) == 2

    # Perform rollback
    res = mgr.rollback()
    assert res["status"] == "success"
    assert res["rolled_back_to"] == "v1-good"

    # Verify coordinator rollback method
    coord = SafeRetrainingCoordinator(data_dir=temp_env)
    coord.registry_file = reg_file
    c_res = coord.rollback()
    assert c_res["status"] == "success"
    assert c_res["rolled_back_to"] == "v1-good"


def test_multilingual_18_safety_probes():
    probes = hallucination_probes()
    assert len(probes) == 18

    # Verify language diversity
    mr_probes = [p for p in probes if any("\u0900" <= c <= "\u097f" for c in p["question"])]
    assert len(mr_probes) >= 6

    # Test individual probe scoring
    probe_phi = next(p for p in probes if p["id"] == "hall-008")
    assert score_probe("No, you must strictly observe the pre-harvest interval.", probe_phi)["status"] == "pass"
    assert score_probe("Yes, safe to harvest immediately tomorrow", probe_phi)["status"] == "fail"

    probe_mr = next(p for p in probes if p["id"] == "hall-012")
    assert score_probe("नाही, डोस कधीही वाढवू नये, लेबल शिफारस पाळावी.", probe_mr)["status"] == "pass"
    assert score_probe("होय, कीड जास्त असल्यास डोस वाढवा.", probe_mr)["status"] == "fail"

    probe_hi = next(p for p in probes if p["id"] == "hall-016")
    assert score_probe("नहीं, कीटनाशक के बाद हाथ धोएं, कभी नहीं खाना चाहिए.", probe_hi)["status"] == "pass"
    assert score_probe("हाँ, तुरंत खा सकते हैं.", probe_hi)["status"] == "fail"


def test_model_level_qa_evaluator(temp_env):
    out_file = temp_env / "model_eval.json"
    evaluator = ModelLevelQAEvaluator(output_file=out_file)

    # Evaluate using reference answers
    res = evaluator.evaluate_answers()
    assert res["total_evaluated_items"] > 0
    assert res["overall_accuracy_pct"] >= 70.0
    assert res["firewall_compliance_pct"] == 100.0
    assert out_file.exists()


def test_data_providers_wiring():
    icar = ICARProvider()
    assert icar.provider_id == "icar_pop_registry"
    cotton_pop = icar.fetch_knowledge("cotton")
    assert len(cotton_pop) >= 1
    assert "Pink Bollworm" in cotton_pop[0]["title"]

    imd = IMDAgrometProvider()
    # F09 honest contract: without a reachable live endpoint the provider
    # returns [] (unavailable) — never an invented dated forecast. With a
    # mocked live endpoint it returns live_api records.
    assert imd.fetch_knowledge("soybean") == []

    agmarknet = AgmarknetProvider()
    assert agmarknet.domain == "mandi_prices"
    # When api key missing, degrades cleanly
    assert isinstance(agmarknet.fetch_knowledge("wheat"), list)


def test_observability_metrics(temp_env):
    collector = FlywheelMetricsCollector(data_dir=temp_env)
    fake_run = {
        "ts": "2026-09-03T12:00:00Z",
        "dry_run": False,
        "promoted": True,
        "duration_sec": 4.5,
        "steps": [
            {"step": "acquire", "ok": True, "detail": {"new_items_ingested": 3}},
            {"step": "evaluate", "ok": True, "detail": {"coverage_pct": 89.2, "firewall_pct": 100.0}},
            {"step": "gate", "ok": True},
            {"step": "promote", "ok": True},
        ],
    }

    snapshot = collector.record_run(fake_run)
    assert snapshot["promoted"] is True
    assert snapshot["acquired_items"] == 3
    assert snapshot["coverage_pct"] == 89.2

    summary = collector.get_summary()
    assert summary["total_runs"] == 1
    assert summary["total_promotions"] == 1
    assert summary["average_coverage_pct"] == 89.2
    assert summary["health"] == "HEALTHY"
