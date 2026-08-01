"""Build SFT training delta from feedback (MWF Phase 3)."""

from __future__ import annotations

from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class DeltaWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.delta import build_sft_delta
        from factory.learning.feedback import feedback_stats

        min_rows = int(self.task_args.get("min_rows") or 1)
        max_rows = int(self.task_args.get("max_rows") or 2000)
        gold_sample = int(self.task_args.get("include_gold_sample") or 50)
        mark_used = bool(self.task_args.get("mark_feedback_used", True))

        if dry_run:
            stats = feedback_stats()
            return (
                True,
                [],
                {"dry_run": True, "feedback": stats, "min_rows": min_rows},
                f"Dry-run delta build (unused feedback={stats.get('unused')})",
            )

        report = build_sft_delta(
            min_rows=min_rows,
            max_rows=max_rows,
            include_gold_sample=gold_sample,
            mark_feedback_used=mark_used,
        )
        # Soft-pass if zero feedback but gold sample produced rows
        ok = bool(report.get("n_records", 0) > 0)
        if not ok:
            return False, [], report, "Delta build produced 0 records"
        arts = [report.get("path"), "data/lake/training/deltas/DELTA_LATEST.json"]
        arts = [a for a in arts if a]
        self.heartbeat(message=f"delta n={report.get('n_records')}", pct=100.0)
        return True, arts, report, f"Delta built n={report.get('n_records')} → {report.get('path')}"


if __name__ == "__main__":
    raise SystemExit(module_main(DeltaWorker))
