"""
Observability & Telemetry Engine for Autonomous Learning Flywheel (Sprint 14 / v3).

Collects, aggregates, and exports production metrics across:
- Daily data acquisition volume and source breakdown
- 3D knowledge evaluation coverage trends
- Regulatory safety gate pass/fail ratios
- Knowledge gap accumulation and resolution velocity
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.lake.atomic import atomic_write_json, read_jsonl, append_jsonl

logger = logging.getLogger("FlywheelObservability")


class FlywheelMetricsCollector:
    """Aggregates telemetry and alerts for autonomous learning loops."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (ROOT_DIR / "data")
        self.metrics_dir = self.data_dir / "observability"
        self.metrics_dir.mkdir(parents=True, exist_ok=True)
        self.history_file = self.metrics_dir / "flywheel_metrics_history.jsonl"
        self.latest_file = self.metrics_dir / "flywheel_metrics_latest.json"

    def record_run(self, run_record: Dict[str, Any]) -> Dict[str, Any]:
        """Ingests a completed learning cycle record and updates telemetry."""
        now_iso = datetime.now(timezone.utc).isoformat()
        steps = run_record.get("steps", [])

        acquire_step = next((s for s in steps if s.get("step") == "acquire"), {})
        eval_step = next((s for s in steps if s.get("step") == "evaluate"), {})
        gate_step = next((s for s in steps if s.get("step") == "gate"), {})
        promote_step = next((s for s in steps if s.get("step") == "promote"), {})

        metric_snapshot = {
            "timestamp": now_iso,
            "dry_run": run_record.get("dry_run", False),
            "promoted": run_record.get("promoted", False),
            "duration_sec": run_record.get("duration_sec", 0.0),
            "acquired_items": acquire_step.get("detail", {}).get("new_items_ingested", 0),
            "coverage_pct": eval_step.get("detail", {}).get("coverage_pct"),
            "firewall_compliance_pct": eval_step.get("detail", {}).get("firewall_pct"),
            "safety_gate_passed": gate_step.get("ok", False),
            "promotion_status": promote_step.get("ok", False),
        }

        # Persist event
        append_jsonl(self.history_file, metric_snapshot)
        atomic_write_json(self.latest_file, metric_snapshot)
        logger.info("Recorded flywheel telemetry snapshot: %s", metric_snapshot)
        return metric_snapshot

    def get_summary(self) -> Dict[str, Any]:
        """Calculates aggregated health metrics across recent runs."""
        events = read_jsonl(self.history_file)
        if not events:
            return {
                "total_runs": 0,
                "latest_status": "no_runs_recorded",
                "average_coverage_pct": None,
                "safety_gate_pass_rate": None,
            }

        total = len(events)
        promoted = sum(1 for e in events if e.get("promoted"))
        coverages = [e["coverage_pct"] for e in events if e.get("coverage_pct") is not None]
        avg_cov = round(sum(coverages) / len(coverages), 1) if coverages else None

        gate_passes = sum(1 for e in events if e.get("safety_gate_passed"))

        return {
            "total_runs": total,
            "total_promotions": promoted,
            "average_coverage_pct": avg_cov,
            "safety_gate_pass_rate": round((gate_passes / total) * 100, 1),
            "last_run_timestamp": events[-1].get("timestamp"),
            "health": "HEALTHY" if avg_cov and avg_cov >= 80.0 else "NEEDS_MONITORING",
        }
