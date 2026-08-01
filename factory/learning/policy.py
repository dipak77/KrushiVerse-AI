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
    # Also accept recommendation
    if compare and compare.get("recommendation") == "promote":
        cmp_ok = True
    if compare and compare.get("metrics", {}).get("recommendation") == "promote":
        cmp_ok = True
        compare = {**compare, **compare.get("metrics", {})}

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
