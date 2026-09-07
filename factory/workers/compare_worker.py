"""Compare continuous candidate vs production (Phase 3 + 7C non-regression)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from factory.state import atomic_write_json
from factory.workers.base_worker import FactoryWorker, module_main

REPO = Path(__file__).resolve().parent.parent.parent
STATE_DIR = REPO / "factory" / "state"


class CompareWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.compare import compare_to_production
        from factory.learning.nonregression import run_nonregression
        from factory.workers.run_paths import effective_run_id, resolve_run_candidate

        version = self.task_args.get("version")
        ckpt_arg = self.task_args.get("candidate_checkpoint")
        run_id = effective_run_id(self.run_id, self.factory_dir)
        ckpt_path, resolution = resolve_run_candidate(
            ckpt_arg, run_id, factory_dir=self.factory_dir
        )
        if ckpt_path is None:
            return False, [], {"error": resolution.get("error")}, (
                f"Compare refused: {resolution.get('error')}"
            )
        ckpt = str(ckpt_path)
        manifest = resolution.get("manifest") or {}
        if not version:
            version = manifest.get("candidate_version")
        if not version:
            return False, [], {}, "Compare refused: candidate version is required"
        if str(manifest.get("candidate_version") or "") != str(version):
            return False, [], {"manifest": manifest}, (
                "Compare refused: candidate manifest version differs from task version"
            )
        run_neural = bool(self.task_args.get("run_neural", False))
        min_pass = float(self.task_args.get("min_pass_rate") or 0.5)

        if dry_run:
            return (
                True,
                [],
                {"dry_run": True, "version": version, "candidate_checkpoint": ckpt},
                f"Dry-run compare candidate={ckpt}",
            )

        report = compare_to_production(
            candidate_version=version,
            candidate_checkpoint=ckpt,
            run_neural=run_neural,
            run_id=run_id,
            lineage=manifest,
        )
        nr = run_nonregression(
            candidate_checkpoint=ckpt,
            min_pass_rate=min_pass,
            run_neural=run_neural,
        )
        report["nonregression"] = nr
        report["candidate_manifest"] = manifest
        if not nr.get("ok"):
            report["ok"] = False
            report.setdefault("errors", []).append("nonregression_failed")
            report["recommendation"] = "reject"
        # R2: persist the FINAL aggregate (compare + nonregression) so policy
        # never reads the pre-nonregression report left by compare_to_production.
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        atomic_write_json(STATE_DIR / "compare_to_production_latest.json", report)
        if version:
            atomic_write_json(STATE_DIR / f"gate_compare_{str(version).replace('.', '_')}.json", report)

        arts = [
            "factory/state/compare_to_production_latest.json",
            "factory/state/nonregression_latest.json",
        ]
        ok = bool(report.get("ok"))
        msg = (
            f"Compare {report.get('recommendation')} nr_pass={nr.get('pass_rate')} "
            f"errors={report.get('errors')}"
        )
        self.heartbeat(message=msg, pct=100.0)
        return ok, arts, report, msg


if __name__ == "__main__":
    raise SystemExit(module_main(CompareWorker))
