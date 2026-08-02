"""Head-to-head: qa_eval_app raw_neural vs factory/eval_bulk30_neural on same 30 queries."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

BULK = REPO / "apps" / "qa_eval_app" / "queries" / "bulk_queries_30.json"
OUT = REPO / "factory" / "state" / "compare_app_vs_factory_bulk30.json"


def main() -> int:
    qs = json.loads(BULK.read_text(encoding="utf-8"))
    print(f"Loaded {len(qs)} queries from {BULK}")

    # ---- A: qa_eval_app raw_neural (honest model path) ----
    from apps.qa_eval_app.app import evaluate_query_list

    t0 = time.time()
    app_rep = evaluate_query_list(qs, engine_mode="raw_neural")
    app_sec = round(time.time() - t0, 1)
    print(f"APP raw_neural done in {app_sec}s")
    print("APP summary:", json.dumps(app_rep["summary"], ensure_ascii=False, indent=2))

    # ---- B: factory eval_bulk30_neural ----
    from factory.eval_bulk30_neural import run_bulk30

    t1 = time.time()
    fac_rep = run_bulk30(queries_input=qs, max_tokens=100, temperature=0.3)
    fac_sec = round(time.time() - t1, 1)
    print(f"FACTORY done in {fac_sec}s")
    print("FACTORY metrics:", json.dumps(fac_rep["metrics"], ensure_ascii=False, indent=2))
    print("FACTORY overall_pass:", fac_rep["overall_pass"])

    app_by_id = {r["id"]: r for r in app_rep["results"]}
    fac_by_id = {r["id"]: r for r in fac_rep["results"]}

    rows = []
    for item in qs:
        qid = item["id"]
        a = app_by_id.get(qid, {})
        f = fac_by_id.get(qid, {})
        rows.append(
            {
                "id": qid,
                "query": item["query"],
                "expected_crop": item.get("expected_crop"),
                "expected_keywords": item.get("expected_keywords"),
                "app_pass": a.get("passed"),
                "app_kw_pct": a.get("kw_ratio"),
                "app_lat_ms": a.get("latency_ms"),
                "app_route": a.get("route_used"),
                "app_neural": a.get("neural_used"),
                "app_gen_tokens": a.get("gen_tokens"),
                "app_snippet": (a.get("answer_snippet") or "")[:300],
                "app_full": (a.get("full_answer") or "")[:800],
                "fac_status": f.get("status"),
                "fac_kw": f.get("keyword_hit"),
                "fac_lat_ms": f.get("latency_ms"),
                "fac_score": f.get("final_score"),
                "fac_crop_match": f.get("crop_match"),
                "fac_intent_match": f.get("intent_match"),
                "fac_predicted_crop": f.get("predicted_crop"),
                "fac_snippet": (f.get("answer_preview") or "")[:300],
                "fac_full": (f.get("response_text") or "")[:800],
            }
        )

    out = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "device_note": "both use StandaloneModelGenerator; CUDA if available",
        "app_wall_sec": app_sec,
        "factory_wall_sec": fac_sec,
        "app_summary": app_rep["summary"],
        "factory_metrics": fac_rep["metrics"],
        "factory_overall_pass": fac_rep["overall_pass"],
        "per_query": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")

    header = f"{'ID':6} {'APP_KW':>7} {'FAC_KW':>7} {'APP_ms':>7} {'FAC_ms':>7} {'APP':>5} {'FAC':>5}"
    print()
    print(header)
    print("-" * len(header))
    for r in rows:
        ap = "PASS" if r["app_pass"] else "FAIL"
        fp = r["fac_status"] or "?"
        fac_kw_pct = round((r["fac_kw"] or 0) * 100, 1)
        print(
            f"{r['id']:6} {str(r['app_kw_pct']):>7} {str(fac_kw_pct):>7} "
            f"{str(r['app_lat_ms']):>7} {str(r['fac_lat_ms']):>7} {ap:>5} {fp:>5}"
        )

    app_pass = sum(1 for r in rows if r["app_pass"])
    fac_pass = sum(1 for r in rows if r["fac_status"] == "PASS")
    print()
    print(f"PASS counts: app {app_pass}/30  factory {fac_pass}/30")
    print(
        f"Avg KW: app {app_rep['summary']['avg_keyword_match_pct']}%  "
        f"factory {round(fac_rep['metrics']['avg_keyword_score'] * 100, 1)}%"
    )
    print(
        f"Avg lat: app {app_rep['summary']['avg_latency_ms']}  "
        f"factory {fac_rep['metrics']['avg_latency_ms']}"
    )
    print(f"Checkpoint: {app_rep['summary'].get('checkpoint')}")
    print(f"Factory checkpoint: {fac_rep['metrics'].get('checkpoint')}")
    print(f"Factory device: {fac_rep['metrics'].get('device')}")

    # Sample 3 responses for qualitative review
    print("\n=== SAMPLE RESPONSES (first 3) ===")
    for r in rows[:3]:
        print(f"\n--- {r['id']}: {r['query'][:80]} ---")
        print(f"APP  kw={r['app_kw_pct']}% lat={r['app_lat_ms']} route={r['app_route']}")
        print(f"  {(r['app_snippet'] or '')[:220]}")
        print(f"FAC  kw={round((r['fac_kw'] or 0)*100,1)}% lat={r['fac_lat_ms']} score={r['fac_score']}")
        print(f"  {(r['fac_snippet'] or '')[:220]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
