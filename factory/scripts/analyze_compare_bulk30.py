"""Analyze compare_app_vs_factory_bulk30.json for review points."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "factory" / "state" / "compare_app_vs_factory_bulk30.json"


def main() -> None:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    rows = d["per_query"]

    fac_pass_zero_kw = [r for r in rows if r["fac_status"] == "PASS" and (r["fac_kw"] or 0) < 0.01]
    print("Factory PASS with 0% keyword:", len(fac_pass_zero_kw))
    for r in fac_pass_zero_kw:
        print(
            f"  {r['id']} crop_m={r['fac_crop_match']} intent_m={r['fac_intent_match']} "
            f"score={r['fac_score']} pred_crop={r['fac_predicted_crop']}"
        )

    app_better = sum(1 for r in rows if (r["app_kw_pct"] or 0) > (r["fac_kw"] or 0) * 100 + 0.01)
    fac_better = sum(1 for r in rows if (r["fac_kw"] or 0) * 100 > (r["app_kw_pct"] or 0) + 0.01)
    tie = 30 - app_better - fac_better
    print(f"KW better: app={app_better} fac={fac_better} tie={tie}")

    app_lats = sorted(r["app_lat_ms"] for r in rows)
    fac_lats = sorted(r["fac_lat_ms"] for r in rows)
    print(f"APP lat p50/p95: {app_lats[14]} / {app_lats[28]}")
    print(f"FAC lat p50/p95: {fac_lats[14]} / {fac_lats[28]}")

    print("\nBest APP KW:")
    for r in sorted(rows, key=lambda x: -(x["app_kw_pct"] or 0))[:5]:
        q = r["query"][:50]
        print(f"  {r['id']} app={r['app_kw_pct']}% fac={round((r['fac_kw'] or 0)*100,1)}% | {q}")

    print("Best FAC KW:")
    for r in sorted(rows, key=lambda x: -(x["fac_kw"] or 0))[:5]:
        q = r["query"][:50]
        print(f"  {r['id']} fac={round((r['fac_kw'] or 0)*100,1)}% app={r['app_kw_pct']}% | {q}")

    print("\n=== q034 APP (50% KW) ===")
    r = next(x for x in rows if x["id"] == "q034")
    print(r["app_full"][:600])
    print("\n=== q034 FAC (0% KW) ===")
    print(r["fac_full"][:600])

    print("\n=== q037 FAC (50% KW best) ===")
    r = next(x for x in rows if x["id"] == "q037")
    print(r["fac_full"][:600])
    print("\nAPP q037:")
    print(r["app_full"][:500])

    # Factory score decomposition for PASS rows
    print("\n=== Factory PASS score recipe (why PASS with 0 KW) ===")
    print("score = 0.30*kw + 0.25*crop + 0.15*intent + 0.15*safety + 0.15*checklist")
    print("With kw=0, crop=1, intent=1, safety=1, checklist=1 => 0+0.25+0.15+0.15+0.15 = 0.70 PASS")
    print("predict_crop() returns expected crop with match=1.0 if no crop keyword found in answer!")

    # Count how many factory crop matches are freebies (predicted == expected but kw 0)
    freebie = 0
    for r in rows:
        if r["fac_crop_match"] == 1.0 and (r["fac_kw"] or 0) < 0.01:
            freebie += 1
    print(f"Factory crop_match=1 with 0% keyword (possible freebie): {freebie}/30")


if __name__ == "__main__":
    main()
