"""Compare fixed factory bulk30 (force_neural=True) vs previous app raw_neural results."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PREV = REPO / "factory" / "state" / "compare_app_vs_factory_bulk30.json"
OUT = REPO / "factory" / "state" / "compare_honest_factory_vs_app.json"
PLAN = REPO / "factory" / "state" / "MODEL_GAP_AND_UPGRADE_PLAN.md"
BULK = REPO / "apps" / "qa_eval_app" / "queries" / "bulk_queries_30.json"


def main() -> int:
    prev = json.loads(PREV.read_text(encoding="utf-8")) if PREV.exists() else {}
    app_rows = {r["id"]: r for r in prev.get("per_query", [])}
    app_summary = prev.get("app_summary") or {}

    qs = json.loads(BULK.read_text(encoding="utf-8"))
    print(f"Running honest factory eval on {len(qs)} queries (force_neural=True, max_tokens=250)...")

    from factory.eval_bulk30_neural import run_bulk30

    t0 = time.time()
    fac = run_bulk30(queries_input=qs, max_tokens=250, temperature=0.3, force_neural=True)
    wall = round(time.time() - t0, 1)
    print(f"Factory honest wall: {wall}s")
    print(json.dumps(fac["metrics"], indent=2, ensure_ascii=False))

    fac_by = {r["id"]: r for r in fac["results"]}
    rows = []
    for item in qs:
        qid = item["id"]
        a = app_rows.get(qid, {})
        f = fac_by.get(qid, {})
        rows.append(
            {
                "id": qid,
                "query": item["query"],
                "expected_crop": item.get("expected_crop"),
                "expected_keywords": item.get("expected_keywords"),
                "app_kw_pct": a.get("app_kw_pct"),
                "app_pass": a.get("app_pass"),
                "app_lat_ms": a.get("app_lat_ms"),
                "app_snippet": a.get("app_snippet"),
                "fac_kw_pct": round((f.get("keyword_hit") or 0) * 100, 1),
                "fac_pass": f.get("status") == "PASS",
                "fac_lat_ms": f.get("latency_ms"),
                "fac_crop_match": f.get("crop_match"),
                "fac_score": f.get("final_score"),
                "fac_neural": f.get("neural_used"),
                "fac_mode": f.get("gen_mode"),
                "fac_snippet": f.get("answer_preview"),
            }
        )

    app_pass = sum(1 for r in rows if r["app_pass"])
    fac_pass = sum(1 for r in rows if r["fac_pass"])
    app_kw = app_summary.get("avg_keyword_match_pct")
    fac_kw = fac["metrics"]["avg_keyword_match_pct"]

    # Gap buckets by low keyword
    hard_fail = [r for r in rows if (r["fac_kw_pct"] or 0) < 15 and (r["app_kw_pct"] or 0) < 15]
    dose_gaps = []
    for r in rows:
        kws = r.get("expected_keywords") or []
        dose_like = any(any(x in str(k).lower() for x in ["%", "ml", "किलो", "ग्रॅम", "टन", "2%", "5%", "10"]) for k in kws)
        if dose_like and (r["fac_kw_pct"] or 0) < 25:
            dose_gaps.append(r["id"])

    out = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": "Factory re-run with force_neural=True + honest crop; app from prior raw_neural CUDA run",
        "app_summary_prior": app_summary,
        "factory_metrics_honest": fac["metrics"],
        "factory_wall_sec": wall,
        "factory_content_pass": fac.get("content_pass"),
        "pass_counts": {"app": app_pass, "factory_honest": fac_pass, "total": 30},
        "avg_kw": {"app": app_kw, "factory_honest": fac_kw},
        "hard_fail_both_low_kw": [r["id"] for r in hard_fail],
        "dose_fact_gaps": dose_gaps,
        "per_query": rows,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")

    # Markdown plan
    plan = f"""# Model Gap Baseline + Upgrade Plan

**Generated:** {out['timestamp']}  
**Checkpoint:** `{fac['metrics'].get('checkpoint')}`  
**Device:** `{fac['metrics'].get('device')}`  
**Eval mode:** honest neural only (`force_neural=True`, agri domain)

---

## 1. Current baseline (same bulk_queries_30.json)

| Metric | qa_eval_app `raw_neural` (prior) | factory `eval_bulk30_neural` (fixed) |
|--------|-----------------------------------|--------------------------------------|
| Pass | {app_pass}/30 | {fac_pass}/30 |
| Avg keyword | {app_kw}% | {fac_kw}% |
| Avg latency | {app_summary.get('avg_latency_ms')} ms | {fac['metrics'].get('avg_latency_ms')} ms |
| Honest model eval | {app_summary.get('is_honest_model_eval')} | {fac['metrics'].get('is_honest_model_eval')} |
| force_neural | True | True |
| max_tokens | 250 | 250 |
| Checkpoint | checkpoint_sft_final.pt | checkpoint_sft_final.pt |

**Content pass (factory):** {fac.get('content_pass')}  
**Soft infra pass:** {fac.get('overall_pass')}

### Interpretation

- Both tools now measure the **same local agri neural model**.
- Keyword ~10% band means the checkpoint is **not yet a fact/dose engine** for bulk-30.
- High scores previously came from scripted hybrid routes or free crop credit — not model skill.
- Weather must **never** be graded through this harness; realtime API owns weather.

