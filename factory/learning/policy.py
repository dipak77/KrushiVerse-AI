"""Phase 7 Wave C — promote policy engine (auto_promote_if).

Evaluates whether a candidate version may become production based on
gate reports, compare reports, and optional score thresholds.

R2 contract (fail-closed): a comparison is promotable evidence ONLY when it
is a versioned report bound to THIS candidate — candidate_version equal,
created_at present and fresh, candidate digest equal to the registered
artifact, run_id present, and nonempty measured neural results meeting the
configured rate. Missing required fields FAIL; they are never treated as
"not applicable". Structural-only, wrong-candidate, stale, failed, or
missing reports cannot promote.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = REPO_ROOT / "factory" / "state"

COMPARE_SCHEMA_VERSION = "compare-report/1"

DEFAULT_POLICY: dict[str, Any] = {
    "require_gate_ok": True,
    "require_compare_ok": True,
    "require_candidate_status": ["candidate", "canary"],
    "min_compare_probe_pass_rate": 0.0,  # optional neural
    "min_sft_bytes": 1_000_000,
    "max_compare_age_hours": 168,  # stale reports cannot promote
    "allow_force": True,
}


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _report_age_hours(created: Any) -> float | None:
    """Parse created_at → age in hours; None when missing/unparseable."""
    if not created:
        return None
    try:
        from datetime import datetime, timezone

        ts = str(created).replace("Z", "+00:00")
        return (datetime.now(timezone.utc) - datetime.fromisoformat(ts)).total_seconds() / 3600.0
    except Exception:
        return None


def _registered_candidate_digest(version: str) -> tuple[str | None, str | None]:
    """(digest, detail) for the registry-bound SFT checkpoint of `version`.

    Always fingerprints the registered bytes live.  A digest recorded in the
    registry is evidence of registration, not a substitute for checking the
    file has not changed since that registration.
    """
    try:
        from factory.manifest import file_sha256
        from factory.registry import get_version_entry
    except Exception as exc:
        return None, f"registry_unavailable:{exc}"
    try:
        entry = get_version_entry(version)
    except Exception as exc:
        return None, f"version_not_registered:{exc}"
    stages = entry.get("stages") or {}
    sft = stages.get("sft") or {}
    ckpt = sft.get("checkpoint")
    if not ckpt:
        return None, "registry_has_no_sft_checkpoint"
    p = Path(ckpt)
    if not p.is_absolute():
        p = REPO_ROOT / p
    if not p.exists():
        return None, f"registered_checkpoint_missing:{ckpt}"
    try:
        full = file_sha256(p)
    except Exception as exc:
        return None, f"registered_checkpoint_unreadable:{exc}"
    if not full:
        return None, "registered_checkpoint_unreadable"
    actual = "sha256:" + full
    recorded = sft.get("checkpoint_sha256") or sft.get("checkpoint_digest")
    if recorded and str(recorded) != actual:
        return None, "registered_checkpoint_digest_drift"
    return actual, "computed_live_full"


def require_bound_compare(
    compare: dict[str, Any] | None,
    *,
    version: str,
    max_age_hours: float = 168,
    min_probe_rate: float = 0.0,
    checks_out: dict[str, Any] | None = None,
) -> list[str]:
    """Fail-closed validation of a promotion-evidence compare report.

    Returns a list of failure reasons (empty = bound and sufficient).
    Shared by the promote policy and GateWorker so both enforce one contract.
    """
    reasons: list[str] = []
    out = checks_out if checks_out is not None else {}
    if not isinstance(compare, dict) or not compare:
        return ["missing_compare_report"]
    if compare.get("ok") is not True:
        reasons.append("compare_not_ok")
    if compare.get("schema") != COMPARE_SCHEMA_VERSION:
        reasons.append("compare_schema_missing_or_unsupported")

    # 1. Identity: report must name THIS candidate (missing != match).
    rep_version = compare.get("candidate_version")
    if not rep_version:
        reasons.append("compare_candidate_version_missing")
    elif str(rep_version) != str(version):
        reasons.append(f"candidate_mismatch:report_for_{rep_version}")

    # 2. Freshness: timestamp required and within budget.
    age_h = _report_age_hours(compare.get("created_at"))
    if age_h is None:
        reasons.append("compare_timestamp_missing")
    else:
        out["compare_age_hours"] = round(age_h, 2)
        if age_h > max_age_hours:
            reasons.append(f"stale_compare_report:{round(age_h, 1)}h")

    # 3. Run binding: evidence must come from an identified run.
    if not compare.get("run_id"):
        reasons.append("compare_run_id_missing")

    # 4. Artifact binding: report digest must equal the registered artifact.
    rep_digest = str(compare.get("candidate_sha256") or "")
    if not rep_digest.startswith("sha256:") or len(rep_digest.removeprefix("sha256:")) != 64:
        reasons.append("compare_candidate_digest_missing")
    else:
        reg_digest, detail = _registered_candidate_digest(version)
        out["candidate_digest_source"] = detail
        if reg_digest is None:
            reasons.append(f"candidate_identity_unverifiable:{detail}")
        else:
            match = rep_digest == str(reg_digest)
            out["candidate_digest_match"] = match
            if not match:
                reasons.append("candidate_fingerprint_mismatch")

    # 5. Lineage: config, tokenizer, data, and base must be present in both
    # the candidate manifest/registry and the compare report.  A result with
    # matching model bytes but unknown provenance is not promotable evidence.
    try:
        from factory.registry import get_version_entry

        registered_lineage = get_version_entry(version).get("lineage") or {}
    except Exception:
        registered_lineage = {}
    report_lineage = compare.get("candidate_manifest") or {}
    for key in ("run_id", "candidate_version", "base_sha256", "config_sha256", "tokenizer_digest", "data_sha256"):
        report_value = report_lineage.get(key) if isinstance(report_lineage, dict) else None
        compare_value = compare.get(key) if key != "candidate_version" else compare.get("candidate_version")
        registered_value = registered_lineage.get(key) if isinstance(registered_lineage, dict) else None
        if not report_value or not registered_value or str(report_value) != str(registered_value):
            reasons.append(f"candidate_lineage_mismatch:{key}")
        elif key == "run_id" and str(compare.get("run_id") or "") != str(report_value):
            reasons.append("compare_lineage_mismatch:run_id")
        elif key != "run_id" and (not compare_value or str(compare_value) != str(report_value)):
            reasons.append(f"compare_lineage_mismatch:{key}")

    # 6. Measurements: nonempty neural results are required evidence —
    # structural-only reports never promote, regardless of min threshold.
    neural = (compare.get("checks") or {}).get("neural") or {}
    results = neural.get("results") or []
    if not results:
        if neural.get("neural_skipped") or compare.get("checks", {}).get("neural_skipped"):
            reasons.append("compare_neural_skipped")
        else:
            reasons.append("compare_neural_results_missing")
    elif min_probe_rate > 0:
        rate = sum(1 for r in results if r.get("ok")) / max(1, len(results))
        out["compare_probe_pass_rate"] = round(rate, 3)
        if rate < min_probe_rate:
            reasons.append(f"compare_probe_rate_below_min:{round(rate, 3)}")

    # 7. Size floor (kept from previous policy).
    return reasons


def evaluate_promote_policy(
    version: str,
    *,
    policy: dict[str, Any] | None = None,
    force: bool = False,
    factory_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Return {ok, reasons, checks, decision} for promote eligibility."""
    pol = {**DEFAULT_POLICY, **(policy or {})}
    reasons: list[str] = []
    checks: dict[str, Any] = {"policy": pol, "version": version}

    if force and pol.get("allow_force", True):
        report = {
            "ok": True,
            "decision": "promote",
            "reasons": ["force=true"],
            "checks": checks,
            "created_at": utc_now(),
        }
        atomic_write_json(STATE_DIR / f"promote_policy_{version.replace('.', '_')}.json", report)
        return report

    # Gate report (factory/state or run-local)
    gate_paths = [
        STATE_DIR / f"gate_{version.replace('.', '_')}.json",
    ]
    if factory_dir:
        gate_paths.insert(0, Path(factory_dir) / "stages" / "gate_continuous_candidate.json")
        gate_paths.insert(0, Path(factory_dir) / f"gate_{version.replace('.', '_')}.json")

    gate = None
    for gp in gate_paths:
        gate = _load_json(gp)
        if gate:
            checks["gate_path"] = str(gp)
            break
    checks["gate"] = {"ok": (gate or {}).get("ok"), "found": gate is not None}
    if pol.get("require_gate_ok"):
        if not gate:
            reasons.append("missing_gate_report")
        elif not gate.get("ok"):
            reasons.append("gate_not_ok")

    # Compare report
    compare_paths = [
        STATE_DIR / "compare_to_production_latest.json",
        STATE_DIR / f"gate_compare_{version.replace('.', '_')}.json",
    ]
    if factory_dir:
        compare_paths.insert(0, Path(factory_dir) / "stages" / "compare_to_prod.json")

    compare = None
    for cp in compare_paths:
        compare = _load_json(cp)
        if compare:
            checks["compare_path"] = str(cp)
            break
    # Stage result wraps metrics
    if compare and "metrics" in compare and "ok" not in compare:
        compare = {**compare.get("metrics", {}), "ok": compare.get("ok")}
    # stages/compare_to_prod.json structure from worker
    if compare and compare.get("metrics") and "checks" in (compare.get("metrics") or {}):
        # worker stores report fields in metrics sometimes
        m = compare["metrics"]
        if "ok" in m:
            compare = m

    cmp_ok = bool((compare or {}).get("ok")) if compare else False
    # Normalize worker-nested shapes WITHOUT trusting them: lift metrics for
    # field lookup, but binding/freshness/threshold checks below still apply.
    if compare and "ok" not in compare and isinstance(compare.get("metrics"), dict):
        compare = {**compare.get("metrics", {}), **{k: v for k, v in compare.items() if k != "metrics"}}
        cmp_ok = bool(compare.get("ok"))
    # A bare "promote" recommendation is NOT sufficient: the report must be
    # bound to THIS candidate (version + fingerprint + run), fresh, and above
    # the configured quality/size thresholds. Otherwise a stale report for some
    # other version could promote an unevaluated candidate.
    if compare:
        bound_reasons = require_bound_compare(
            compare,
            version=version,
            max_age_hours=float(pol.get("max_compare_age_hours", 168)),
            min_probe_rate=float(pol.get("min_compare_probe_pass_rate", 0.0) or 0.0),
            checks_out=checks,
        )
        reasons.extend(bound_reasons)
        if bound_reasons:
            cmp_ok = False
        min_bytes = int(pol.get("min_sft_bytes", 0) or 0)
        if min_bytes > 0:
            cand_bytes = compare.get("candidate_bytes")
            if cand_bytes is None:
                reasons.append("compare_missing_candidate_bytes")
                cmp_ok = False
            elif int(cand_bytes) < min_bytes:
                reasons.append(f"candidate_bytes_below_min:{cand_bytes}")
                cmp_ok = False

    checks["compare"] = {
        "ok": cmp_ok,
        "found": compare is not None,
        "recommendation": (compare or {}).get("recommendation"),
    }
    if pol.get("require_compare_ok"):
        if not compare:
            reasons.append("missing_compare_report")
        elif not cmp_ok:
            reasons.append("compare_not_ok")

    # Registry candidate status
    try:
        from factory.registry import get_version_entry

        entry = get_version_entry(version)
        st = entry.get("status")
        checks["registry_status"] = st
        allowed = pol.get("require_candidate_status") or ["candidate", "canary", "production"]
        if st not in allowed and st != "production":
            reasons.append(f"status_not_allowed:{st}")
    except Exception as exc:
        checks["registry_error"] = str(exc)
        reasons.append("version_not_registered")

    ok = len(reasons) == 0
    report = {
        "ok": ok,
        "decision": "promote" if ok else "hold",
        "reasons": reasons,
        "checks": checks,
        "created_at": utc_now(),
        "version": version,
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_json(STATE_DIR / f"promote_policy_{version.replace('.', '_')}.json", report)
    atomic_write_json(STATE_DIR / "promote_policy_latest.json", report)
    return report
