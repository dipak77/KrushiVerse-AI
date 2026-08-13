"""Gap Details & Improvement Area Analyzer (App 2 Component).

Wraps the real factory/gap_evaluator.py logic and reads evaluation
traces to identify failing queries and improvement areas.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from core.paths import EVAL_DIR

# Import the real gap evaluator
from factory.gap_evaluator import GapEvaluator as _RealGapEvaluator


class GapAnalyzer:
    """Wraps the real GapEvaluator and enriches with analysis details."""

    def __init__(self):
        self._real = _RealGapEvaluator()
        self._state_dir = Path(__file__).resolve().parent.parent / "state"

    def analyze_gaps(self) -> Dict[str, Any]:
        """Run gap discovery and return structured analysis."""
        # Run the real gap evaluation
        gaps = self._real.run_evaluation()

        # Load target plan if it exists
        target_plan: Dict[str, Any] = {}
        plan_path = self._state_dir / "next_target_plan.json"
        if plan_path.exists():
            try:
                target_plan = json.loads(plan_path.read_text(encoding="utf-8"))
            except Exception:
                pass

        # Scan eval history for failing patterns
        failing_categories = self._scan_eval_weaknesses()

        return {
            "total_gaps_found": len(gaps),
            "identified_gaps": gaps,
            "target_plan": target_plan,
            "weak_categories": failing_categories,
            "improvement_areas": [
                f"Strengthen {gap} with verified ICAR/SAU source data" for gap in gaps
            ],
        }

    def _scan_eval_weaknesses(self) -> List[Dict[str, Any]]:
        """Scan EVAL_LATEST.json for categories with low scores."""
        eval_path = EVAL_DIR / "EVAL_LATEST.json"
        if not eval_path.exists():
            return []
        try:
            raw = json.loads(eval_path.read_text(encoding="utf-8"))
            gold = raw.get("gold", {})
            details = gold.get("details", [])
            weak = []
            for item in details:
                kw_hit = item.get("keyword_hit", 1.0)
                if kw_hit < 0.5:
                    weak.append({
                        "question": item.get("question", "")[:80],
                        "category": item.get("category", "unknown"),
                        "keyword_hit": kw_hit,
                        "issue": "Low keyword coverage in model answer",
                    })
            return weak
        except Exception:
            return []


gap_analyzer = GapAnalyzer()
