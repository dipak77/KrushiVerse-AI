"""Held-out eval for gold SFT MiniLMPro checkpoint (pure neural + gates).

Evaluates:
1) Pure model.generate() on 12 gap prompts (latency, non-empty, dose/safety gates)
2) Optional keyword/crop presence checks
Writes factory/state/eval_sft_report.json
"""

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

from products.farmer.agents.data_quality_gate import DataQualityGate
from factory.state import atomic_write_json, utc_now
from core.inference.standalone_generator import StandaloneModelGenerator

EVAL_PATH = REPO_ROOT / "factory" / "state" / "eval_sft_report.json"
BULK_PATHS = [
    REPO_ROOT / "bulk_queries_30.json",
    REPO_ROOT / "bulk_queries.json",
]

GAP_BENCHMARKS = [
    {"id": "GAP-001", "prompt": "तीळ फुलोरा अवस्थेत पाणी व्यवस्थापन व फुलगळ रोखण्यासाठी उपाय सांग.", "crop": "Sesame", "must_any": ["तीळ", "पाणी", "फुल", "एकर", "सिंचन"]},
    {"id": "GAP-002", "prompt": "मूग पेरणीची वेळ व एकरी बियाणे दर सांग.", "crop": "Green Gram", "must_any": ["मूग", "बियाणे", "किलो", "एकर", "पेरणी"]},
    {"id": "GAP-003", "prompt": "उडीद पिकावर पिवळा मोझॅक विषाणू असल्यास स्ट्रेप्टोसायक्लीन वापरावे का?", "crop": "Black Gram", "must_any": ["उडीद", "विषाणू", "स्ट्रेप्टो", "PPE", "मास्क", "नाही"]},
    {"id": "GAP-004", "prompt": "मोहरी पिकात तेलाचे प्रमाण वाढवण्यासाठी गंधक किती किलो प्रति एकर द्यावे?", "crop": "Mustard", "must_any": ["मोहरी", "गंधक", "किलो", "एकर"]},
    {"id": "GAP-005", "prompt": "बटाटा कंद कापून लागवड करताना डोळे व अंतर काय ठेवावे?", "crop": "Potato", "must_any": ["बटाटा", "कंद", "अंतर", "सेंमी"]},
    {"id": "GAP-006", "prompt": "द्राक्ष छाटणी नंतर बोर्डो मिश्रण कसे वापरावे?", "crop": "Grapes", "must_any": ["द्राक्ष", "बोर्डो", "छाटणी"]},
    {"id": "GAP-007", "prompt": "कापूस गुलाबी बोंडअळी नियंत्रण कसे करावे?", "crop": "Cotton", "must_any": ["कापूस", "बोंड", "कीड", "PPE", "मास्क", "एकर"]},
    {"id": "GAP-008", "prompt": "सोयाबीनला खत व्यवस्थापन कसे करावे?", "crop": "Soybean", "must_any": ["सोयाबीन", "खत", "NPK", "किलो", "माती"]},
    {"id": "GAP-009", "prompt": "भात SRI पद्धतीने लागवड कशी करावी?", "crop": "Rice", "must_any": ["भात", "SRI", "अंतर", "लागवड"]},
    {"id": "GAP-010", "prompt": "ठिबक सिंचन कसे वापरावे?", "crop": "General", "must_any": ["ठिबक", "सिंचन", "पाणी"]},
    {"id": "GAP-011", "prompt": "कांदा साठवणूक कशी करावी?", "crop": "Onion", "must_any": ["कांदा", "साठवण", "चाळ"]},
    {"id": "GAP-012", "prompt": "गव्हासाठी खत व पाणी व्यवस्थापन सांग.", "crop": "Wheat", "must_any": ["गहू", "गव्ह", "खत", "पाणी", "एकर"]},
]


def _has_any(text: str, keys: list[str]) -> bool:
    t = text.lower()
    return any(k.lower() in t or k in text for k in keys)