Hard fails (both KW < 15%): `{', '.join(out['hard_fail_both_low_kw']) or 'n/a'}`  
Dose/fact keyword gaps: `{', '.join(dose_gaps) or 'n/a'}`

---

## 2. Product routing policy (target architecture)

| Intent | Route | Model role | Data source |
|--------|-------|------------|-------------|
| **Agri domain** (pest, dose, fertilizer, irrigation, scheme facts, IPM) | **Neural ONLY** | `checkpoint_sft_final.pt` / next SFT | Local model + optional RAG later |
| **Weather live** | **Realtime router ONLY** | No neural weather numbers | Open-Meteo / IMD API |
| **Weather complete / historical** | Later: external API + RAG JSON | Not in current model train mix | External sources (plan later) |
| **Identity / greeting** | Small deterministic router (~10% train) | Tiny templates or short neural | Brand facts |
| **Past weather analytics** | Deferred | — | External online + lake |

Training mix target (your direction):

- **~90% agri domain** (Marathi farmer Q&A, doses, IPM, crops of MH)
- **~10% identity + greeting**
- **0% fake weather numbers in SFT** (weather always live API)

---

## 3. Gaps found in current checkpoint (from bulk-30)

1. **Dose/fact precision** — fails keywords like `5%`, `HaNPV ml`, `2% premium`, DAP kg/acre.
2. **Crop grounding** — answers drift to generic PPE/NPK templates; crop words often missing.
3. **Template dominance** — `refine_premium_chat_response` can mask weak generation with branded shells.
4. **Language mix** — English boilerplate mixed into Marathi agri answers.
5. **No retrieval in pure neural path** — 18M model alone cannot memorize all POP tables.
6. **Eval/data mismatch** — bulk-30 expects precise POP facts; SFT data likely too generic.

---

## 4. Next improvement plan (ordered)

### Phase A — Routing (quick product win)

1. Intent classifier: `agri | weather | identity | greeting | other`.
2. `weather` → Open-Meteo (live only); refuse model-invented temperatures.
3. `agri` → `force_neural=True` always (no scripted cheat sheet in production eval).
4. `identity/greeting` → short router templates (optional tiny neural).
5. Remove bulk-query hard-coded answers from production quality claims.

### Phase B — Data for next SFT (correct agri database)

1. Build gold JSONL from ICAR/SAU POP + your bulk-30 expected facts:
   - fields: `query, answer, crop, intent, dose_facts[], keywords[], source, district?`
2. Mix: **90% agri / 10% identity-greeting**; **exclude** synthetic weather temps.
3. Cover MH priority crops: cotton, soybean, onion, sugarcane, grapes, tur, gram, etc.
4. Include **negative** examples: “do not invent weather”, “defer market rates to live feed”.
5. Dedup + quality gate (DataQualityGate) before train.

### Phase C — Train next version (v3.1 / v4 candidate)

1. Continue from `checkpoint_sft_final.pt` (not from scratch).
2. SFT with lower LR; early stop on bulk-30 + gold holdout.
3. Optional: light RAG inject for schemes/doses **at inference** (not faked as model memory).
4. Eval gates before promote:
   - honest bulk-30 avg KW ≥ 0.35
   - content pass ≥ 50%
   - zero weather hallucinations on weather probe set
   - identity/greeting smoke 100%

### Phase D — Weather complete (later)

1. Live current/forecast: keep API router.
2. Historical / analytics: external online source + RAG JSON lake (your later plan).
3. Separate eval suite: `weather_router_eval.json` (not bulk-30 neural).

---

## 5. Recommended owner of each score

| Question | Tool |
|----------|------|
| Is the **local agri model** good? | `factory/eval_bulk30_neural.py --force-neural` + app `raw_neural` |
| Is the **product stack** good? | hybrid/RAG + live weather suites (labeled separately) |
| Is **weather** correct? | Open-Meteo integration tests only |

---

## 6. Immediate next actions

1. ✅ Honest factory eval with `force_neural=True` (this run)
2. ✅ Compare vs app raw_neural baseline
3. ⬜ Fix production router: agri→neural, weather→API
4. ⬜ Curate agri gold JSONL (start from bulk_30 + POP)
5. ⬜ SFT vNext from current final checkpoint
6. ⬜ Re-run both honest harnesses; promote only if content_pass improves

---

*Artifacts:*  
- `{OUT.as_posix()}`  
- `factory/state/bulk30_neural_eval.json`  
- prior app baseline: `factory/state/compare_app_vs_factory_bulk30.json`
"""
    PLAN.write_text(plan, encoding="utf-8")
    print(f"Wrote {PLAN}")

    print("\n=== COMPACT TABLE ===")
    print(f"{'ID':6} {'APP_KW':>7} {'FAC_KW':>7} {'APP':>5} {'FAC':>5} {'FAC_ms':>7}")
    for r in rows:
        print(
            f"{r['id']:6} {str(r['app_kw_pct']):>7} {str(r['fac_kw_pct']):>7} "
            f"{'PASS' if r['app_pass'] else 'FAIL':>5} "
            f"{'PASS' if r['fac_pass'] else 'FAIL':>5} "
            f"{str(r['fac_lat_ms']):>7}"
        )
    print(f"\nPASS app={app_pass}/30 factory_honest={fac_pass}/30")
    print(f"KW app={app_kw}% factory_honest={fac_kw}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
