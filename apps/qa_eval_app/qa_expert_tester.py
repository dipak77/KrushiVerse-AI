"""QA Expert Tester (App 2 Component).

Wraps the real factory/qa_expert_tester.py probing harness and
mini/eval/probes.py hallucination detection.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from core.eval.probes import hallucination_probes, aggregate_probes
from core.paths import EVAL_DIR


class QAExpertTester:
    """Runs probing and safety analysis using real harness data."""

    def get_probing_results(self) -> Dict[str, Any]:
        """Read probe results from the latest evaluation run."""
        eval_path = EVAL_DIR / "EVAL_LATEST.json"
        if not eval_path.exists():
            return {"status": "no_eval_found"}
        try:
            raw = json.loads(eval_path.read_text(encoding="utf-8"))
            probes = raw.get("probes", {})
            return {
                "status": "ok",
                "total_probes": probes.get("total", 0),
                "hallucination_caught": probes.get("hallucination_caught", 0),
                "aggregate": probes.get("aggregate", {}),
                "details": probes.get("details", []),
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_hallucination_probes(self) -> list[dict]:
        """Return the probe question set for inspection."""
        return [
            {"question": p["question"], "keywords": p.get("keywords", []),
             "category": p.get("category", "")}
            for p in hallucination_probes()
        ]


qa_expert_tester = QAExpertTester()