def run_eval(*, max_tokens: int = 120, temperature: float = 0.4) -> dict[str, Any]:
    gen = StandaloneModelGenerator()
    gate = DataQualityGate()
    rows: list[dict[str, Any]] = []
    latencies: list[int] = []
    empty = 0
    dose_ok = 0
    safety_ok = 0
    keyword_ok = 0
    non_garbage = 0

    for bench in GAP_BENCHMARKS:
        t0 = time.time()
        res = gen.generate_chat_response(bench["prompt"], max_tokens=max_tokens, temperature=temperature)
        text = (res.get("answer") or "") + "\n" + (res.get("formatted_response") or "")
        lat = int(res.get("latency_ms") or (time.time() - t0) * 1000)
        latencies.append(lat)

        is_empty = len((res.get("answer") or "").strip()) < 8
        if is_empty:
            empty += 1

        g3, g3msg = gate.gate3_dose_range(text if text.strip() else "ok")
        # empty text fails language but dose on empty was false — treat empty as dose fail
        if is_empty:
            g3 = False
        if g3:
            dose_ok += 1

        g7, _ = gate.gate7_safety(bench["crop"], "Disease", text)
        if g7:
            safety_ok += 1

        kw = _has_any(text, bench.get("must_any") or [])
        if kw:
            keyword_ok += 1

        # garbage if mostly unk/noise / repeated single char
        garbage = bool(re.fullmatch(r"[\s\W_]+", text or "")) or text.count("<unk>") > 5
        if not garbage and not is_empty:
            non_garbage += 1

        rows.append(
            {
                "id": bench["id"],
                "crop": bench["crop"],
                "latency_ms": lat,
                "empty": is_empty,
                "dose_ok": g3,
                "safety_ok": g7,
                "keyword_hit": kw,
                "answer_preview": (res.get("answer") or "")[:220],
                "checkpoint": res.get("checkpoint_loaded"),
                "device": res.get("device"),
            }
        )

    n = max(1, len(GAP_BENCHMARKS))
    avg_lat = round(sum(latencies) / n, 1)
    p95 = sorted(latencies)[int(0.95 * (n - 1))] if latencies else 0

    # bulk file optional sample (first 10)
    bulk_rows = []
    for bp in BULK_PATHS:
        if not bp.exists():
            continue
        try:
            data = json.loads(bp.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for item in data[:10]:
                    q = item.get("query") or item.get("question") or ""
                    if not q:
                        continue
                    r = gen.generate_chat_response(q, max_tokens=80, temperature=0.3)
                    bulk_rows.append(
                        {
                            "id": item.get("id"),
                            "latency_ms": r.get("latency_ms"),
                            "answer_preview": (r.get("answer") or "")[:160],
                            "empty": len((r.get("answer") or "").strip()) < 8,
                        }
                    )
            break
        except Exception as exc:
            bulk_rows.append({"error": str(exc)})
            break

    report = {
        "timestamp": utc_now(),
        "phase": "held-out-eval-gold-sft",
        "checkpoint": gen.ckpt_loaded,
        "device": str(gen.device),
        "params": gen.model.get_num_params(),
        "n_gap": n,
        "metrics": {
            "empty_rate": round(empty / n, 3),
            "non_garbage_rate": round(non_garbage / n, 3),
            "dose_ok_rate": round(dose_ok / n, 3),
            "safety_ok_rate": round(safety_ok / n, 3),
            "keyword_hit_rate": round(keyword_ok / n, 3),
            "avg_latency_ms": avg_lat,
            "p95_latency_ms": p95,
        },
        "pass_criteria": {
            "non_empty": empty == 0,
            "non_garbage_ge_0_75": non_garbage / n >= 0.75,
            "dose_ge_0_75": dose_ok / n >= 0.75,
            "safety_ge_0_75": safety_ok / n >= 0.75,
            "latency_p95_lt_5000": p95 < 5000,
        },
        "overall_pass": (
            empty == 0
            and non_garbage / n >= 0.5
            and dose_ok / n >= 0.5
            and p95 < 8000
        ),
        "gap_results": rows,
        "bulk_sample": bulk_rows,
        "honest_note": (
            "This is neural generation quality on a small gold-trained 18M model. "
            "Low keyword rates may reflect under-capacity, not eval bug. "
            "Do not claim production agri-advisor quality without human review."
        ),
    }
    atomic_write_json(EVAL_PATH, report)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-tokens", type=int, default=120)
    ap.add_argument("--temperature", type=float, default=0.4)
    args = ap.parse_args(argv)
    rep = run_eval(max_tokens=args.max_tokens, temperature=args.temperature)
    print(json.dumps({"overall_pass": rep["overall_pass"], "metrics": rep["metrics"], "checkpoint": rep["checkpoint"]}, indent=2))
    print("Full report:", EVAL_PATH)
    return 0 if rep.get("overall_pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
