"""Compare continuous candidate vs production (MWF Phase 3)."""

from __future__ import annotations

from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class CompareWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.compare import compare_to_production

        from pathlib import Path

        version = self.task_args.get("version")
        ckpt = self.task_args.get("candidate_checkpoint")
        if not ckpt:
            cont = Path("factory/checkpoints/v3_18M_pro_continuous/checkpoint_sft_final.pt")
            prod = Path("factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt")
            # Prefer continuous candidate; fall back to production for smoke/self-check
            ckpt = str(cont if cont.exists() else prod)
        run_neural = bool(self.task_args.get("run_neural", False))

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
        arts = ["factory/state/compare_to_production_latest.json"]
        ok = bool(report.get("ok"))
        msg = f"Compare {report.get('recommendation')} errors={report.get('errors')}"
        self.heartbeat(message=msg, pct=100.0)
        return ok, arts, report, msg


if __name__ == "__main__":
    raise SystemExit(module_main(CompareWorker))
