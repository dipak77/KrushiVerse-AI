"""Promote a gated candidate to production in the model registry (MWF Phase 2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main

REPO = Path(__file__).resolve().parent.parent.parent


class PromoteWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.registry import get_version_entry, promote, status_report

        version = str(self.task_args.get("version") or "3.1.0")
        force = bool(self.task_args.get("force", False))
        require_gate = bool(self.task_args.get("require_gate", True))
        auto_promote = bool(self.task_args.get("auto_promote", True))

        if dry_run:
            return (
                True,
                [],
                {"dry_run": True, "version": version, "auto_promote": auto_promote},
                f"Dry-run promote {version}",
            )

        if not auto_promote and not force:
            return (
                True,
                [],
                {"skipped": True, "reason": "auto_promote=false"},
                f"Promote skipped for {version} (auto_promote=false) — left as candidate",
            )

        if require_gate:
            gate_path = REPO / "factory" / "state" / f"gate_{version.replace('.', '_')}.json"
            if not gate_path.exists():
                return False, [], {"gate_path": str(gate_path)}, f"Missing gate report: {gate_path}"
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            if not gate.get("ok"):
                return False, [str(gate_path)], gate, f"Gate did not pass for {version}"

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
        metrics = {"promote": result, "status": report}
        artifacts = ["factory/registry/MODEL_REGISTRY.json"]
        self.heartbeat(message=f"promoted {version} to production", pct=100.0)
        return True, artifacts, metrics, f"Promoted {version} → production"


if __name__ == "__main__":
    raise SystemExit(module_main(PromoteWorker))
