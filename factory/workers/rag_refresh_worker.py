"""Daily RAG refresh without weight training (MWF Phase 3)."""

from __future__ import annotations

from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class RagRefreshWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.rag_refresh import refresh_rag_indexes

        rebuild = bool(self.task_args.get("rebuild_dense", True))
        if dry_run:
            return True, [], {"dry_run": True, "rebuild_dense": rebuild}, "Dry-run RAG refresh"

        report = refresh_rag_indexes(rebuild_dense=rebuild)
        ok = bool(report.get("ok"))
        arts = ["factory/state/rag_refresh_latest.json"]
        self.heartbeat(message=f"rag refresh actions={report.get('actions')}", pct=100.0)
        return ok, arts, report, f"RAG refresh ok={ok} actions={len(report.get('actions') or [])}"


if __name__ == "__main__":
    raise SystemExit(module_main(RagRefreshWorker))
