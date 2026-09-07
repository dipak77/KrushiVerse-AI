"""Build SFT training delta from feedback (Phase 3 + 7C quality gates)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from factory.state import atomic_write_json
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
        enforce_min = bool(self.task_args.get("enforce_min_rows", True))
        chem_safety = bool(self.task_args.get("require_safety_for_chem", True))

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
            enforce_min_rows=enforce_min,
            require_safety_for_chem=chem_safety,
        )
        ok = bool(report.get("ok"))
        if not ok:
            return (
                False,
                [],
                report,
                (
                    f"Delta quality gate failed n={report.get('n_records')} "
                    f"min={min_rows} rejected={report.get('rejected_count')}"
                ),
            )
        arts = [report.get("path"), "data/lake/training/deltas/DELTA_LATEST.json"]
        arts = [a for a in arts if a]
        # R3: run-local pointer so the training task in THIS run consumes this
        # run's delta even if a concurrent run repoints global DELTA_LATEST.
        try:
            from factory.manifest import hash_text_file

            delta_abs = report.get("absolute_path") or report.get("path")
            stages_dir = Path(self.factory_dir) / "stages"
            stages_dir.mkdir(parents=True, exist_ok=True)
            atomic_write_json(
                stages_dir / "delta_pointer.json",
                {
                    "delta_path": delta_abs,
                    "delta_sha256": hash_text_file(delta_abs) if delta_abs else None,
                    "run_id": self.run_id,
                    "n_records": report.get("n_records"),
                    "created_at": report.get("created_at"),
                },
            )
        except Exception:
            pass
        self.heartbeat(message=f"delta n={report.get('n_records')}", pct=100.0)
        return True, arts, report, f"Delta built n={report.get('n_records')} → {report.get('path')}"


if __name__ == "__main__":
    raise SystemExit(module_main(DeltaWorker))
