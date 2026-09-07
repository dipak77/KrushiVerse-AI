"""Compare a candidate checkpoint path / version against production (MWF Phase 3).

Lightweight non-regression gate: file integrity + optional gold keyword checks
without requiring full GPU eval when dry or smoke.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.manifest import quick_file_fingerprint, verify_config_tokenizer
from factory.registry import resolve_checkpoint, production_version
from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = REPO_ROOT / "factory" / "state"
GOLD_MINI = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"


def _load_probe_queries(n: int = 5) -> list[dict[str, str]]:
    probes: list[dict[str, str]] = []
    if GOLD_MINI.exists():
        with open(GOLD_MINI, encoding="utf-8") as f:
            for line in f:
                if len(probes) >= n:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                q = str(row.get("question") or row.get("query") or "").strip()
                a = str(row.get("answer") or "").strip()
                if len(q) >= 10 and len(a) >= 10:
                    probes.append({"question": q, "answer": a})
    if not probes:
        probes = [
            {
                "question": "कापूस बोंडअळी नियंत्रण कसे करावे?",
                "answer": "निंबोळी अर्क फवारणी",
            }
        ]
    return probes


def compare_to_production(
    *,
    candidate_version: str | None = None,
    candidate_checkpoint: str | Path | None = None,
    run_neural: bool = False,
    max_probes: int = 3,
) -> dict[str, Any]:
    """Return ok=True if candidate is safe to promote vs production baseline checks."""
    prod = resolve_checkpoint(version="production", stage="sft")
    errors: list[str] = []
    checks: dict[str, Any] = {"production": prod.get("checkpoint_repo_relative")}

    verify = verify_config_tokenizer()
    checks["config_tokenizer"] = verify
    if not verify["ok"]:
        errors.extend(verify["errors"])

    if not prod.get("ok"):
        errors.append("production SFT unresolved")

    cand_path: Path | None = None
    if candidate_checkpoint:
        cand_path = Path(candidate_checkpoint)
        if not cand_path.is_absolute():
            cand_path = REPO_ROOT / cand_path
    elif candidate_version:
        try:
            cres = resolve_checkpoint(version=candidate_version, stage="sft")
            checks["candidate_resolve"] = cres.get("checkpoint_repo_relative")
            if cres.get("checkpoint"):
                cand_path = Path(cres["checkpoint"])
            else:
                errors.append(f"candidate version unresolved: {candidate_version}")
        except Exception as exc:
            errors.append(f"candidate version error: {exc}")
    else:
        # No silent self-compare: evaluating production against itself proves
        # nothing about a candidate. Require an explicit candidate.
        errors.append(
            "no candidate resolved: pass candidate_version or candidate_checkpoint "
            "(self-compare against production is not evidence)"
        )

    if cand_path is None or not cand_path.exists():
        errors.append(f"candidate checkpoint missing: {cand_path}")
    else:
        fp = quick_file_fingerprint(cand_path)
        checks["candidate"] = fp
        if fp and fp.get("size_bytes", 0) < 1_000_000:
            errors.append("candidate checkpoint too small")
        prod_fp = quick_file_fingerprint(prod["checkpoint"]) if prod.get("checkpoint") else None
        checks["production_fp"] = prod_fp
        # Same file is ok for smoke; different and tiny is bad (already checked)

    probes = _load_probe_queries(max_probes)
    checks["probes"] = len(probes)
    neural_results: list[dict[str, Any]] = []

    if run_neural and cand_path and cand_path.exists():
        try:
            from core.inference.standalone_generator import StandaloneModelGenerator

            gen = StandaloneModelGenerator(ckpt_path=cand_path)
            for p in probes:
                out = gen.generate_chat_response(p["question"], max_tokens=80)
                ans = (out.get("answer") or "") if isinstance(out, dict) else ""
                # crude keyword overlap with gold
                gold_tokens = set(re_tokens(p["answer"]))
                ans_tokens = set(re_tokens(ans))
                overlap = len(gold_tokens & ans_tokens) / max(1, len(gold_tokens))
                neural_results.append(
                    {
                        "question": p["question"][:80],
                        "overlap": round(overlap, 3),
                        "answer_len": len(ans),
                        "ok": len(ans) >= 20,
                    }
                )
            fail_n = sum(1 for r in neural_results if not r["ok"])
            checks["neural"] = {"results": neural_results, "fail_n": fail_n}
            if fail_n > max(1, len(neural_results) // 2):
                errors.append(f"neural probes failed {fail_n}/{len(neural_results)}")
        except Exception as exc:
            checks["neural_error"] = str(exc)
            # A skipped neural evaluation is missing evidence, not a pass:
            # the report must hold, never promote.
            checks["neural_skipped"] = True
            errors.append(f"neural_eval_skipped: {exc}")

    ok = not errors
    cand_fp = checks.get("candidate") or {}
    report = {
        "ok": ok,
        "errors": errors,
        "checks": checks,
        "production_version": production_version(),
        "candidate_version": candidate_version,
        "candidate_checkpoint": str(cand_path) if cand_path else None,
        # Candidate binding: fingerprint + size so policy can verify identity,
        # freshness and minimum artifact thresholds against THIS candidate.
        "candidate_fingerprint": cand_fp.get("sha256_partial"),
        "candidate_bytes": cand_fp.get("size_bytes"),
        "created_at": utc_now(),
        "recommendation": "promote" if ok else "hold_needs_eval",
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    out = STATE_DIR / "compare_to_production_latest.json"
    atomic_write_json(out, report)
    if candidate_version:
        atomic_write_json(STATE_DIR / f"gate_compare_{candidate_version.replace('.', '_')}.json", report)
    return report


def re_tokens(text: str) -> list[str]:
    import re

    return [t for t in re.findall(r"[\w\u0900-\u097F]{3,}", (text or "").lower())]
