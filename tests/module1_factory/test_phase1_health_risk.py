"""Phase 1 Acceptance Tests — Machine Health Monitor, Risk Manager, and Audit Watcher."""

import json
from pathlib import Path
import pytest

from factory.health_monitor import HealthMonitor, get_current_health
from factory.risk_manager import RiskManager
from factory.audit_watcher import AuditWatcher, get_current_audit_snapshot

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_health_monitor_execution():
    monitor = HealthMonitor(target_vram_budget_mb=3600)
    health = monitor.update_state()

    assert "timestamp" in health
    assert health["status"] in {"HEALTHY", "WARNING", "CRITICAL"}
    assert "vram_budget_safe" in health
    assert "gpu" in health
    assert "system" in health

    health_file = REPO_ROOT / "factory" / "state" / "health.json"
    assert health_file.exists()

    disk_data = get_current_health()
    assert disk_data["target_vram_budget_mb"] == 3600


def test_risk_manager_oom_prediction():
    rm = RiskManager(max_vram_mb=3600)

    # 18M Pro configuration prediction
    est = rm.predict_vram_mb(params_count=18120000, batch_size=8, block_size=1024, n_embd=320)
    assert 500.0 <= est <= 1500.0, f"Expected 18M VRAM prediction ~629MB, got {est}"

    # Risk level low evaluation
    risk_low = rm.evaluate_vram_risk(current_used_mb=700, est_task_mb=629.12)
    assert risk_low["risk_level"] == "LOW"
    assert risk_low["recommended_action"] == "CONTINUE"
    assert risk_low["suggested_batch_size"] == 8

    # High VRAM trigger evaluation (auto-reduce batch)
    risk_high = rm.evaluate_vram_risk(current_used_mb=3700)
    assert risk_high["risk_level"] == "HIGH"
    assert risk_high["recommended_action"] == "REDUCE_BATCH"
    assert risk_high["suggested_batch_size"] == 4

    # Critical VRAM trigger evaluation (pause)
    risk_critical = rm.evaluate_vram_risk(current_used_mb=3900)
    assert risk_critical["risk_level"] == "CRITICAL"
    assert risk_critical["recommended_action"] == "PAUSE"


def test_risk_manager_quarantine(tmp_path):
    dummy_file = tmp_path / "corrupt_data.pdf"
    dummy_file.write_text("corrupt content", encoding="utf-8")

    quarantine_path = RiskManager.quarantine_corrupt_file(dummy_file, reason="Test invalid format")
    assert quarantine_path.exists()
    assert quarantine_path.parent.name == "quarantine"

    meta_files = list(quarantine_path.parent.glob("*_meta.json"))
    assert len(meta_files) > 0


def test_risk_manager_zombie_clean(tmp_path):
    # Create dummy .tmp status file
    tmp_status = REPO_ROOT / "factory" / ".STATUS.json.99999.tmp"
    tmp_status.write_text("{}", encoding="utf-8")

    result = RiskManager.clean_zombie_processes(factory_dir=REPO_ROOT / "factory")
    assert result["tmp_files_removed"] >= 1
    assert not tmp_status.exists()


def test_audit_watcher_snapshot():
    watcher = AuditWatcher()
    snapshot = watcher.collect_audit_snapshot()

    assert "overall_progress" in snapshot
    assert "counts" in snapshot
    assert "quality_metrics" in snapshot
    assert "risk_banner" in snapshot
    assert snapshot["risk_banner"] in {"GREEN", "YELLOW", "RED"}

    audit_file = REPO_ROOT / "factory" / "state" / "audit_progress.json"
    assert audit_file.exists()

    disk_snapshot = get_current_audit_snapshot()
    assert disk_snapshot["risk_banner"] == snapshot["risk_banner"]
