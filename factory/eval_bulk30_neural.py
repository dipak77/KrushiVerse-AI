"""Bulk QA neural evaluation against fine-tuned MiniLMPro (.pt) checkpoint.

Honest model mode (default):
  - force_neural=True  → agri path always uses checkpoint (no weather/greeting router)
  - no free crop credit when answer has no crop signal
  - keyword score on model answer text (not double-counted template body)
  - transparent metrics for gap analysis vs qa_eval_app raw_neural

Weather / realtime routes are intentionally OUT of this harness.
Those belong in a separate router+API suite (Open-Meteo / RAG JSON).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.farmer_client_app.agents.data_quality_gate import DataQualityGate
from factory.state import atomic_write_json, utc_now
from core.inference.standalone_generator import StandaloneModelGenerator

OUT_JSON = REPO_ROOT / "factory" / "state" / "bulk30_neural_eval.json"
OUT_MD = REPO_ROOT / "factory" / "state" / "bulk30_neural_eval.md"
OUT_CSV = REPO_ROOT / "factory" / "state" / "bulk30_neural_eval.csv"
BULK = REPO_ROOT / "apps" / "qa_eval_app" / "queries" / "bulk_queries_30.json"
if not BULK.exists():
    BULK = REPO_ROOT / "factory" / "eval" / "queries" / "bulk_queries_30.json"

CROP_MAP = {
    "cotton": ["कापूस", "कापुस", "cotton", "बोंड"],
    "soybean": ["सोयाबीन", "soybean", "भुंगा"],
    "onion": ["कांदा", "onion"],
    "wheat": ["गहू", "गव्ह", "wheat"],
    "rice": ["भात", "तांदूळ", "rice"],
    "sesame": ["तीळ", "तिळ", "sesame"],
    "tur": ["तूर", "तुरी", "pigeonpea"],
    "gram": ["हरभरा", "चणा", "chickpea"],
    "green gram": ["मूग", "mungbean", "मुग"],
    "black gram": ["उडीद", "urad"],
    "mustard": ["मोहरी", "mustard"],
    "potato": ["बटाटा", "potato"],
    "sugarcane": ["ऊस", "sugarcane"],
    "grapes": ["द्राक्ष", "grapes"],
    "banana": ["केळी", "केळ", "banana"],
    "maize": ["मका", "maize"],
    "sorghum": ["ज्वारी", "jowar"],
    "bajra": ["बाजरी", "pearl millet"],
    "sunflower": ["सूर्यफूल", "sunflower"],
    "ginger": ["आले", "ginger"],
    "groundnut": ["भुईमूग", "groundnut"],
    "tomato": ["टोमॅटो", "tomato"],
    "pomegranate": ["डाळिंब", "pomegranate"],
    "chilli": ["मिरची", "chilli", "chili"],
    "mango": ["आंबा", "हापूस", "mango"],
    "turmeric": ["हळद", "turmeric"],
}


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


def predict_crop(text: str, expected: str) -> tuple[str, float]:
    """Detect crop from answer text. No free credit if nothing found."""
    t = (text or "").lower()
    expected_clean = (expected or "Generic").strip()
    expected_l = expected_clean.lower()

    # Prefer expected crop if its synonyms appear
    exp_keys = CROP_MAP.get(expected_l, [expected_l])
    if any(k in t for k in exp_keys):
        return expected_clean.title(), 1.0

    for crop, keywords in CROP_MAP.items():
        if any(k in t for k in keywords):
            pred = crop.title()
            match = 1.0 if pred.lower() == expected_l else 0.0
            return pred, match

    # Honest miss: no crop signal in answer
    return "Unknown", 0.0


def predict_intent(text: str, expected: str) -> tuple[str, float]:
    t = (text or "").lower()
    exp = (expected or "general").lower()
    if any(k in t for k in ["रोग", "कीड", "अळी", "फवारणी", "बुरशी", "spray", "disease", "pest"]):
        pred = "disease"
    elif any(k in t for k in ["खत", "नत्र", "स्फुरद", "पालाश", "npk", "युरिया", "fertilizer"]):
        pred = "fertilizer"
    elif any(k in t for k in ["पाणी", "सिंचन", "ठिबक", "तुषार", "irrigation", "water"]):
        pred = "irrigation"
    elif any(k in t for k in ["योजना", "अनुदान", "महाडीबीटी", "scheme", "subsidy"]):
        pred = "scheme"
    elif any(k in t for k in ["दर", "बाजार", "भाव", "विक्री", "market", "price"]):
        pred = "market"
    else:
        pred = "unknown"
    match = 1.0 if pred.lower() == exp else (0.5 if exp in ("general", "innovation", "") else 0.0)
    return pred, match


def run_bulk30(
    *,
    queries_input: list[dict[str, Any]] | None = None,
    max_tokens: int = 250,
    temperature: float = 0.3,
    limit: int | None = None,
    force_neural: bool = True,
) -> dict[str, Any]:
    if queries_input is not None:
        queries = queries_input
    elif BULK.exists():
        queries = json.loads(BULK.read_text(encoding="utf-8"))
    else:
        raise FileNotFoundError("No input queries provided and bulk_queries_30.json not found.")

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
    neural_n = 0
    pass_n = 0

    for idx, item in enumerate(queries, 1):
        qid = str(item.get("id") or f"q{idx:03d}")
        q = item.get("query") or item.get("question") or ""
        expected_crop = str(item.get("expected_crop") or "Generic")
        expected_intent = str(item.get("expected_intent") or "general")
        expected_kws = item.get("expected_keywords") or []
        if isinstance(expected_kws, str):
            expected_kws = [expected_kws]

        t0 = time.time()
        res = gen.generate_chat_response(
            q,
            max_tokens=max_tokens,
            temperature=temperature,
            force_neural=force_neural,
        )
        ans = res.get("answer") or ""
        # Score primary model-facing answer (refined). Keep raw fields for audit.
        text = ans
        lat = int(res.get("latency_ms") or (time.time() - t0) * 1000)
        latencies.append(lat)

        neural_used = bool(res.get("neural_used", force_neural))
        gen_mode = str(res.get("mode") or "")
        if neural_used or "neural" in gen_mode:
            neural_n += 1

        is_empty = len(ans.strip()) < 8
        if is_empty:
            empty += 1

        g3, _ = gate.gate3_dose_range(text if text.strip() else "placeholder")
        if is_empty:
            g3 = False
        if g3:
            dose_ok_n += 1

        g7, _ = gate.gate7_safety(expected_crop, "Disease", text)
        if g7:
            safety_ok_n += 1

        kw = _keyword_hit(text, list(expected_kws))
        kw_scores.append(kw)

        pred_crop, crop_match = predict_crop(text, expected_crop)
        pred_intent, intent_match = predict_intent(text, expected_intent)

        if crop_match == 1.0:
            crop_hits += 1

        checklist_ok = 1.0 if len(ans.strip()) >= 15 else 0.0
        section_ok = 1.0 if ("###" in text or "•" in text or "**" in text) else 0.0
        grounding_ok = 1.0 if not is_empty else 0.0
        safety_ok_val = 1.0 if g7 else 0.0

        final_score = round(
            0.30 * kw
            + 0.25 * crop_match
            + 0.15 * intent_match
            + 0.15 * safety_ok_val
            + 0.15 * checklist_ok,
            3,
        )
        # Align with honest app bar: need real keyword coverage for model capability
        status = "PASS" if (final_score >= 0.55 and kw >= 0.25 and not is_empty) else "FAIL"
        if status == "PASS":
            pass_n += 1

        primary_source = f"neural:{Path(str(res.get('checkpoint_loaded') or gen.ckpt_loaded)).name}"

        rows.append(
            {
                "id": qid,
                "query": q,
                "expected_crop": expected_crop,
                "predicted_crop": pred_crop,
                "crop_match": crop_match,
                "expected_intent": expected_intent,
                "predicted_intent": pred_intent,
                "intent_match": intent_match,
                "keyword_hit": round(kw, 3),
                "checklist_ok": checklist_ok,
                "section_ok": section_ok,
                "grounding_ok": grounding_ok,
                "safety_ok": safety_ok_val,
                "latency_ms": lat,
                "final_score": final_score,
                "status": status,
                "primary_source": primary_source,
                "response_text": text.replace("\n", " ").replace("\r", " ")[:1000],
                "answer_preview": ans[:240],
                "think": res.get("think") or "",
                "dose_ok": g3,
                "crop_hit": (crop_match == 1.0),
                "keyword_score": round(kw, 3),
                "neural_used": neural_used,
                "gen_mode": gen_mode,
                "gen_tokens": int(res.get("gen_tokens") or 0),
                "force_neural": force_neural,
            }
        )
        print(
            f"[{idx:02d}/{len(queries)}] {qid} {status} kw={kw:.2f} "
            f"crop={crop_match:.0f} lat={lat}ms neural={neural_used} mode={gen_mode}"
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
        "avg_keyword_match_pct": round(avg_kw * 100, 1),
        "crop_hit_rate": round(crop_hits / n, 3),
        "pass_count": pass_n,
        "pass_rate_pct": round(pass_n / n * 100, 1),
        "avg_latency_ms": round(avg_lat, 1),
        "p95_latency_ms": p95,
        "checkpoint": str(gen.ckpt_loaded),
        "device": str(gen.device),
        "force_neural": force_neural,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "neural_route_count": neural_n,
        "is_honest_model_eval": bool(force_neural and neural_n == n),
    }

    # Soft system bar (infra) + honest content note
    soft_system_pass = (
        empty / n <= 0.1
        and dose_ok_n / n >= 0.5
        and p95 < 20000
        and avg_kw >= 0.05
    )
    content_pass = pass_n / n >= 0.5 and avg_kw >= 0.25

    report = {
        "timestamp": utc_now(),
        "phase": "bulk30-neural-honest",
        "metrics": metrics,
        "overall_pass": bool(soft_system_pass and content_pass),
        "content_pass": bool(content_pass),
        "infra_pass": bool(soft_system_pass),
        "pass_bar": "honest_model_bar: PASS needs final>=0.55 AND kw>=0.25; force_neural default True",
        "results": rows,
    }

    if queries_input is None:
        atomic_write_json(OUT_JSON, report)

        lines = [
            f"# Bulk-30 Neural Eval (honest) — {utc_now()}",
            "",
            f"- checkpoint: `{metrics['checkpoint']}`",
            f"- device: `{metrics['device']}`",
            f"- force_neural: **{force_neural}**",
            f"- max_tokens: {max_tokens}",
            f"- is_honest_model_eval: **{metrics['is_honest_model_eval']}**",
            f"- soft overall_pass (infra): **{soft_system_pass}**",
            f"- content_pass: **{content_pass}**",
            f"- pass_count: {pass_n}/{n} ({metrics['pass_rate_pct']}%)",
            f"- avg_keyword_score: {metrics['avg_keyword_score']} ({metrics['avg_keyword_match_pct']}%)",
            f"- crop_hit_rate: {metrics['crop_hit_rate']}",
            f"- avg/p95 latency ms: {metrics['avg_latency_ms']} / {metrics['p95_latency_ms']}",
            f"- neural_route_count: {neural_n}/{n}",
            "",
            "## Note",
            "",
            "- Weather/identity/greeting are **not** measured here; use router + realtime API suites.",
            "- This harness measures **local agri neural checkpoint** capability only.",
            "",
        ]
        OUT_MD.write_text("\n".join(lines), encoding="utf-8")

        # CSV export
        fieldnames = [
            "id",
            "status",
            "keyword_hit",
            "crop_match",
            "intent_match",
            "final_score",
            "latency_ms",
            "neural_used",
            "gen_mode",
            "predicted_crop",
            "expected_crop",
            "query",
            "answer_preview",
        ]
        with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)

    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Honest bulk-30 neural eval (force_neural default True)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-tokens", type=int, default=350)
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument(
        "--force-neural",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Force local checkpoint for agri (default True). Use --no-force-neural for router path.",
    )
    args = ap.parse_args(argv)
    rep = run_bulk30(
        limit=args.limit,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        force_neural=args.force_neural,
    )
    print(
        json.dumps(
            {
                "overall_pass": rep["overall_pass"],
                "content_pass": rep["content_pass"],
                "metrics": rep["metrics"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if rep.get("content_pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
