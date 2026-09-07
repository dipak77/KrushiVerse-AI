"""Compare continuous candidate vs production (Phase 3 + 7C non-regression)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class CompareWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.compare import compare_to_production
        from factory.learning.nonregression import run_nonregression

        version = self.task_args.get("version")
        ckpt = self.task_args.get("candidate_checkpoint")
        if not ckpt:
            # Prefer the newest run-local continuous candidate (F08 isolation);
            # never silently self-compare production against itself.
            cands = sorted(
                Path("factory/checkpoints").glob("v3_18M_pro_continuous_*/checkpoint_sft_final.pt"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            ckpt = str(cands[0]) if cands else None
        if not ckpt:
            return (
                False,
                [],
                {"error": "no candidate checkpoint supplied and no run-local continuous artifact found"},
                "Compare refused: no candidate (self-compare proves nothing)",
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
        )
        nr = run_nonregression(
            candidate_checkpoint=ckpt,
            min_pass_rate=min_pass,
            run_neural=run_neural,
        )
        report["nonregression"] = nr
        if not nr.get("ok"):
            report["ok"] = False
            report.setdefault("errors", []).append("nonregression_failed")
            report["recommendation"] = "reject"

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
