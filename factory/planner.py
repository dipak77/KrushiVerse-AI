"""Dependency-aware, one-GPU-at-a-time planner for the v3 factory."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from factory.gpu_manager import GPUManager
from factory.monitor import write_status
from factory.state import TaskStore, utc_now


WORKER_MODULES = {
    "data": "data_worker",
    "quality": "quality_worker",
    "tokenizer": "tokenizer_worker",
    "knowledge": "knowledge_worker",
    "training": "training_worker",
    "synthetic": "synthetic_worker",
    "retrieval": "retrieval_worker",
    "eval": "eval_worker",
    "safety": "safety_worker",
    "quant": "quant_worker",
    "tester": "tester_worker",
    "deploy": "deploy_worker",
    # MWF Phase 2 — version lineage
    "register": "register_worker",
    "gate": "gate_worker",
    "promote": "promote_worker",
    # MWF Phase 3 — continuous learning
    "feedback": "feedback_worker",
    "delta": "delta_worker",
    "continuous_sft": "continuous_sft_worker",
    "compare": "compare_worker",
    "rag_refresh": "rag_refresh_worker",
}


def pid_is_running(pid: Any) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        import psutil

        return psutil.pid_exists(pid)
    except Exception:
        # os.kill(pid, 0) is supported by modern Windows Python and POSIX.
        try:
            os.kill(pid, 0)
            return True
        except (OSError, PermissionError):
            return False


class FactoryPlanner:
    def __init__(
        self,
        factory_dir: str | Path = "factory",
        *,
        max_cpu_workers: int = 2,
        gpu_dir: str | Path | None = None,
        run_id: str | None = None,
        heartbeat_ttl_seconds: int = 1800,
    ) -> None:
        """factory_dir = DAG/state root (run dir when using Phase 7 runs).

        gpu_dir = shared GPU lock root (defaults to package factory/ root, not run dir).
        """
        self.root = Path(factory_dir)
        self.run_id = run_id
        self.heartbeat_ttl_seconds = max(60, int(heartbeat_ttl_seconds))
        # Shared GPU lock at factory package root unless overridden
        default_gpu = Path(__file__).resolve().parent
        self.gpu_root = Path(gpu_dir) if gpu_dir else default_gpu
        self.store = TaskStore(self.root)
        self.gpu = GPUManager(self.gpu_root)
        self.max_cpu_workers = max(1, max_cpu_workers)

    def recover_finished_processes(self) -> list[str]:
        """Mark orphaned RUNNING processes failed; completed workers update their own state."""
        recovered: list[str] = []
        for task in self.store.read()["tasks"]:
            if task.get("status") != "RUNNING" or pid_is_running(task.get("pid")):
                continue

            task_id = str(task["id"])
            if task.get("gpu"):
                self.gpu.release(task_id)

            def mutate(current: dict[str, Any]) -> None:
                if current.get("status") == "RUNNING":
                    current["status"] = "FAILED"
                    current["finished_at"] = utc_now()
                    current["error"] = "Worker process exited before marking task complete"

            self.store.update_task(task_id, mutate)
            recovered.append(task_id)
        return recovered

    def build_command(self, task: dict[str, Any], *, dry_run: bool) -> list[str]:
        worker_name = str(task.get("worker"))
        module = WORKER_MODULES.get(worker_name)
        if not module:
            raise ValueError(f"No implemented factory adapter for worker '{worker_name}'")
        
        python_bin = sys.executable
        repo_venv_python = Path(__file__).resolve().parent.parent / "venv" / "Scripts" / "python.exe"
        if repo_venv_python.exists():
            python_bin = str(repo_venv_python)

        command = [
            python_bin,
            "-m",
            f"factory.workers.{module}",
            "--task-id",
            str(task["id"]),
            "--factory-dir",
            str(self.root),
            "--gpu-dir",
            str(self.gpu_root),
        ]
        if self.run_id:
            command.extend(["--run-id", str(self.run_id)])
        if task.get("gpu"):
            command.append("--gpu-reserved")
        if dry_run:
            command.append("--dry-run")
        return command

    def _cpu_slots(self) -> int:
        running_cpu = sum(
            1
            for task in self.store.read()["tasks"]
            if task.get("status") == "RUNNING" and not task.get("gpu")
        )
        return max(0, self.max_cpu_workers - running_cpu)

    def launch(self, task: dict[str, Any], *, dry_run: bool = False) -> int | None:
        task_id = str(task["id"])
        if task.get("status") == "RUNNING" and pid_is_running(task.get("pid")):
            return None

        # P2-01: refuse launch when max_attempts exhausted
        attempts = int(task.get("attempts") or 0)
        max_attempts = int(task.get("max_attempts") or 1)
        if task.get("status") == "FAILED" and attempts >= max_attempts:
            def exhaust(current: dict[str, Any]) -> None:
                current["retry_exhausted"] = True
                current["error"] = (
                    current.get("error") or ""
                ) + f" | max_attempts={max_attempts} exhausted"

            try:
                self.store.update_task(task_id, exhaust)
            except Exception:
                pass
            return None
        # PENDING with attempts already at/above max (shouldn't happen) — block
        if task.get("status") == "PENDING" and attempts >= max_attempts > 0 and attempts > 0:
            # only block if previously failed and requeued incorrectly
            if task.get("retry_exhausted"):
                return None

        if task.get("gpu") and not self.gpu.acquire(task_id):
            return None
        # Mark RUNNING before spawning. A fast worker may complete before Popen
        # returns; setting the state first prevents a later planner write from
        # accidentally reverting COMPLETED back to RUNNING.
        def reserve(current: dict[str, Any]) -> None:
            next_attempts = int(current.get("attempts") or 0) + 1
            max_a = int(current.get("max_attempts") or 1)
            if next_attempts > max_a:
                current["status"] = "FAILED"
                current["retry_exhausted"] = True
                current["error"] = f"max_attempts={max_a} exhausted before launch"
                current["finished_at"] = utc_now()
                return
            current["status"] = "RUNNING"
            current["started_at"] = utc_now()
            current["attempts"] = next_attempts
            current.pop("error", None)
            current.pop("retry_exhausted", None)

        self.store.update_task(task_id, reserve)
        # If reserve marked exhausted, do not spawn
        refreshed = self.store.task(task_id)
        if refreshed.get("status") != "RUNNING":
            if task.get("gpu"):
                self.gpu.release(task_id)
            return None
        try:
            command = self.build_command(task, dry_run=dry_run)
            process = subprocess.Popen(command, cwd=Path.cwd())
        except Exception:
            if task.get("gpu"):
                self.gpu.release(task_id)
            self.store.update_task(
                task_id,
                lambda current: current.update(status="FAILED", error="Planner could not start worker"),
            )
            raise

        def mutate(current: dict[str, Any]) -> None:
            if current.get("status") == "RUNNING":
                current["pid"] = process.pid

        self.store.update_task(task_id, mutate)
        return process.pid

    def mark_exhausted_failures(self) -> list[str]:
        """Tag FAILED tasks that cannot retry anymore."""
        exhausted: list[str] = []
        for task in self.store.read()["tasks"]:
            if task.get("status") != "FAILED":
                continue
            attempts = int(task.get("attempts") or 0)
            max_attempts = int(task.get("max_attempts") or 1)
            if attempts < max_attempts or task.get("retry_exhausted"):
                continue
            tid = str(task["id"])

            def mutate(current: dict[str, Any]) -> None:
                current["retry_exhausted"] = True

            self.store.update_task(tid, mutate)
            exhausted.append(tid)
        return exhausted

    def recover_stale_heartbeats(self) -> list[str]:
        """P7-B05 lite: mark RUNNING tasks failed if heartbeat older than TTL."""
        stale: list[str] = []
        now = time.time()
        hb_dir = self.root / "heartbeats"
        for task in self.store.read()["tasks"]:
            if task.get("status") != "RUNNING":
                continue
            tid = str(task["id"])
            hb = hb_dir / f"{tid}.json"
            age = None
            if hb.exists():
                age = now - hb.stat().st_mtime
            else:
                # no heartbeat file — use started_at if present
                started = task.get("started_at")
                if started:
                    try:
                        from datetime import datetime, timezone

                        ts = datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
                        age = now - ts
                    except Exception:
                        age = self.heartbeat_ttl_seconds + 1
                else:
                    age = self.heartbeat_ttl_seconds + 1
            if age is None or age <= self.heartbeat_ttl_seconds:
                continue
            if task.get("gpu"):
                try:
                    self.gpu.release(tid)
                except Exception:
                    pass

            def mutate(current: dict[str, Any], _age=age) -> None:
                if current.get("status") == "RUNNING":
                    current["status"] = "FAILED"
                    current["finished_at"] = utc_now()
                    current["error"] = f"Heartbeat stale ({int(_age)}s > ttl {self.heartbeat_ttl_seconds}s)"

            self.store.update_task(tid, mutate)
            stale.append(tid)
        return stale

    def run_once(self, *, execute: bool = False, dry_run: bool = False) -> dict[str, Any]:
        # Honour cancel flag on run.json
        if self.run_id:
            try:
                from factory.run_store import load_run, append_event, summarize_run, update_run

                meta = load_run(self.run_id, factory_root=self.gpu_root)
                if meta.get("cancelled") or meta.get("status") == "CANCELLED":
                    return {
                        "ready": [],
                        "launched": [],
                        "deferred": [],
                        "recovered": [],
                        "retries_eligible": [],
                        "retry_exhausted": [],
                        "summary": self.store.summary(),
                        "run_id": self.run_id,
                        "cancelled": True,
                    }
            except Exception:
                pass

        recovered = self.recover_finished_processes()
        stale = self.recover_stale_heartbeats()
        exhausted = self.mark_exhausted_failures()
        ready = self.store.ready_tasks()
        launched: list[str] = []
        deferred: list[str] = []
        retries: list[str] = []
        cpu_slots = self._cpu_slots()
        for task in ready:
            if task.get("status") == "FAILED":
                retries.append(str(task["id"]))
            if not execute:
                continue
            if not task.get("gpu") and cpu_slots <= 0:
                deferred.append(str(task["id"]))
                continue
            try:
                pid = self.launch(task, dry_run=dry_run)
            except Exception as exc:
                task_id = str(task["id"])
                self.store.update_task(
                    task_id,
                    lambda current: current.update(status="FAILED", error=f"Planner launch failed: {exc}"),
                )
                continue
            if pid is None:
                deferred.append(str(task["id"]))
                continue
            launched.append(str(task["id"]))
            if not task.get("gpu"):
                cpu_slots -= 1
        try:
            status = write_status(self.root)
            summary = status.get("summary") or self.store.summary()
        except Exception:
            summary = self.store.summary()

        # Update run.json summary when run-scoped
        if self.run_id:
            try:
                from factory.run_store import append_event, summarize_run, update_run

                snap_holder: dict[str, Any] = {}

                def mutate(meta: dict[str, Any]) -> None:
                    snap = summarize_run(self.run_id, factory_root=self.gpu_root)
                    snap_holder.update(snap)
                    meta["status"] = snap.get("status")
                    meta["summary"] = snap.get("summary")
                    meta["progress_pct"] = snap.get("progress_pct")

                update_run(self.run_id, mutate, factory_root=self.gpu_root)
                if launched:
                    append_event(
                        self.root,
                        {"event": "tasks_launched", "run_id": self.run_id, "launched": launched},
                    )
                # P7-E03: terminal run alert when whole run fails
                try:
                    from factory.alerts import notify_run_terminal

                    st = str(snap_holder.get("status") or "")
                    if st in ("FAILED", "CANCELLED"):
                        notify_run_terminal(
                            run_id=self.run_id,
                            status=st,
                            summary=snap_holder.get("summary") or summary,
                        )
                except Exception:
                    pass
            except Exception:
                pass

        return {
            "ready": [str(task["id"]) for task in ready],
            "launched": launched,
            "deferred": deferred,
            "recovered": recovered,
            "stale_heartbeats": stale,
            "retries_eligible": retries,
            "retry_exhausted": exhausted,
            "summary": summary,
            "run_id": self.run_id,
            "factory_dir": str(self.root),
        }


def template_path(name: str | None = None) -> Path:
    """Resolve DAG template. Use --template v3_18m_pro for config_v3_18M_pro path."""
    base = Path(__file__).resolve().parent
    aliases = {
        "default": base / "TASK_DAG.template.json",
        "v2": base / "TASK_DAG.template.json",
        "v3": base / "TASK_DAG.template.v3_18M_pro.json",
        "v3_18m": base / "TASK_DAG.template.v3_18M_pro.json",
        "v3_18m_pro": base / "TASK_DAG.template.v3_18M_pro.json",
        "18m": base / "TASK_DAG.template.v3_18M_pro.json",
        "18m_pro": base / "TASK_DAG.template.v3_18M_pro.json",
        "pro": base / "TASK_DAG.template.pro.json",
        "continuous": base / "TASK_DAG.template.continuous.json",
        "continual": base / "TASK_DAG.template.continuous.json",
        "learn": base / "TASK_DAG.template.continuous.json",
        "phase3": base / "TASK_DAG.template.continuous.json",
    }
    if not name:
        return aliases["default"]
    key = str(name).strip().lower().replace("-", "_")
    if key in aliases:
        return aliases[key]
    candidate = Path(name)
    if candidate.exists():
        return candidate
    maybe = base / name
    if maybe.exists():
        return maybe
    raise FileNotFoundError(f"Unknown factory template '{name}'. Known: {sorted(aliases)}")


def main(argv: list[str] | None = None) -> int:
    import json

    parser = argparse.ArgumentParser(description="KrushiVerseAI v3 autonomous factory planner (Phase 7 run-aware)")
    parser.add_argument("command", choices=["init", "status", "run"], nargs="?", default="run")
    parser.add_argument("--factory-dir", default="factory", help="Legacy global factory dir OR run dir")
    parser.add_argument("--gpu-dir", default=None, help="Shared GPU lock dir (default: factory package root)")
    parser.add_argument("--run-id", default=None, help="Phase 7 run id")
    parser.add_argument("--new-run", action="store_true", help="Create a new isolated run from --template")
    parser.add_argument("--auto", action="store_true", help="Keep scheduling until interrupted")
    parser.add_argument("--execute", action="store_true", help="Actually launch workers (default only reports state)")
    parser.add_argument("--dry-run", action="store_true", help="Launch workers in dry-run mode")
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--max-cpu-workers", type=int, default=2)
    parser.add_argument("--heartbeat-ttl", type=int, default=1800, help="Seconds without heartbeat before FAIL")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite TASK_DAG.json when initializing")
    parser.add_argument(
        "--template",
        default=None,
        help="DAG template: default|v2|v3_18m_pro|continuous|path/to.json",
    )
    args = parser.parse_args(argv)

    factory_dir = Path(args.factory_dir)
    run_id: str | None = args.run_id if args.run_id not in ("auto", "new") else None
    gpu_dir = Path(args.gpu_dir) if args.gpu_dir else Path(__file__).resolve().parent

    # Phase 7: create isolated run when requested
    want_new = bool(args.new_run or args.run_id in ("auto", "new"))
    if want_new:
        if not args.template:
            print(json.dumps({"error": "--template required with --new-run"}))
            return 2
        from factory.run_store import create_run

        meta = create_run(
            template_path=template_path(args.template),
            run_id=None,
            template_name=args.template,
            factory_root=gpu_dir,
            dry_run_default=args.dry_run,
        )
        run_id = str(meta["run_id"])
        factory_dir = Path(meta["run_dir"])
        print(json.dumps({"created_run": run_id, "run_dir": str(factory_dir)}, indent=2))
        if args.command == "init":
            return 0
    elif args.run_id == "latest":
        from factory.run_store import resolve_run_id, run_dir as _run_dir

        run_id = resolve_run_id("latest", factory_root=gpu_dir)
        factory_dir = _run_dir(run_id, factory_root=gpu_dir)
    elif args.run_id and args.run_id not in ("auto", "new"):
        from factory.run_store import run_dir as _run_dir

        run_id = args.run_id
        factory_dir = _run_dir(run_id, factory_root=gpu_dir)

    planner = FactoryPlanner(
        factory_dir,
        max_cpu_workers=args.max_cpu_workers,
        gpu_dir=gpu_dir,
        run_id=run_id,
        heartbeat_ttl_seconds=args.heartbeat_ttl,
    )
    if args.command == "init" and not want_new:
        path = planner.store.initialize(template_path(args.template), overwrite=args.overwrite)
        print(path)
        return 0
    if args.command == "status":
        if run_id:
            from factory.run_store import summarize_run

            print(json.dumps(summarize_run(run_id, factory_root=gpu_dir), indent=2, default=str))
            return 0
        print(json.dumps(write_status(factory_dir), indent=2))
        return 0

    while True:
        result = planner.run_once(execute=args.execute, dry_run=args.dry_run)
        print(json.dumps(result, indent=2, default=str))
        if result.get("cancelled"):
            return 0
        if args.auto and args.execute:
            summary = result.get("summary") or {}
            pending = int(summary.get("PENDING") or 0)
            running = int(summary.get("RUNNING") or 0)
            if pending == 0 and running == 0:
                return 0 if int(summary.get("FAILED") or 0) == 0 else 1
        if not args.auto:
            return 0
        time.sleep(max(args.interval, 1.0))


if __name__ == "__main__":
    raise SystemExit(main())
