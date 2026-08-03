"""Parse last_bulk_eval fails for gap plan."""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REP = REPO / "apps" / "qa_eval_app" / "state" / "last_bulk_eval.json"


def main() -> None:
    rep = json.loads(REP.read_text(encoding="utf-8"))
    s = rep["summary"]
    g = rep.get("gaps") or {}
    print(
        f"SUMMARY pass={s.get('passed')}/{s.get('total_queries')} "
        f"acc={s.get('accuracy_pct')}% kw={s.get('avg_keyword_match_pct')}% "
        f"fails={s.get('failed')} gaps={s.get('gap_target_count')}"
    )
    print("weak_categories:", g.get("weak_categories"))
    print("\n=== FAILS ===")
    for r in rep.get("results") or []:
        if r.get("passed"):
            continue
        rid = r.get("id")
        kw = r.get("keyword_match_pct")
        if kw is None:
            kw = r.get("kw_ratio")
        print(f"{rid} | {r.get('category')} | {r.get('skill')}")
        print(f"  Q: {r.get('query')}")
        print(f"  crop={r.get('expected_crop') or r.get('crop')} kws={r.get('expected_keywords')} kw={kw}")
        ans = (r.get("answer") or r.get("model_answer") or "")[:120]
        print(f"  ans: {ans}")
    print("\n=== GAP TARGETS ===")
    for t in g.get("gap_fill_targets") or []:
        print(
            f"{t.get('id')} P={t.get('priority')} skill={t.get('skill')} "
            f"crop={t.get('crop')} | {t.get('query')}"
        )
        print(f"  kws={t.get('expected_keywords')}")


if __name__ == "__main__":
    main()
