"""Freeze suite=all last_bulk_eval into phase_e/baseline/."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "apps" / "qa_eval_app" / "state" / "last_bulk_eval.json"
OUT = REPO / "data" / "lake" / "gold" / "phase_e" / "baseline"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SRC, OUT / "suite_all_baseline.json")
    rep = json.loads(SRC.read_text(encoding="utf-8"))
    g = rep.get("gaps") or {}
    targets = g.get("gap_fill_targets") or []
    (OUT / "gap_fill_targets.json").write_text(
        json.dumps(targets, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    s = rep["summary"]
    lines = [
        "# Category scorecard — suite=all baseline",
        "",
        f"- **When:** {rep.get('timestamp')}",
        f"- **Pass:** {s['passed']}/{s['total_queries']} ({s['accuracy_pct']}%)",
        f"- **Avg KW:** {s['avg_keyword_match_pct']}%",
        f"- **Honest:** {s.get('is_honest_model_eval')}",
        f"- **Checkpoint:** `{s.get('checkpoint')}`",
        "",
        "| Category | n | Pass | Rate | Avg KW |",
        "|----------|--:|-----:|-----:|-------:|",
    ]
    for c in g.get("by_category") or []:
        lines.append(
            f"| {c['category']} | {c['n']} | {c['pass_n']} | "
            f"{c['pass_rate']:.0%} | {c['avg_kw_pct']:.1f}% |"
        )
    lines += [
        "",
        "## Weak categories",
        "",
        ", ".join(g.get("weak_categories") or []) or "none",
        "",
        "## Skill priority",
        "",
        ", ".join(g.get("skill_priority_order") or []) or "none",
        "",
        f"## Gap targets: {len(targets)}",
        "",
    ]
    (OUT / "category_scorecard.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Froze baseline → {OUT} targets={len(targets)}")


if __name__ == "__main__":
    main()
