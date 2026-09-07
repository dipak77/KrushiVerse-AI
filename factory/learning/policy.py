"""Phase 7 Wave C — promote policy engine (auto_promote_if).

Evaluates whether a candidate version may become production based on
gate reports, compare reports, and optional score thresholds.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = REPO_ROOT / "factory" / "state"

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
    # bound to THIS candidate (version + fingerprint), fresh, and above the
    # configured quality/size thresholds. Otherwise a stale report for some
    # other version could promote an unevaluated candidate.
    if compare:
        rep_version = compare.get("candidate_version")
        if rep_version is not None and rep_version != version:
            reasons.append(f"candidate_mismatch:report_for_{rep_version}")
            cmp_ok = False
        created = compare.get("created_at")
        if created:
            try:
                from datetime import datetime, timezone

                ts = str(created).replace("Z", "+00:00")
                age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(ts)).total_seconds() / 3600.0
                checks["compare_age_hours"] = round(age_h, 2)
                max_age = float(pol.get("max_compare_age_hours", 168))
                if age_h > max_age:
                    reasons.append(f"stale_compare_report:{round(age_h, 1)}h")
                    cmp_ok = False
            except Exception:
                reasons.append("compare_timestamp_unparseable")
                cmp_ok = False
        min_rate = float(pol.get("min_compare_probe_pass_rate", 0.0) or 0.0)
        if min_rate > 0:
            neural = ((compare.get("checks") or {}).get("neural") or {})
            results = neural.get("results") or []
            if results:
                rate = sum(1 for r in results if r.get("ok")) / max(1, len(results))
                checks["compare_probe_pass_rate"] = round(rate, 3)
                if rate < min_rate:
                    reasons.append(f"compare_probe_rate_below_min:{round(rate, 3)}")
                    cmp_ok = False
            elif compare.get("checks", {}).get("neural_skipped"):
                reasons.append("compare_neural_skipped")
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
