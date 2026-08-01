"""Stage Progress Tracker (App 3 Component).

Reads real pipeline status from factory/STATUS.json for live
stage progress tracking across the autonomous model build DAG.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FACTORY_DIR = REPO_ROOT / "factory"
STATUS_PATH = FACTORY_DIR / "STATUS.json"


class StageTracker:
    """Reads real factory STATUS.json for pipeline stage progress."""

    def get_status(self) -> Dict[str, Any]:
        """Load and summarize real pipeline task status."""
        if not STATUS_PATH.exists():
            return {"status": "no_status_file", "message": "factory/STATUS.json not found"}

        try:
            raw = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            return {"status": "error", "message": str(e)}

        tasks = raw.get("tasks", [])
        completed = [t for t in tasks if t.get("status") == "COMPLETED"]
        running = [t for t in tasks if t.get("status") == "RUNNING"]
        pending = [t for t in tasks if t.get("status") not in ("COMPLETED", "RUNNING")]

        # Build stage summary
        stages: List[Dict[str, Any]] = []
        for task in tasks:
            stages.append({
                "id": task.get("id", ""),
                "name": task.get("name", ""),
                "phase": task.get("phase", ""),
                "status": task.get("status", "UNKNOWN"),
                "progress_pct": task.get("progress_pct", 0),
                "depends_on": task.get("depends_on", []),
                "eta": task.get("eta", ""),
            })

        return {
            "status": "ok",
            "generated_at": raw.get("generated_at", ""),
            "total_tasks": len(tasks),
            "completed": len(completed),
            "running": len(running),
            "pending": len(pending),
            "overall_progress_pct": round(
                (len(completed) / len(tasks) * 100) if tasks else 0, 1
            ),
            "stages": stages,
        }


stage_tracker = StageTracker()
