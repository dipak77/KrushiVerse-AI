"""Master Autonomous Pipeline Runner (App 3 Component).

Connects to the real mini/orchestrator/dag.py pipeline launcher
for triggering and managing model build execution.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

FACTORY_DIR = Path(__file__).resolve().parent.parent


class PipelineRunner:
    """Orchestrates model build pipeline via the real DAG runner."""

    def run_pipeline(self, *, dry_run: bool = True) -> Dict[str, Any]:
        """Launch the autonomous model build pipeline."""
        try:
            from core.orchestrator.dag import run_pipeline as _run_dag
            result = _run_dag(dry_run=dry_run)
            return {
                "status": "LAUNCHED",
                "dry_run": dry_run,
                "result": result if isinstance(result, dict) else str(result),
            }
        except ImportError:
            return {
                "status": "UNAVAILABLE",
                "dry_run": dry_run,
                "message": "Pipeline orchestrator not available (mini.orchestrator.dag not found)",
            }
        except Exception as e:
            return {
                "status": "ERROR",
                "dry_run": dry_run,
                "message": str(e),
            }


pipeline_runner = PipelineRunner()
