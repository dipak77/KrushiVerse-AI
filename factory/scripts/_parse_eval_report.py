"""Parse last_bulk_eval.json into category/skill tables + fails."""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REP = REPO / "apps" / "qa_eval_app" / "state" / "last_bulk_eval.json"


def main() -> None:
    rep = json.loads(REP.read_text(encoding="utf-8"))
    s = rep["summary"]
    g = rep.get("gaps", {})
    print("SUMMARY")
    for k in (
        "total_queries",
        "passed",
        "failed",
        "accuracy_pct",
        "avg_keyword_match_pct",
        "avg_latency_ms",
        "gap_target_count",
        "checkpoint",
        "is_honest_model_eval",
    ):
        print(f"  {k}: {s.get(k)}")
    print()
    print("=== BY CATEGORY (weak first) ===")
    for c in g.get("by_category", []):
        print(
            f"{c['category']:16} n={c['n']:3} "
            f"pass={c['pass_n']}/{c['n']} rate={c['pass_rate']:.0%} "
            f"kw={c['avg_kw_pct']:5.1f}%"
        )
    print()
    print("=== BY SKILL (rate<1 or kw<70) ===")
    for sk in g.get("by_skill", []):
        if sk["pass_rate"] < 1.0 or sk["avg_kw_pct"] < 70:
            name = str(sk["skill"])[:42]
            print(
                f"{name:42} n={sk['n']:2} "
                f"pass={sk['pass_n']}/{sk['n']} rate={sk['pass_rate']:.0%} "
                f"kw={sk['avg_kw_pct']:5.1f}%"
            )
    print()
    print("=== FAILS ===")
    results = rep.get("results") or []
    fails = [r for r in results if not r.get("passed")]
    for r in fails:
        rid = str(r.get("id") or r.get("query_id") or "?")
        cat = str(r.get("category") or "-")
        skill = str(r.get("skill") or "-")[:36]
        kw = r.get("keyword_match_pct")
        if kw is None:
            kw = r.get("kw_pct", 0)
        print(f"{rid:12} cat={cat:14} skill={skill:36} kw={kw}")
    print("fail_count", len(fails))
    print()
    print("weak_categories", g.get("weak_categories"))
    print("skill_priority", g.get("skill_priority_order"))
    print("gap_fill_targets", len(g.get("gap_fill_targets") or []))


if __name__ == "__main__":
    main()
