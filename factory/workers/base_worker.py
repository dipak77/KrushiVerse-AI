"""Base class — Phase 7 Wave A/B: run isolation, stage contracts, BLOCKED, idempotency.

- Heartbeat + GPU release in finally
- stages/<task>.json result contract
- Idempotent skip when already COMPLETED (unless force=true)
- BLOCKED terminal status for stubs / missing deps
"""
from __future__ import annotations
import argparse, json, traceback, os, time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from factory.gpu_manager import GPUManager
from factory.state import TaskStore, atomic_write_json, utc_now
from factory.workers.contracts import (
    StageStatus,
    WorkerReadiness,
    WorkerResultV2,
    catalog_entry,
)


class FactoryWorker(ABC):
    needs_gpu = False
    # Override in subclass or rely on WORKER_CATALOG via task worker name
    readiness: str | None = None

    def __init__(
        self,
        task_id: str,
        *,
        factory_dir: str | Path = "factory",
        gpu_reserved: bool = False,
        gpu_dir: str | Path | None = None,
        run_id: str | None = None,
    ) -> None:
        self.task_id = task_id
        self.factory_dir = Path(factory_dir)
        self.run_id = run_id
        self.store = TaskStore(self.factory_dir)
        # Shared GPU lock: prefer explicit gpu_dir, else parent factory package if under runs/
        if gpu_dir:
            self.gpu_root = Path(gpu_dir)
        elif (self.factory_dir.name and self.factory_dir.parent.name == "runs"):
            self.gpu_root = self.factory_dir.parent.parent  # factory/runs/<id> → factory
        else:
            self.gpu_root = self.factory_dir
        self.gpu = GPUManager(self.gpu_root)
        self.gpu_reserved = gpu_reserved
        self.task = self.store.task(task_id)
        self.task_args = dict(self.task.get("task_args") or {})
        wname = str(self.task.get("worker") or "")
        cat = catalog_entry(wname)
        self._catalog = cat
        self._readiness = self.readiness or cat.get("readiness") or WorkerReadiness.PARTIAL.value

    def heartbeat(self, *, step: int | None = None, loss: float | None = None, pct: float | None = None, tokens_per_sec: float | None = None, message: str = "") -> None:
        try:
            payload = {
                "task_id": self.task_id,
                "worker": self.task.get("worker"),
                "run_id": self.run_id,
                "step": step,
                "loss": loss,
                "progress_pct": pct,
                "tokens_per_sec": tokens_per_sec,
                "message": message,
                "time": utc_now(),
            }
            # Remove None to keep file small
            payload = {k:v for k,v in payload.items() if v is not None}
            atomic_write_json(self.factory_dir / "heartbeats" / f"{self.task_id}.json", payload)
            # Live PROGRESS for monitor — support both v2 pretrain_10k and v3 pretrain_15k_v3
            if self.task_id in ("pretrain_10k", "pretrain_15k_v3", "pretrain_15k") and step is not None:
                total = int(
                    self.task_args.get("max_steps")
                    or self.task_args.get("steps")
                    or (15000 if "15k" in self.task_id or "v3" in self.task_id else 10000)
                )
                pct_calc = round(100.0 * step / max(1, total), 1)
                prog = {
                    "task_id": self.task_id,
                    "step": step,
                    "steps": total,
                    "pct": pct_calc,
                    "train_loss": loss,
                    "val_ppl": 0,
                    "tokens_per_sec": tokens_per_sec or 0,
                    "eta_human": message,
                    "updated_at": utc_now(),
                }
                for prog_path in (
                    Path.cwd() / "factory" / "checkpoints" / "v3_18M_pro" / "PROGRESS.json",
                    Path.cwd() / "core" / "models" / "v0.6-base" / "PROGRESS.json",  # legacy archive only
                ):
                    try:
                        prog_path.parent.mkdir(parents=True, exist_ok=True)
                        atomic_write_json(prog_path, prog)
                    except Exception:
                        pass
        except Exception:
            pass  # heartbeat must never crash worker

    def _write_stage(
        self,
        *,
        ok: bool,
        message: str = "",
        artifacts: list[str] | None = None,
        metrics: dict[str, Any] | None = None,
        dry_run: bool = False,
        error_code: str | None = None,
        status: str | None = None,
    ) -> None:
        try:
            from factory.run_store import write_stage_result

            path = write_stage_result(
                self.factory_dir,
                self.task_id,
                ok=ok,
                worker=str(self.task.get("worker") or type(self).__name__),
                message=message,
                artifacts=artifacts,
                metrics={
                    **(metrics or {}),
                    "readiness": self._readiness,
                    "stage_status": status or ("COMPLETED" if ok else "FAILED"),
                },
                error_code=error_code,
                dry_run=dry_run,
            )
            # Patch status field in stage file for BLOCKED/SKIPPED
            if status and status not in (StageStatus.COMPLETED.value, StageStatus.FAILED.value):
                try:
                    data = json.loads(path.read_text(encoding="utf-8-sig"))
                    data["status"] = status
                    data["ok"] = ok
                    atomic_write_json(path, data)
                except Exception:
                    pass
        except Exception:
            pass

    def _apply_result(self, result: WorkerResultV2, *, dry_run: bool = False) -> int:
        """Apply WorkerResultV2 to task store + stage file. Return process exit code."""
        status = result.status
        if result.skipped or status == StageStatus.SKIPPED.value:
            def mutate_skip(task: dict[str, Any]) -> None:
                task["status"] = "COMPLETED"
                task["finished_at"] = utc_now()
                task["skipped"] = True
                task["artifacts"] = result.artifacts
                task["metrics"] = {**result.metrics, "skipped": True}
                task.pop("error", None)

            self.store.update_task(self.task_id, mutate_skip)
            self.heartbeat(message=result.message or "skipped", pct=100.0)
            self._write_stage(
                ok=True,
                message=result.message,
                artifacts=result.artifacts,
                metrics=result.metrics,
                dry_run=dry_run,
                status=StageStatus.SKIPPED.value,
            )
            return 0

        if status == StageStatus.BLOCKED.value:
            def mutate_block(task: dict[str, Any]) -> None:
                task["status"] = "BLOCKED"
                task["finished_at"] = utc_now()
                task["error"] = result.message[:5000]
                task["retry_exhausted"] = True  # do not auto-retry stubs
                task["metrics"] = result.metrics

            self.store.update_task(self.task_id, mutate_block)
            self.heartbeat(message=f"blocked: {result.message[:200]}", pct=100.0)
            self._write_stage(
                ok=False,
                message=result.message[:2000],
                artifacts=[],
                metrics=result.metrics,
                dry_run=dry_run,
                error_code=result.error_code or "WORKER_BLOCKED",
                status=StageStatus.BLOCKED.value,
            )
            self._notify_alert(
                status=StageStatus.BLOCKED.value,
                message=result.message,
                error_code=result.error_code or "WORKER_BLOCKED",
                dry_run=dry_run,
            )
            return 2  # distinct from FAILED=1

        if result.ok or status == StageStatus.COMPLETED.value:
            self._complete(
                result.artifacts,
                {**result.metrics, "readiness": self._readiness},
                message=result.message,
                dry_run=dry_run,
            )
            return 0

        self._fail(
            result.message,
            dry_run=dry_run,
            error_code=result.error_code or "WORKER_FAILED",
        )
        return 1

    def _complete(self, artifacts: list[str], metrics: dict[str, Any], message: str = "ok", *, dry_run: bool = False) -> None:
        def mutate(task: dict[str, Any]) -> None:
            task["status"] = "COMPLETED"
            task["finished_at"] = utc_now()
            task["artifacts"] = artifacts
            task["metrics"] = metrics
            task.pop("error", None)
            task.pop("skipped", None)
        self.store.update_task(self.task_id, mutate)
        self.heartbeat(message="completed", pct=100.0)
        self._write_stage(
            ok=True,
            message=message,
            artifacts=artifacts,
            metrics=metrics,
            dry_run=dry_run,
            status=StageStatus.COMPLETED.value,
        )

    def _fail(self, error: str, *, dry_run: bool = False, error_code: str = "WORKER_FAILED") -> None:
        def mutate(task: dict[str, Any]) -> None:
            task["status"] = "FAILED"
            task["finished_at"] = utc_now()
            task["error"] = error[:5000]
        self.store.update_task(self.task_id, mutate)
        self.heartbeat(message=f"failed: {error[:200]}")
        self._write_stage(
            ok=False,
            message=error[:2000],
            artifacts=[],
            metrics={"readiness": self._readiness},
            dry_run=dry_run,
            error_code=error_code,
            status=StageStatus.FAILED.value,
        )
        self._notify_alert(
            status=StageStatus.FAILED.value,
            message=error,
            error_code=error_code,
            dry_run=dry_run,
        )

    def _notify_alert(
        self,
        *,
        status: str,
        message: str = "",
        error_code: str | None = None,
        dry_run: bool = False,
    ) -> None:
        """P7-E03 best-effort webhook on FAILED/BLOCKED/gate."""
        try:
            from factory.alerts import notify_stage_event

            rid = self.run_id
            if not rid and self.factory_dir.parent.name == "runs":
                rid = self.factory_dir.name
            notify_stage_event(
                run_id=rid,
                task_id=self.task_id,
                status=status,
                message=message,
                error_code=error_code,
                worker=str(self.task.get("worker") or type(self).__name__),
                dry_run_worker=dry_run,
            )
        except Exception:
            pass

    def _idempotent_skip(self) -> WorkerResultV2 | None:
        """If task already COMPLETED and force not set, skip re-execution."""
        force = bool(self.task_args.get("force") or self.task.get("force"))
        if force:
            return None
        # Re-read latest status from store
        try:
            current = self.store.task(self.task_id)
        except Exception:
            current = self.task
        if current.get("status") != "COMPLETED":
            return None
        stage_path = self.factory_dir / "stages" / f"{self.task_id}.json"
        artifacts = list(current.get("artifacts") or [])
        metrics = dict(current.get("metrics") or {})
        if stage_path.exists():
            try:
                prev = json.loads(stage_path.read_text(encoding="utf-8-sig"))
                if prev.get("ok") is False and prev.get("status") not in (
                    StageStatus.SKIPPED.value,
                    StageStatus.COMPLETED.value,
                ):
                    return None
                artifacts = list(prev.get("artifacts") or artifacts)
                metrics = {**metrics, **(prev.get("metrics") or {}), "idempotent_replay": True}
            except Exception:
                pass
        return WorkerResultV2.skipped(
            f"Idempotent skip: {self.task_id} already COMPLETED",
            artifacts=artifacts,
            metrics=metrics,
        )

    def _stub_block(self, dry_run: bool) -> WorkerResultV2 | None:
        """STUB catalog workers must not fake COMPLETED on real execute."""
        if self._readiness != WorkerReadiness.STUB.value:
            return None
        if dry_run:
            return WorkerResultV2.completed(
                f"Dry-run stub worker={self.task.get('worker')} (would BLOCK on execute)",
                metrics={"readiness": self._readiness, "catalog": self._catalog},
                dry_run=True,
                readiness=self._readiness,
            )
        return WorkerResultV2.blocked(
            f"Worker '{self.task.get('worker')}' is STUB — not implemented for production execute. "
            f"{self._catalog.get('notes') or ''}".strip(),
            readiness=self._readiness,
            metrics={"catalog": self._catalog},
        )

    @abstractmethod
    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        """Return (ok, artifacts, metrics, message). Prefer embedding WorkerResultV2 fields in metrics."""

    def run(self, *, dry_run: bool = False) -> int:
        self.heartbeat(message="started")

        # P7-B04 idempotency
        skip = self._idempotent_skip()
        if skip is not None:
            return self._apply_result(skip, dry_run=dry_run)

        # P7-B03 stub policy
        blocked = self._stub_block(dry_run)
        if blocked is not None:
            return self._apply_result(blocked, dry_run=dry_run)

        if self.needs_gpu and not self.gpu_reserved:
            if not self.gpu.acquire(self.task_id):
                self._fail("GPU reservation unavailable; planner must reserve GPU before launch", dry_run=dry_run)
                return 1
        if self.needs_gpu and not self.gpu.held_by(self.task_id):
            self._fail("GPU lock not held by this task", dry_run=dry_run)
            return 1
        try:
            ok, artifacts, metrics, message = self.execute(dry_run=dry_run)
            # Honor embedded v2 status from metrics
            embedded = (metrics or {}).get("_status")
            if embedded == StageStatus.BLOCKED.value:
                return self._apply_result(
                    WorkerResultV2.blocked(message, metrics=metrics, dry_run=dry_run, readiness=self._readiness),
                    dry_run=dry_run,
                )
            if ok:
                self._complete(
                    artifacts,
                    {**(metrics or {}), "readiness": self._readiness},
                    message=message,
                    dry_run=dry_run,
                )
                return 0
            # Adapter may signal blocked via error message prefix
            if str(message).startswith("BLOCKED:"):
                return self._apply_result(
                    WorkerResultV2.blocked(message[8:].strip(), dry_run=dry_run, readiness=self._readiness),
                    dry_run=dry_run,
                )
            self._fail(message, dry_run=dry_run)
            return 1
        except Exception as exc:
            self._fail(f"{exc}\n{traceback.format_exc(limit=10)}", dry_run=dry_run, error_code="WORKER_EXCEPTION")
            return 1
        finally:
            if self.needs_gpu:
                try:
                    self.gpu.release(self.task_id)
                except Exception:
                    pass


