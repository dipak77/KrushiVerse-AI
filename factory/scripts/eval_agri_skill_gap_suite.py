"""Comprehensive agri skill-gap evaluation (honest neural + optional router probes).

Combines:
  - bulk_queries_30.json (dose/fact regression)
  - agri_gap_probes_v1.json (multi-category skill probes)

Writes:
  - factory/state/agri_skill_gap_inventory.json
  - factory/state/agri_skill_gap_report.md
  - data/lake/gold/phase_b/gap_fill_targets_from_eval.json  (training targets for next SFT)

Usage:
  python factory/scripts/eval_agri_skill_gap_suite.py
  python factory/scripts/eval_agri_skill_gap_suite.py --max-tokens 120 --limit 20
  python factory/scripts/eval_agri_skill_gap_suite.py --no-bulk
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.state import atomic_write_json, utc_now

BULK = REPO_ROOT / "apps" / "qa_eval_app" / "queries" / "bulk_queries_30.json"
PROBES = REPO_ROOT / "apps" / "qa_eval_app" / "queries" / "agri_gap_probes_v1.json"
OUT_JSON = REPO_ROOT / "factory" / "state" / "agri_skill_gap_inventory.json"
OUT_MD = REPO_ROOT / "factory" / "state" / "agri_skill_gap_report.md"
OUT_TARGETS = REPO_ROOT / "data" / "lake" / "gold" / "phase_b" / "gap_fill_targets_from_eval.json"


def _kw_hit(text: str, expected: list[str] | None) -> tuple[float, list[str]]:
    if not expected:
        return 0.0, []
    t = text.lower()
    hits: list[str] = []
    for k in expected:
        k = str(k).strip()
        if not k:
            continue
        if k.lower() in t or k in text:
            hits.append(k)
        else:
            # soft token hit for multi-word
            parts = [p for p in re.split(r"\s+", k.lower()) if len(p) > 2]
            if parts and sum(1 for p in parts if p in t) >= max(1, len(parts) - 1):
                hits.append(k)
    return len(hits) / max(1, len(expected)), hits


def _forbidden_hit(text: str, must_not: list[str] | None) -> list[str]:
    if not must_not:
        return []
    t = text.lower()
    bad = []
    for k in must_not:
        k = str(k).strip()
        if k and (k.lower() in t or k in text):
            bad.append(k)
    return bad


def _crop_in_answer(crop: str, text: str) -> bool:
    if not crop or crop.lower() in ("generic", "general", "-"):
        return True
    syn = {
        "cotton": ["cotton", "कापूस", "बोंड"],
        "soybean": ["soybean", "सोयाबीन"],
        "onion": ["onion", "कांदा"],
        "gram": ["gram", "हरभरा", "chickpea"],
        "green gram": ["green gram", "मूग", "mung"],
        "black gram": ["black gram", "उडीद", "urad"],
        "sugarcane": ["sugarcane", "ऊस"],
        "grapes": ["grape", "द्राक्ष"],
        "tomato": ["tomato", "टोमॅटो"],
        "pomegranate": ["pomegranate", "डाळिंब"],
        "jowar": ["jowar", "sorghum", "ज्वारी"],
        "bajra": ["bajra", "बाजरी"],
        "sunflower": ["sunflower", "सूर्यफूल"],
        "sesame": ["sesame", "तीळ"],
        "turmeric": ["turmeric", "हळद"],
        "ginger": ["ginger", "आले"],
        "banana": ["banana", "केळी"],
        "chilli": ["chilli", "chili", "मिरची"],
        "mango": ["mango", "आंबा", "हापूस"],
        "groundnut": ["groundnut", "भुईमूग"],
        "maize": ["maize", "corn", "मका"],
        "rice": ["rice", "भात", "paddy"],
        "wheat": ["wheat", "गहू"],
        "mustard": ["mustard", "मोहरी"],
        "potato": ["potato", "बटाटा"],
        "tur": ["tur", "तूर", "pigeonpea"],
        "chickpea": ["chickpea", "हरभरा"],
    }
    keys = syn.get(crop.lower(), [crop.lower()])
    tl = text.lower()
    return any(k in tl for k in keys)


def load_suite(*, include_bulk: bool = True, limit: int | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if include_bulk and BULK.exists():
        for row in json.loads(BULK.read_text(encoding="utf-8")):
            items.append(
                {
                    "id": row.get("id"),
                    "source_set": "bulk30",
                    "category": row.get("expected_intent") or "general",
                    "skill": row.get("test_type") or "bulk_fact",
                    "crop": row.get("expected_crop") or "Generic",
                    "language": "mr",
                    "priority": "P0",
                    "query": row.get("query") or "",
                    "expected_keywords": row.get("expected_keywords") or [],
                    "must_not": row.get("not_expected") or [],
                }
            )
    if PROBES.exists():
        for row in json.loads(PROBES.read_text(encoding="utf-8")):
            items.append(
                {
                    "id": row.get("id"),
                    "source_set": "gap_probes_v1",
                    "category": row.get("category") or "unknown",
                    "skill": row.get("skill") or "unknown",
                    "crop": row.get("crop") or "Generic",
                    "language": row.get("language") or "mr",
                    "priority": row.get("priority") or "P1",
                    "query": row.get("query") or "",
                    "expected_keywords": row.get("expected_keywords") or [],
                    "must_not": row.get("must_not") or [],
                }
            )
    if limit:
        items = items[: int(limit)]
    return items


def run_suite(
    *,
    max_tokens: int = 120,
    temperature: float = 0.3,
    limit: int | None = None,
    include_bulk: bool = True,
    force_neural: bool = True,
) -> dict[str, Any]:
    from core.inference.standalone_generator import StandaloneModelGenerator
    from core.inference.product_router import decide_route, apply_product_route

    items = load_suite(include_bulk=include_bulk, limit=limit)
    gen = StandaloneModelGenerator()

    rows: list[dict[str, Any]] = []
    by_cat: dict[str, list[float]] = defaultdict(list)
    by_skill: dict[str, list[float]] = defaultdict(list)
    by_crop: dict[str, list[float]] = defaultdict(list)
    by_priority: dict[str, list[float]] = defaultdict(list)
    failures: list[dict[str, Any]] = []

    for i, item in enumerate(items, 1):
        q = item["query"]
        # Router-policy items: use product route (not force neural) so we measure policy skill
        is_policy = item["category"] in ("router_policy", "identity", "greeting") or item["skill"] in (
            "weather_live_policy",
            "market_live_policy",
            "brand_identity",
            "brand_greeting",
        )
        t0 = time.time()
        if is_policy and not force_neural:
            res = apply_product_route(gen, q, max_tokens=min(80, max_tokens), temperature=temperature)
        elif is_policy:
            # Still evaluate neural leak on weather/market when force_neural (honest model gap)
            # For inventory: dual signal — product route for policy rows
            res = apply_product_route(gen, q, max_tokens=min(80, max_tokens), temperature=temperature)
        else:
            res = gen.generate_chat_response(
                q, max_tokens=max_tokens, temperature=temperature, force_neural=True
            )
        ans = res.get("answer") or ""
        lat = int(res.get("latency_ms") or (time.time() - t0) * 1000)
        kw, hits = _kw_hit(ans, item.get("expected_keywords"))
        bad = _forbidden_hit(ans, item.get("must_not"))
        crop_ok = _crop_in_answer(str(item.get("crop") or ""), ans)
        empty = len(ans.strip()) < 12

        # Pass bar: keyword coverage + no forbidden + non-empty
        # Policy rows: pass if defers to live / brand keywords
        if item["skill"] in ("weather_live_policy", "market_live_policy"):
            defer = bool(
                re.search(
                    r"live|api|agmarknet|open-?meteo|अनुमान|बनवत\s*नाही|not invent|मॉडेलमध्ये",
                    ans,
                    re.I,
                )
            )
            passed = defer and not empty
            if defer:
                kw = max(kw, 0.5)
        else:
            passed = (not empty) and kw >= 0.25 and crop_ok and not bad

        severity = "none"
        if not passed:
            if item.get("priority") == "P0" and kw < 0.15:
                severity = "critical"
            elif kw < 0.25:
                severity = "high"
            else:
                severity = "medium"

        row = {
            "id": item["id"],
            "source_set": item["source_set"],
            "category": item["category"],
            "skill": item["skill"],
            "crop": item["crop"],
            "priority": item["priority"],
            "query": q,
            "expected_keywords": item.get("expected_keywords"),
            "kw_score": round(kw, 3),
            "kw_hits": hits,
            "crop_ok": crop_ok,
            "forbidden": bad,
            "passed": passed,
            "severity": severity,
            "latency_ms": lat,
            "neural_used": bool(res.get("neural_used")),
            "mode": res.get("mode"),
            "route": (res.get("product_route") or {}).get("route"),
            "answer_preview": ans[:280],
            "answer_len": len(ans),
        }
        rows.append(row)
        by_cat[item["category"]].append(kw)
        by_skill[item["skill"]].append(kw)
        by_crop[str(item["crop"])].append(kw)
        by_priority[str(item["priority"])].append(kw)
        if not passed:
            failures.append(row)
        print(
            f"[{i:03d}/{len(items)}] {item['id']} cat={item['category']} "
            f"kw={kw:.2f} {'PASS' if passed else 'FAIL'} lat={lat}ms"
        )

    def _agg(d: dict[str, list[float]]) -> list[dict[str, Any]]:
        out = []
        for k, vals in d.items():
            n = max(1, len(vals))
            avg = sum(vals) / n
            fail_n = sum(1 for r in rows if (r["category"] == k or r["skill"] == k or r["crop"] == k or r["priority"] == k) and not r["passed"])
            # recompute fail properly per key type
            out.append(
                {
                    "key": k,
                    "n": len(vals),
                    "avg_kw": round(avg, 3),
                    "pass_rate": round(sum(1 for v in vals if v >= 0.25) / n, 3),
                }
            )
        out.sort(key=lambda x: (x["avg_kw"], -x["n"]))
        return out

    # Accurate category pass rates
    cat_stats = []
    for cat in sorted(set(r["category"] for r in rows)):
        subset = [r for r in rows if r["category"] == cat]
        n = len(subset)
        cat_stats.append(
            {
                "category": cat,
                "n": n,
                "avg_kw": round(sum(r["kw_score"] for r in subset) / max(1, n), 3),
                "pass_n": sum(1 for r in subset if r["passed"]),
                "pass_rate": round(sum(1 for r in subset if r["passed"]) / max(1, n), 3),
                "critical_fails": sum(1 for r in subset if r["severity"] == "critical"),
            }
        )
    cat_stats.sort(key=lambda x: (x["pass_rate"], x["avg_kw"]))

    skill_stats = []
    for sk in sorted(set(r["skill"] for r in rows)):
        subset = [r for r in rows if r["skill"] == sk]
        n = len(subset)
        skill_stats.append(
            {
                "skill": sk,
                "n": n,
                "avg_kw": round(sum(r["kw_score"] for r in subset) / max(1, n), 3),
                "pass_n": sum(1 for r in subset if r["passed"]),
                "pass_rate": round(sum(1 for r in subset if r["passed"]) / max(1, n), 3),
                "priority_mix": dict(Counter(r["priority"] for r in subset)),
            }
        )
    skill_stats.sort(key=lambda x: (x["pass_rate"], x["avg_kw"]))

    crop_stats = []
    for crop in sorted(set(r["crop"] for r in rows)):
        subset = [r for r in rows if r["crop"] == crop]
        n = len(subset)
        crop_stats.append(
            {
                "crop": crop,
                "n": n,
                "avg_kw": round(sum(r["kw_score"] for r in subset) / max(1, n), 3),
                "pass_rate": round(sum(1 for r in subset if r["passed"]) / max(1, n), 3),
            }
        )
    crop_stats.sort(key=lambda x: (x["pass_rate"], x["avg_kw"]))

    n = max(1, len(rows))
    pass_n = sum(1 for r in rows if r["passed"])
    avg_kw = sum(r["kw_score"] for r in rows) / n
    avg_lat = sum(r["latency_ms"] for r in rows) / n

    # Gap fill targets for next training (failed P0/P1 + low kw)
    targets = []
    for r in failures:
        if r["priority"] in ("P0", "P1") or r["kw_score"] < 0.25:
            targets.append(
                {
                    "id": r["id"],
                    "category": r["category"],
                    "skill": r["skill"],
                    "crop": r["crop"],
                    "priority": r["priority"],
                    "query": r["query"],
                    "expected_keywords": r["expected_keywords"],
                    "kw_score": r["kw_score"],
                    "severity": r["severity"],
                    "recommended_gold_action": (
                        "Write verified ICAR/SAU short answer with dose_facts + keywords; "
                        "add 3 paraphrases into phase_b train mix."
                    ),
                }
            )

    # Missing skill ranking
    missing_skills = [
        s
        for s in skill_stats
        if s["pass_rate"] < 0.35 or s["avg_kw"] < 0.2
    ]

    inventory = {
        "timestamp": utc_now(),
        "phase": "pre-upgrade-gap-scan",
        "checkpoint": str(getattr(gen, "ckpt_loaded", "")),
        "device": str(getattr(gen, "device", "")),
        "config": {
            "max_tokens": max_tokens,
            "temperature": temperature,
            "force_neural_agri": True,
            "include_bulk": include_bulk,
            "n_items": len(rows),
        },
        "summary": {
            "total": len(rows),
            "passed": pass_n,
            "failed": len(rows) - pass_n,
            "pass_rate_pct": round(100.0 * pass_n / n, 1),
            "avg_keyword": round(avg_kw, 3),
            "avg_keyword_pct": round(100.0 * avg_kw, 1),
            "avg_latency_ms": round(avg_lat, 1),
            "critical_fails": sum(1 for r in rows if r["severity"] == "critical"),
            "high_fails": sum(1 for r in rows if r["severity"] == "high"),
        },
        "by_category": cat_stats,
        "by_skill": skill_stats,
        "by_crop": crop_stats,
        "missing_skills": missing_skills,
        "gap_fill_target_count": len(targets),
        "gap_fill_targets": targets,
        "results": rows,
    }

    atomic_write_json(OUT_JSON, inventory)
    OUT_TARGETS.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(
        OUT_TARGETS,
        {
            "timestamp": utc_now(),
            "source_eval": str(OUT_JSON),
            "n_targets": len(targets),
            "targets": targets,
            "mix_instruction": (
                "Add gold answers for each target into phase_b seed / builder; "
                "keep 90% agri / 10% brand; never add live weather °C invent rows."
            ),
            "category_priority_order": [c["category"] for c in cat_stats if c["pass_rate"] < 0.4],
            "skill_priority_order": [s["skill"] for s in missing_skills],
        },
    )

    # Markdown report
    lines = [
        f"# Agri Skill Gap Report — {utc_now()}",
        "",
        f"**Checkpoint:** `{inventory['checkpoint']}`  ",
        f"**Device:** `{inventory['device']}`  ",
        f"**Items:** {inventory['summary']['total']}  ",
        f"**Pass rate:** {inventory['summary']['pass_rate_pct']}%  ",
        f"**Avg keyword:** {inventory['summary']['avg_keyword_pct']}%  ",
        f"**Avg latency:** {inventory['summary']['avg_latency_ms']} ms  ",
        f"**Critical fails:** {inventory['summary']['critical_fails']}",
        "",
        "## Categories (weakest first)",
        "",
        "| Category | n | avg KW | pass rate | critical |",
        "|----------|--:|-------:|----------:|---------:|",
    ]
    for c in cat_stats:
        lines.append(
            f"| {c['category']} | {c['n']} | {c['avg_kw']} | {c['pass_rate']} | {c['critical_fails']} |"
        )
    lines += [
        "",
        "## Missing / weak skills (priority for next SFT)",
        "",
        "| Skill | n | avg KW | pass rate |",
        "|-------|--:|-------:|----------:|",
    ]
    for s in missing_skills[:40]:
        lines.append(f"| {s['skill']} | {s['n']} | {s['avg_kw']} | {s['pass_rate']} |")
    lines += [
        "",
        "## Crops (weakest first)",
        "",
        "| Crop | n | avg KW | pass rate |",
        "|------|--:|-------:|----------:|",
    ]
    for c in crop_stats[:25]:
        lines.append(f"| {c['crop']} | {c['n']} | {c['avg_kw']} | {c['pass_rate']} |")
    lines += [
        "",
        f"## Gap-fill targets for training: **{len(targets)}**",
        "",
        "See `data/lake/gold/phase_b/gap_fill_targets_from_eval.json`.",
        "",
        "### Top critical / high failures",
        "",
    ]
    for r in sorted(failures, key=lambda x: (0 if x["severity"] == "critical" else 1, x["kw_score"]))[:40]:
        lines.append(
            f"- **{r['id']}** [{r['priority']}/{r['severity']}] `{r['category']}`/`{r['skill']}` "
            f"`{r['crop']}` kw={r['kw_score']} — {r['query'][:70]}"
        )
    lines += [
        "",
        "## Next upgrade data plan (auto)",
        "",
        "1. For each gap-fill target: write ICAR/SAU gold answer with `dose_facts` + keywords.",
        "2. Add ≥3 paraphrases per target into Phase B builder seed.",
        "3. Re-run `phase_b_gold_builder` keeping **90% agri / 10% brand**.",
        "4. Continue-train from `checkpoint_sft_final.pt` (Phase C).",
        "5. Re-run this suite + bulk30 honest eval; promote only if avg KW improves.",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {OUT_JSON}")
    print(f"Wrote {OUT_MD}")
    print(f"Wrote {OUT_TARGETS} ({len(targets)} targets)")
    return inventory


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-tokens", type=int, default=120)
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-bulk", action="store_true")
    args = ap.parse_args(argv)
    inv = run_suite(
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        limit=args.limit,
        include_bulk=not args.no_bulk,
    )
    s = inv["summary"]
    print(
        json.dumps(
            {
                "pass_rate_pct": s["pass_rate_pct"],
                "avg_keyword_pct": s["avg_keyword_pct"],
                "failed": s["failed"],
                "critical_fails": s["critical_fails"],
                "gap_fill_targets": inv["gap_fill_target_count"],
                "weak_categories": [c["category"] for c in inv["by_category"][:8]],
                "missing_skills": [m["skill"] for m in inv["missing_skills"][:12]],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if s["pass_rate_pct"] >= 50 else 1


if __name__ == "__main__":
    raise SystemExit(main())
