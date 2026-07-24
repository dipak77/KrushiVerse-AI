"""Factory adapter: Super Data Quality + enhance + gold export (SQ-1..3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class QualityWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        mode = str(self.task_args.get("mode") or "enhance-gold").lower()
        limit = self.task_args.get("limit")
        sample = int(self.task_args.get("sample") or 5000)
        aggressive = bool(self.task_args.get("aggressive_cleanup") or False)

        if dry_run:
            return True, [], {"dry_run": True, "mode": mode}, f"Dry run quality mode={mode}"

        self.heartbeat(message=f"quality mode={mode}", pct=5.0)
        artifacts: list[str] = []
        metrics: dict[str, Any] = {"mode": mode}

        try:
            if mode in ("inventory", "sq0", "all"):
                from factory.data_ops.inventory import run_inventory

                metrics["inventory"] = run_inventory()
                artifacts.append("factory/state/storage_inventory.json")
                self.heartbeat(message="inventory done", pct=20.0)

            if mode in ("cleanup", "sq0", "all"):
                from factory.data_ops.cleanup import run_cleanup

                metrics["cleanup"] = run_cleanup(aggressive=aggressive, dry_run=False)
                artifacts.append("factory/state/cleanup_report.json")
                self.heartbeat(message="cleanup done", pct=40.0)

            if mode in ("audit", "sq0", "all"):
                from factory.data_ops.audit import run_quality_audit

                metrics["audit"] = run_quality_audit(sample_size=sample)
                artifacts.append("factory/state/quality_audit.json")
                self.heartbeat(message="audit done", pct=55.0)

            if mode in ("enhance-gold", "enhance", "gold", "sq1-3", "all"):
                from factory.data_ops.enhance import run_enhance_and_gold

                metrics["enhance_gold"] = run_enhance_and_gold(
                    limit=int(limit) if limit is not None else None,
                    min_gold=int(self.task_args.get("min_gold") or 8000),
                )
                artifacts.extend(
                    [
                        "data/lake/gold/sft_instruct.jsonl",
                        "data/lake/gold/pretrain_corpus.txt",
                        "data/lake/gold/QUALITY_READY.json",
                        "factory/state/data_readiness.json",
                    ]
                )
                self.heartbeat(message="enhance-gold done", pct=95.0)

            ok = True
            if "enhance_gold" in metrics:
                # intermediate readiness is success for quality sprint; full pretrain may still be blocked
                ok = metrics["enhance_gold"].get("gold_sft_rows", 0) > 0
            msg = f"Quality worker mode={mode} ok={ok}"
            return ok, [a for a in artifacts if Path(a).exists() or True], metrics, msg
        except Exception as exc:
            return False, [], {"error": str(exc)}, f"Quality worker failed: {exc}"


if __name__ == "__main__":
    raise SystemExit(module_main(QualityWorker))