class MiniAdapterWorker(FactoryWorker):
    """Adapter to core lake/eval workers — honest BLOCKED if core worker missing."""

    mini_worker_id: str | None = None
    pipeline: str | None = None
    readiness = WorkerReadiness.PARTIAL.value

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        if self.pipeline:
            try:
                from core.orchestrator.dag import run_pipeline
            except Exception as exc:
                return WorkerResultV2.blocked(
                    f"core.orchestrator.dag unavailable: {exc}",
                    readiness=self._readiness,
                    dry_run=dry_run,
                ).to_tuple()
            try:
                result = run_pipeline(self.pipeline, dry_run=dry_run)
            except Exception as exc:
                return WorkerResultV2.failed(
                    f"pipeline {self.pipeline} failed: {exc}",
                    error_code="PIPELINE_ERROR",
                    dry_run=dry_run,
                    readiness=self._readiness,
                ).to_tuple()
            metrics = result.model_dump() if hasattr(result, "model_dump") else {"pipeline": self.pipeline}
            artifacts = []
            if hasattr(result, "steps"):
                artifacts = [a for step in result.steps for a in (getattr(step, "artifacts", None) or [])]
            if dry_run or result.ok:
                return WorkerResultV2.completed(
                    result.message if hasattr(result, "message") else "pipeline ok",
                    artifacts=artifacts,
                    metrics={**metrics, "pipeline": self.pipeline},
                    dry_run=dry_run,
                    readiness=self._readiness,
                ).to_tuple()
            return WorkerResultV2.failed(
                getattr(result, "message", "pipeline failed"),
                metrics=metrics,
                dry_run=dry_run,
                readiness=self._readiness,
            ).to_tuple()

        if not self.mini_worker_id:
            return WorkerResultV2.blocked(
                "Adapter missing mini_worker_id and pipeline",
                readiness=WorkerReadiness.STUB.value,
                dry_run=dry_run,
            ).to_tuple()

        try:
            from core.workers.base import get_worker, WORKER_REGISTRY
        except Exception as exc:
            return WorkerResultV2.blocked(
                f"core.workers unavailable: {exc}",
                dry_run=dry_run,
                readiness=self._readiness,
            ).to_tuple()

        if self.mini_worker_id not in WORKER_REGISTRY:
            return WorkerResultV2.blocked(
                f"Core worker {self.mini_worker_id} not registered — cannot execute",
                error_code="CORE_WORKER_MISSING",
                dry_run=dry_run,
                readiness=self._readiness,
            ).to_tuple()

        if "config_path" not in self.task_args and self.mini_worker_id in ("W-PRETRAIN", "W-TOKEN"):
            for cand in ["configs/config_v3_18M_pro.json", "configs/config_v2_12M_fixed.json"]:
                if Path(cand).exists():
                    self.task_args["config_path"] = cand
                    break

        try:
            result = get_worker(self.mini_worker_id).run(dry_run=dry_run, **self.task_args)
        except Exception as exc:
            return WorkerResultV2.failed(
                f"{self.mini_worker_id} raised: {exc}",
                error_code="CORE_WORKER_ERROR",
                dry_run=dry_run,
                readiness=self._readiness,
            ).to_tuple()

        if result.ok:
            return WorkerResultV2.completed(
                result.message,
                artifacts=list(result.artifacts or []),
                metrics=dict(result.metrics or {}),
                dry_run=dry_run,
                readiness=self._readiness,
            ).to_tuple()
        return WorkerResultV2.failed(
            result.message or "worker failed",
            metrics=dict(result.metrics or {}),
            dry_run=dry_run,
            readiness=self._readiness,
        ).to_tuple()


def module_main(worker_type: type[FactoryWorker]) -> int:
    parser = argparse.ArgumentParser(description=f"Run {worker_type.__name__} under factory")
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--factory-dir", default="factory")
    parser.add_argument("--gpu-dir", default=None, help="Shared GPU lock directory (Phase 7)")
    parser.add_argument("--run-id", default=None, help="Pipeline run id (Phase 7)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--gpu-reserved", action="store_true")
    args = parser.parse_args()
    return worker_type(
        args.task_id,
        factory_dir=args.factory_dir,
        gpu_reserved=args.gpu_reserved,
        gpu_dir=args.gpu_dir,
        run_id=args.run_id,
    ).run(dry_run=args.dry_run)
