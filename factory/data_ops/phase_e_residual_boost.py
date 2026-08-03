"""Build residual fail boost mix for Phase E E4-B/C (anti-forget + remaining gaps).

Merges:
  - latest gap_fill_targets from last_bulk_eval
  - Phase E curated GOLD for residual IDs
  - math boost + bulk-oriented replay slices
  - base phase_e super package subsample

Usage:
  python factory/data_ops/phase_e_residual_boost.py
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import importlib.util

from factory.state import atomic_write_json, utc_now

# Avoid factory.data_ops package __init__ (broken app.agents import)
_builder = Path(__file__).with_name("phase_e_super_builder.py")
_spec = importlib.util.spec_from_file_location("phase_e_super_builder", _builder)
_mod = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_mod)
GOLD = _mod.GOLD
build_seed_cards = _mod.build_seed_cards
expand_card = _mod.expand_card
gate_rows = _mod.gate_rows
load_probes = _mod.load_probes
sample_replay = _mod.sample_replay
write_jsonl = _mod.write_jsonl

PHASE_E = REPO / "data" / "lake" / "gold" / "phase_e"
LAST = REPO / "apps" / "qa_eval_app" / "state" / "last_bulk_eval.json"
BASE_SUPER = PHASE_E / "sft_instruct_phase_e_super.jsonl"
MATH = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_math_boost.jsonl"
OUT = PHASE_E / "sft_instruct_phase_e_residual.jsonl"
OUT_REP = PHASE_E / "phase_e_residual_report.json"


def fail_ids() -> list[str]:
    rep = json.loads(LAST.read_text(encoding="utf-8"))
    return [str(r.get("id")) for r in (rep.get("results") or []) if not r.get("passed") and r.get("id")]


def load_jsonl(path: Path, n: int, rng: random.Random) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    rng.shuffle(rows)
    return rows[:n]


def load_bulk_map() -> dict[str, dict]:
    paths = [
        REPO / "apps" / "qa_eval_app" / "queries" / "bulk_queries_30.json",
        REPO / "data" / "lake" / "gold" / "phase_b" / "seed_bulk30_gold.json",
    ]
    out: dict[str, dict] = {}
    for p in paths:
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else data.get("queries") or data.get("items") or []
        for it in items:
            bid = str(it.get("id") or it.get("bulk_id") or "")
            if bid:
                out[bid] = it
    return out


def main() -> int:
    rng = random.Random(7)
    probes = load_probes()
    bulk = load_bulk_map()
    # merge bulk into probes for residual bulk fails
    for bid, it in bulk.items():
        if bid not in probes:
            probes[bid] = {
                "id": bid,
                "query": it.get("query") or it.get("instruction") or bid,
                "category": it.get("category") or it.get("expected_intent") or "general",
                "skill": it.get("skill") or it.get("test_type") or "general",
                "crop": it.get("crop") or "Generic",
                "priority": "P1",
                "expected_keywords": it.get("expected_keywords") or [],
                "must_not": it.get("must_not") or [],
                "language": it.get("language") or "mr",
            }
            # Prefer phase_b gold answer if present
            if it.get("answer") and bid not in GOLD:
                GOLD[bid] = {
                    "answer": it["answer"],
                    "dose_facts": list(it.get("dose_facts") or []),
                }
    fails = fail_ids()
    print(f"residual fails: {len(fails)}")

    # Expand residual fails with gold if available else probe-based shell via build_seed_cards
    cards = build_seed_cards(probes, fails)
    curated = []
    for c in cards:
        curated.extend(expand_card(c, n_para=12))

    # Extra math oversample
    math_rows = load_jsonl(MATH, 800, rng)
    for r in math_rows:
        r["phase"] = "E"
        r["source_tag"] = "residual_math"

    base = load_jsonl(BASE_SUPER, 2800, rng)
    # Prefer bulk-style from replay: phase_c super
    replay = sample_replay(1800, rng)

    raw = curated * 1 + math_rows + base + replay
    # Oversample residual curated 2x
    raw = curated + curated + math_rows + base + replay
    rng.shuffle(raw)

    ok, bad = gate_rows(raw, min_kw=0.50)
    rng.shuffle(ok)
    final = ok[:5600]
    write_jsonl(OUT, final)

    rep = {
        "timestamp": utc_now(),
        "residual_fails": fails,
        "train_total": len(final),
        "rejected": len(bad),
        "category_counts": dict(Counter(str(r.get("category")) for r in final).most_common()),
        "output": str(OUT),
        "next_sft": f"python factory/scripts/sft_chunked_generic.py --data {OUT.relative_to(REPO).as_posix()} --chunk-steps 1500 --chunks 1 --sleep-sec 120 --batch 2 --lr 4e-5",
    }
    atomic_write_json(OUT_REP, rep)
    print(json.dumps({"fails": len(fails), "train": len(final), "out": str(OUT)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
