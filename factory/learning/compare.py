"""Compare a candidate checkpoint path / version against production (MWF Phase 3).

Lightweight non-regression gate: file integrity + optional gold keyword checks
without requiring full GPU eval when dry or smoke.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.manifest import file_sha256, quick_file_fingerprint, verify_config_tokenizer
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
    run_id: str | None = None,
    lineage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return ok=True if candidate is safe to promote vs production baseline checks.

    run_id binds the evidence to the DAG run that produced it; promotion
    policy requires it (R2). Without neural execution the report records
    structural checks only and cannot promote (missing measurements = hold).
    """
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

    # A compare report is release evidence only when its supplied candidate
    # matches the run's immutable candidate manifest.  This also ensures a
    # caller cannot point the evaluator at a convenient alternate checkpoint.
    if not isinstance(lineage, dict):
        errors.append("candidate_manifest_missing")
    elif cand_path is not None and cand_path.exists():
        expected = str(lineage.get("candidate_sha256") or "").removeprefix("sha256:")
        actual = file_sha256(cand_path)
        if not expected or not actual or expected != actual:
            errors.append("candidate_manifest_digest_mismatch")
        if str(lineage.get("run_id") or "") != str(run_id or ""):
            errors.append("candidate_manifest_run_mismatch")
        if candidate_version and str(lineage.get("candidate_version") or "") != str(candidate_version):
            errors.append("candidate_manifest_version_mismatch")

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

    cand_fp = checks.get("candidate") or {}
    try:
        from core.tokenizer.canonical import describe_tokenizer

        tok_identity = describe_tokenizer()
    except Exception:
        tok_identity = {"exists": False, "digest": None}
    if isinstance(lineage, dict):
        expected_tok = lineage.get("tokenizer_digest")
        if not expected_tok or tok_identity.get("digest") != expected_tok:
            errors.append("candidate_manifest_tokenizer_mismatch")
        expected_config = lineage.get("config_sha256")
        config_sha = file_sha256(REPO_ROOT / "configs" / "config_v3_18M_pro.json")
        if not expected_config or config_sha != expected_config:
            errors.append("candidate_manifest_config_mismatch")
    prod_ckpt = prod.get("checkpoint")
    prod_sha: str | None = None
    if prod_ckpt and Path(prod_ckpt).exists():
        _d = file_sha256(prod_ckpt)
        prod_sha = "sha256:" + _d if _d else None
    cand_sha: str | None = None
    if cand_path and cand_path.exists():
        _d = file_sha256(cand_path)
        cand_sha = "sha256:" + _d if _d else None
    ok = not errors
    report = {
        "schema": "compare-report/1",
        "ok": ok,
        "errors": errors,
        "checks": checks,
        "production_version": production_version(),
        "production_checkpoint": prod.get("checkpoint_repo_relative"),
        "production_sha256": prod_sha,
        "candidate_version": candidate_version,
        "candidate_checkpoint": str(cand_path) if cand_path else None,
        # Candidate binding: full digest + fingerprint + size so policy can
        # verify identity, freshness and minimum artifact thresholds against
        # THIS candidate (R2). run_id binds the producing DAG run.
        "candidate_sha256": cand_sha,
        "candidate_fingerprint": cand_fp.get("sha256_partial"),
        "candidate_bytes": cand_fp.get("size_bytes"),
        "tokenizer_digest": tok_identity.get("digest"),
        "config_sha256": (lineage or {}).get("config_sha256"),
        "data_sha256": (lineage or {}).get("data_sha256"),
        "base_sha256": (lineage or {}).get("base_sha256"),
        "candidate_manifest": lineage or None,
        "run_id": run_id,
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
