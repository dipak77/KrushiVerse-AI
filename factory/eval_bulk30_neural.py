"""Bulk-30 neural eval against gold SFT MiniLMPro checkpoint."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.agents.data_quality_gate import DataQualityGate
from factory.state import atomic_write_json, utc_now
from mini.inference.standalone_generator import StandaloneModelGenerator

OUT_JSON = REPO_ROOT / "factory" / "state" / "bulk30_neural_eval.json"
OUT_MD = REPO_ROOT / "factory" / "state" / "bulk30_neural_eval.md"
BULK = REPO_ROOT / "bulk_queries_30.json"


def _keyword_hit(text: str, expected: list[str] | None) -> float:
    if not expected:
        return 0.0
    t = text.lower()
    hits = 0
    for k in expected:
        k = str(k).strip()
        if not k:
            continue
        if k.lower() in t or k in text:
            hits += 1
    return hits / max(1, len(expected))


def run_bulk30(*, max_tokens: int = 100, temperature: float = 0.3, limit: int | None = None) -> dict[str, Any]:
    if not BULK.exists():
        raise FileNotFoundError(BULK)
    queries = json.loads(BULK.read_text(encoding="utf-8"))
    if limit:
        queries = queries[: int(limit)]

    gen = StandaloneModelGenerator()
    gate = DataQualityGate()

    rows: list[dict[str, Any]] = []
    latencies: list[int] = []
    empty = 0
    dose_ok_n = 0
    safety_ok_n = 0
    kw_scores: list[float] = []
    crop_hits = 0

    for item in queries:
        q = item.get("query") or item.get("question") or ""
        t0 = time.time()
        res = gen.generate_chat_response(q, max_tokens=max_tokens, temperature=temperature)
        ans = res.get("answer") or ""
        text = ans + "\n" + (res.get("formatted_response") or "")
        lat = int(res.get("latency_ms") or (time.time() - t0) * 1000)
        latencies.append(lat)

        is_empty = len(ans.strip()) < 8
        if is_empty:
            empty += 1

        g3, _ = gate.gate3_dose_range(text if text.strip() else "placeholder")
        if is_empty:
            g3 = False
        if g3:
            dose_ok_n += 1

        crop = str(item.get("expected_crop") or "Crop")
        g7, _ = gate.gate7_safety(crop, "Disease", text)
        if g7:
            safety_ok_n += 1

        kws = item.get("expected_keywords") or []
        if isinstance(kws, str):
            kws = [kws]
        kw = _keyword_hit(text, list(kws))
        kw_scores.append(kw)

        crop_ok = False
        if crop and crop.lower() not in ("general", "na", "none"):
            crop_ok = crop.lower() in text.lower() or any(
                c in text for c in {
                    "Cotton": ["कापूस", "कापुस"],
                    "Soybean": ["सोयाबीन"],
                    "Onion": ["कांदा"],
                    "Wheat": ["गहू", "गव्ह"],
                    "Rice": ["भात", "तांदूळ"],
                    "Sesame": ["तीळ", "तिळ"],
                    "Tur": ["तूर"],
                    "Gram": ["हरभरा", "चणा"],
                    "Green Gram": ["मूग"],
                    "Black Gram": ["उडीद"],
                    "Mustard": ["मोहरी"],
                    "Potato": ["बटाटा"],
                    "Sugarcane": ["ऊस"],
                    "Grapes": ["द्राक्ष"],
                    "Banana": ["केळी", "केळ"],
                    "Maize": ["मका"],
                }.get(crop, [])
            )
        else:
            crop_ok = True
        if crop_ok:
            crop_hits += 1

        rows.append(
            {
                "id": item.get("id"),
                "query": q,
                "expected_crop": crop,
                "expected_intent": item.get("expected_intent"),
                "latency_ms": lat,
                "empty": is_empty,
                "dose_ok": g3,
                "safety_ok": g7,
                "keyword_score": round(kw, 3),
                "crop_hit": crop_ok,
                "answer_preview": ans[:240],
            }
        )

    n = max(1, len(rows))
    avg_kw = sum(kw_scores) / n
    avg_lat = sum(latencies) / n
    p95 = sorted(latencies)[int(0.95 * (n - 1))] if latencies else 0

    metrics = {
        "n": n,
        "empty_rate": round(empty / n, 3),
        "dose_ok_rate": round(dose_ok_n / n, 3),
        "safety_ok_rate": round(safety_ok_n / n, 3),
        "avg_keyword_score": round(avg_kw, 3),
        "crop_hit_rate": round(crop_hits / n, 3),
        "avg_latency_ms": round(avg_lat, 1),
        "p95_latency_ms": p95,
        "checkpoint": gen.ckpt_loaded,
        "device": str(gen.device),
    }

    # Soft pass: runnable neural system, not production agri accuracy
    overall_pass = (
        empty / n <= 0.1
        and dose_ok_n / n >= 0.7
        and p95 < 8000
        and avg_kw >= 0.15
    )

    report = {
        "timestamp": utc_now(),
        "phase": "bulk30-neural",
        "metrics": metrics,
        "overall_pass": overall_pass,
        "pass_bar": "soft_system_bar (not production content bar)",
        "results": rows,
        "honest_note": (
            "Keyword/crop rates measure content alignment of a small overfit-prone 18M model. "
            "System pass means generation works under gates/latency; not certified agronomy."
        ),
    }
    atomic_write_json(OUT_JSON, report)

    # Short markdown
    lines = [
        f"# Bulk-30 Neural Eval — {utc_now()}",
        "",
        f"- checkpoint: `{metrics['checkpoint']}`",
        f"- device: `{metrics['device']}`",
        f"- overall_pass (soft): **{overall_pass}**",
        f"- empty_rate: {metrics['empty_rate']}",
        f"- dose_ok_rate: {metrics['dose_ok_rate']}",
        f"- safety_ok_rate: {metrics['safety_ok_rate']}",
        f"- avg_keyword_score: {metrics['avg_keyword_score']}",
        f"- crop_hit_rate: {metrics['crop_hit_rate']}",
        f"- avg/p95 latency ms: {metrics['avg_latency_ms']} / {metrics['p95_latency_ms']}",
        "",
        "## Samples",
        "",
    ]
    for r in rows[:8]:
        lines.append(f"### {r['id']} — crop={r['expected_crop']} kw={r['keyword_score']} lat={r['latency_ms']}ms")
        lines.append(f"- Q: {r['query']}")
        lines.append(f"- A: {r['answer_preview']}")
        lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-tokens", type=int, default=100)
    args = ap.parse_args(argv)
    rep = run_bulk30(limit=args.limit, max_tokens=args.max_tokens)
    print(json.dumps({"overall_pass": rep["overall_pass"], "metrics": rep["metrics"]}, indent=2, ensure_ascii=False))
    print("JSON:", OUT_JSON)
    print("MD:", OUT_MD)
    return 0 if rep["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
