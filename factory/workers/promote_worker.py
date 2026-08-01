"""Promote a gated candidate to production (Phase 2 + 7C policy engine)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main

REPO = Path(__file__).resolve().parent.parent.parent


class PromoteWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.policy import evaluate_promote_policy
        from factory.registry import get_version_entry, promote, status_report

        version = str(self.task_args.get("version") or "3.1.0")
        force = bool(self.task_args.get("force", False))
        require_gate = bool(self.task_args.get("require_gate", True))
        auto_promote = bool(self.task_args.get("auto_promote", False))
        # Phase 7-C04: structured policy (overrides loose auto_promote when present)
        policy = dict(self.task_args.get("auto_promote_if") or self.task_args.get("policy") or {})
        use_policy = bool(self.task_args.get("use_policy", True))

        if dry_run:
            pol = evaluate_promote_policy(
                version,
                policy=policy or None,
                force=force,
                factory_dir=self.factory_dir,
            )
            return (
                True,
                [],
                {
                    "dry_run": True,
                    "version": version,
                    "auto_promote": auto_promote,
                    "policy_preview": pol,
                },
                f"Dry-run promote {version} policy_ok={pol.get('ok')}",
            )

        if use_policy and (auto_promote or policy or require_gate):
            pol = evaluate_promote_policy(
                version,
                policy={
                    "require_gate_ok": require_gate,
                    "require_compare_ok": bool(
                        policy.get("require_compare_ok", self.task_args.get("require_compare", True))
                    ),
                    **policy,
                },
                force=force,
                factory_dir=self.factory_dir,
            )
            if not pol.get("ok") and not force:
                # Soft-complete with hold (not FAILED) so pipeline can finish honestly
                if not auto_promote:
                    return (
                        True,
                        ["factory/state/promote_policy_latest.json"],
                        {"skipped": True, "policy": pol, "reason": "auto_promote=false"},
                        f"Promote held for {version}: auto_promote=false (policy={pol.get('decision')})",
                    )
                return (
                    False,
                    ["factory/state/promote_policy_latest.json"],
                    {"policy": pol},
                    f"BLOCKED: promote policy hold for {version}: {pol.get('reasons')}",
                )
            if not auto_promote and not force:
                return (
                    True,
                    ["factory/state/promote_policy_latest.json"],
                    {"skipped": True, "policy": pol, "reason": "auto_promote=false"},
                    f"Promote skipped for {version} (policy would {pol.get('decision')})",
                )
        elif not auto_promote and not force:
            return (
                True,
                [],
                {"skipped": True, "reason": "auto_promote=false"},
                f"Promote skipped for {version} (auto_promote=false) — left as candidate",
            )

        try:
            entry = get_version_entry(version)
        except Exception as exc:
            return False, [], {"error": str(exc)}, f"Unknown version {version}: {exc}"

        if entry.get("status") not in ("candidate", "canary", "production") and not force:
            return (
                False,
                [],
                {"status": entry.get("status")},
                f"Cannot promote status={entry.get('status')}",
            )

        result = promote(version, force=force)
        report = status_report()
        metrics = {"promote": result, "status": report, "model_variant": f"kv-agri-18m@{version}"}
        artifacts = ["factory/registry/MODEL_REGISTRY.json"]
        self.heartbeat(message=f"promoted {version} to production", pct=100.0)
        return True, artifacts, metrics, f"Promoted {version} → production"


if __name__ == "__main__":
    raise SystemExit(module_main(PromoteWorker))
