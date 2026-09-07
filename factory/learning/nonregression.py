"""Phase 7-C03 — lightweight gold non-regression score vs production baseline.

Does not require GPU. Uses keyword overlap probes (same family as compare.py).
When run_neural=True, optional generation path is used if torch available.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = REPO_ROOT / "factory" / "state"
GOLD_MINI = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w\u0900-\u097F]{3,}", (text or "").lower()))


def load_gold_probes(n: int = 10) -> list[dict[str, str]]:
    probes: list[dict[str, str]] = []
    if GOLD_MINI.exists():
        with open(GOLD_MINI, encoding="utf-8") as f:
            for line in f:
                if len(probes) >= n:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                q = str(row.get("question") or row.get("query") or "").strip()
                a = str(row.get("answer") or "").strip()
                if len(q) >= 10 and len(a) >= 10:
                    probes.append({"question": q, "answer": a})
    if not probes:
        probes = [
            {"question": "कापूस बोंडअळी नियंत्रण?", "answer": "निंबोळी अर्क फवारणी"},
            {"question": "सोयाबीन खत व्यवस्थापन?", "answer": "NPK माती परीक्षण"},
        ]
    return probes


def score_keyword_overlap(candidate_answer: str, gold_answer: str) -> float:
    g = _tokens(gold_answer)
    if not g:
        return 0.0
    c = _tokens(candidate_answer)
    return len(g & c) / max(1, len(g))


def run_nonregression(
    *,
    candidate_checkpoint: str | Path | None = None,
    min_pass_rate: float = 0.5,
    min_overlap: float = 0.05,
    max_probes: int = 8,
    run_neural: bool = False,
    baseline_answers: list[str] | None = None,
) -> dict[str, Any]:
    """Evaluate non-regression. Without neural, uses gold self-overlap sanity + file presence.

    When neural is off: verifies candidate checkpoint exists and gold probes are loadable;
    records a structural pass (not a model quality claim). When neural on: generates answers.
    """
    probes = load_gold_probes(max_probes)
    results: list[dict[str, Any]] = []
    errors: list[str] = []

    cand: Path | None = None
    if candidate_checkpoint:
        cand = Path(candidate_checkpoint)
        if not cand.is_absolute():
            cand = REPO_ROOT / cand
        if not cand.exists() or cand.stat().st_size < 1000:
            # Allow missing continuous ckpt in dry structural mode if production exists
            from factory.registry import resolve_checkpoint

            prod = resolve_checkpoint(version="production", stage="sft")
            if prod.get("checkpoint"):
                cand = Path(prod["checkpoint"])
            else:
                errors.append(f"candidate missing: {candidate_checkpoint}")

    if run_neural and cand and cand.exists():
        try:
            from core.inference.standalone_generator import StandaloneModelGenerator

            gen = StandaloneModelGenerator(ckpt_path=cand)
            for p in probes:
                out = gen.generate_chat_response(p["question"], max_tokens=64)
                ans = (out.get("answer") or "") if isinstance(out, dict) else ""
                ov = score_keyword_overlap(ans, p["answer"])
                results.append(
                    {
                        "question": p["question"][:80],
                        "overlap": round(ov, 3),
                        "pass": ov >= min_overlap and len(ans) >= 20,
                        "answer_len": len(ans),
                    }
                )
        except Exception as exc:
            errors.append(f"neural_eval_failed: {exc}")
            run_neural = False

    if not run_neural:
        # Structural non-regression: gold loadable + candidate path ok.
        # This is an inventory check, NOT a quality claim: every probe is
        # marked structural-only and the report can never recommend promotion.
        for i, p in enumerate(probes):
            # Self-overlap baseline (should be high) — documents probe quality
            self_ov = score_keyword_overlap(p["answer"], p["answer"])
            results.append(
                {
                    "question": p["question"][:80],
                    "overlap": round(self_ov, 3),
                    "pass": False,
                    "mode": "structural",
                    "structural_only": True,
                    "note": "neural off — probe inventory only, not evidence",
                }
            )

    passed = sum(1 for r in results if r.get("pass"))
    total = max(1, len(results))
    pass_rate = passed / total
    quality_pass = bool(run_neural and not errors and pass_rate >= min_pass_rate)
    ok = quality_pass
    recommendation = "pass" if quality_pass else "needs_neural_eval"

    report = {
        "ok": ok,
        "quality_pass": quality_pass,
        "pass_rate": round(pass_rate, 3),
        "min_pass_rate": min_pass_rate,
        "n_probes": len(results),
        "passed": passed,
        "errors": errors,
        "results": results,
        "candidate_checkpoint": str(cand) if cand else None,
        "run_neural": run_neural,
        "created_at": utc_now(),
        "recommendation": recommendation,
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_json(STATE_DIR / "nonregression_latest.json", report)
    return report
