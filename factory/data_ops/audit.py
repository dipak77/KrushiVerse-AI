"""Full quality audit of training lake against 8-gate DataQualityGate."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, deque
from pathlib import Path
from typing import Any

from products.farmer.agents.data_quality_gate import DataQualityGate
from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
AUDIT_PATH = REPO_ROOT / "factory" / "state" / "quality_audit.json"
READINESS_PATH = REPO_ROOT / "factory" / "state" / "data_readiness.json"


def _text(rec: dict[str, Any]) -> str:
    return str(rec.get("content_mr") or rec.get("content_en") or rec.get("answer") or rec.get("response") or "")


def run_quality_audit(
    *,
    train_path: str | Path | None = None,
    sample_size: int = 5000,
    write: bool = True,
) -> dict[str, Any]:
    path = Path(train_path or REPO_ROOT / "data" / "lake" / "training" / "synth_records.jsonl")
    gate = DataQualityGate()
    fail_gate: Counter[str] = Counter()
    cats: Counter[str] = Counter()
    crops: Counter[str] = Counter()
    len_hist: Counter[str] = Counter()
    pass_n = 0
    total = 0
    thin = 0
    en_only = 0
    examples: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()
    recent_texts: deque[str] = deque(maxlen=64)

    if not path.exists():
        report = {"timestamp": utc_now(), "error": f"missing {path}", "ready_for_training": False}
        if write:
            atomic_write_json(AUDIT_PATH, report)
            atomic_write_json(READINESS_PATH, report)
        return report

    with path.open(encoding="utf-8", errors="ignore") as f:
        for line in f:
            if total >= sample_size:
                break
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except Exception:
                fail_gate["json"] += 1
                total += 1
                continue
            total += 1
            text = _text(rec)
            cats[str(rec.get("category") or "NA").lower()] += 1
            crops[str(rec.get("crop") or "NA")] += 1
            if len(text) < 120:
                thin += 1
            if len(re.findall(r"[\u0900-\u097F]", text)) < 5:
                en_only += 1
            if len(text) < 100:
                len_hist["<100"] += 1
            elif len(text) < 300:
                len_hist["100-299"] += 1
            elif len(text) < 800:
                len_hist["300-799"] += 1
            else:
                len_hist["800+"] += 1

            norm_hash = hashlib.sha1(" ".join(text.lower().split()).encode("utf-8", errors="ignore")).hexdigest()
            is_exact_dup = norm_hash in seen_hashes
            if text:
                seen_hashes.add(norm_hash)
            ok, results, reasons = gate.evaluate_8_gates(rec, existing_corpus=list(recent_texts))
            if is_exact_dup and results.get("gate5_dedup", True):
                ok = False
                results["gate5_dedup"] = False
                reasons.append("Gate 5 Failed: Exact duplicate text detected.")
            if text:
                recent_texts.append(text)
            if ok:
                pass_n += 1
            else:
                for rsn in reasons:
                    m = re.search(r"Gate (\d+)", rsn)
                    fail_gate[m.group(1) if m else "other"] += 1
                if len(examples) < 8:
                    examples.append(
                        {
                            "id": rec.get("id"),
                            "crop": rec.get("crop"),
                            "category": rec.get("category"),
                            "ans_len": len(text),
                            "source": str(rec.get("source_url") or rec.get("source") or "")[:120],
                            "reasons": reasons[:4],
                        }
                    )

    pass_rate = round(pass_n / max(1, total), 4)

    # Coverage vs super_quality_config
    targets = {}
    cfg_path = REPO_ROOT / "configs" / "super_quality_config.json"
    if cfg_path.exists():
        try:
            targets = json.loads(cfg_path.read_text(encoding="utf-8")).get("target_categories") or {}
        except Exception:
            targets = {}

    # synth_pro size truth
    pro = REPO_ROOT / "data" / "lake" / "training" / "synth_pro_30k.jsonl"
    pro_lines = 0
    if pro.exists():
        with pro.open(encoding="utf-8", errors="ignore") as f:
            pro_lines = sum(1 for ln in f if ln.strip())

    gaps = []
    for cat, need in targets.items():
        have = cats.get(cat.lower(), 0) + cats.get(cat, 0)
        # map common aliases
        aliases = {
            "Crop": ["crop"],
            "Disease": ["disease"],
            "Soil": ["soil"],
            "Fertilizer": ["fertilizer"],
            "Scheme": ["scheme"],
            "Market": ["market"],
            "Advisory": ["advisory"],
            "Seed Variety": ["seed", "seed variety", "variety"],
            "Irrigation": ["irrigation"],
            "Climate Zone": ["climate", "weather", "climate zone"],
        }
        have = 0
        for a in aliases.get(cat, [cat.lower()]):
            have += cats.get(a, 0)
        if have < int(need):
            gaps.append({"category": cat, "have_in_sample": have, "target": need, "deficit": int(need) - have})

    ready = (
        pass_rate >= 0.85
        and total >= 1000
        and thin / max(1, total) < 0.15
    )

    report = {
        "timestamp": utc_now(),
        "phase": "SQ-0-audit",
        "path": str(path.resolve().relative_to(REPO_ROOT.resolve())) if path.resolve().is_relative_to(REPO_ROOT.resolve()) else str(path),
        "sampled": total,
        "gate_pass_count": pass_n,
        "gate_pass_rate": pass_rate,
        "fail_by_gate": dict(fail_gate),
        "thin_lt_120": thin,
        "en_only_approx": en_only,
        "length_histogram": dict(len_hist),
        "top_categories": cats.most_common(15),
        "top_crops": crops.most_common(15),
        "failure_examples": examples,
        "category_gaps_vs_config": gaps,
        "synth_pro_30k_actual_lines": pro_lines,
        "synth_pro_30k_is_misnamed": pro_lines < 1000,
        "ready_for_training": ready,
        "go_no_go": "NO-GO" if not ready else "GO",
        "blockers": [
            msg
            for cond, msg in [
                (pass_rate < 0.85, f"gate_pass_rate {pass_rate} < 0.85 — run enhance + gold filter"),
                (thin / max(1, total) >= 0.15, f"thin answers {thin}/{total} — enhance Phase C"),
                (pro_lines < 1000, f"synth_pro_30k has only {pro_lines} lines — do not use as 30k SFT"),
                (bool(gaps), f"{len(gaps)} category gaps vs super_quality_config"),
            ]
            if cond
        ],
        "next_phases": ["SQ-1 provenance", "SQ-2 enhance", "SQ-3 gold filter", "SQ-4 corpus/tokenizer"],
    }

    readiness = {
        "timestamp": utc_now(),
        "ready_for_model_factory": ready,
        "go_no_go": report["go_no_go"],
        "gate_pass_rate_sample": pass_rate,
        "blockers": report["blockers"],
        "quality_audit": str(AUDIT_PATH.relative_to(REPO_ROOT)),
        "plan": "docs/models/v3_18M_pro/DATA_QUALITY_PLAN_v3.md",
    }

    if write:
        atomic_write_json(AUDIT_PATH, report)
        atomic_write_json(READINESS_PATH, readiness)
    return report


if __name__ == "__main__":
    print(json.dumps(run_quality_audit(), indent=2)[:5000])
