"""MWF Phase 7 Wave A — immutable pipeline Run store.

Each autonomous factory execution gets a run_id and isolated directory:

  factory/runs/<run_id>/
    run.json          # run metadata + summary
    TASK_DAG.json     # isolated DAG state for this run
    events.jsonl      # append-only event log
    heartbeats/       # worker heartbeats
    stages/           # per-task result contracts
    .task_dag.lock

GPU lock remains on the parent factory root (shared resource).
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent
FACTORY_ROOT = Path(__file__).resolve().parent
RUNS_ROOT = FACTORY_ROOT / "runs"

_RUN_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{3,80}$")


def new_run_id(prefix: str = "run") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{prefix}-{stamp}-{uuid.uuid4().hex[:8]}"


def validate_run_id(run_id: str) -> str:
    rid = (run_id or "").strip()
    if not _RUN_ID_RE.match(rid):
        raise ValueError(f"Invalid run_id {run_id!r} (use alphanumeric, ._- , length 4–81)")
    return rid


def run_dir(run_id: str, *, factory_root: Path | str = FACTORY_ROOT) -> Path:
    return Path(factory_root) / "runs" / validate_run_id(run_id)


def list_runs(*, factory_root: Path | str = FACTORY_ROOT, limit: int = 50) -> list[dict[str, Any]]:
    root = Path(factory_root) / "runs"
    if not root.exists():
        return []
    rows: list[dict[str, Any]] = []
    for p in sorted(root.iterdir(), key=lambda x: x.name, reverse=True):
        if not p.is_dir():
            continue
        meta_path = p / "run.json"
        if meta_path.exists():
            try:
                rows.append(json.loads(meta_path.read_text(encoding="utf-8-sig")))
                continue
            except Exception:
                pass
        rows.append({"run_id": p.name, "status": "UNKNOWN", "path": str(p)})
        if len(rows) >= limit:
            break
    return rows[:limit]


def append_event(run_path: Path, event: dict[str, Any]) -> None:
    run_path.mkdir(parents=True, exist_ok=True)
    payload = {"ts": utc_now(), **event}
    with open(run_path / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def write_stage_result(
    run_path: Path,
    task_id: str,
    *,
    ok: bool,
    worker: str | None = None,
    message: str = "",
    artifacts: list[str] | None = None,
    metrics: dict[str, Any] | None = None,
    error_code: str | None = None,
    dry_run: bool = False,
) -> Path:
    """P7-A04 stage result contract."""
    stages = run_path / "stages"
    stages.mkdir(parents=True, exist_ok=True)
    result = {
        "schema_version": "1.0",
        "task_id": task_id,
        "worker": worker,
        "ok": ok,
        "status": "COMPLETED" if ok else "FAILED",
        "message": message,
        "artifacts": artifacts or [],
        "metrics": metrics or {},
        "error_code": error_code,
        "dry_run": dry_run,
        "finished_at": utc_now(),
    }
    path = stages / f"{task_id}.json"
    atomic_write_json(path, result)
    return path


def create_run(
    *,
    template_path: Path | str,
    run_id: str | None = None,
    template_name: str | None = None,
    factory_root: Path | str = FACTORY_ROOT,
    dry_run_default: bool = False,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create isolated run directory + TASK_DAG from template."""
    from factory.state import TaskStore

    rid = validate_run_id(run_id or new_run_id())
    root = Path(factory_root)
    rdir = run_dir(rid, factory_root=root)
    if rdir.exists() and (rdir / "run.json").exists():
        raise FileExistsError(f"Run already exists: {rdir}")

    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "heartbeats").mkdir(exist_ok=True)
    (rdir / "stages").mkdir(exist_ok=True)

    store = TaskStore(rdir)
    store.initialize(template_path, overwrite=True)

    meta: dict[str, Any] = {
        "schema_version": "1.0",
        "run_id": rid,
        "status": "PENDING",
        "template": template_name or str(template_path),
        "template_path": str(Path(template_path).resolve()),
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "factory_root": str(root.resolve()),
        "run_dir": str(rdir.resolve()),
        "dry_run_default": dry_run_default,
        "summary": {},
        "extra": extra or {},
    }
    atomic_write_json(rdir / "run.json", meta)
    append_event(rdir, {"event": "run_created", "run_id": rid, "template": meta["template"]})

    # Pointer for convenience
    atomic_write_json(root / "runs" / "LATEST_RUN.json", {"run_id": rid, "path": str(rdir), "updated_at": utc_now()})
    return meta


def load_run(run_id: str, *, factory_root: Path | str = FACTORY_ROOT) -> dict[str, Any]:
    rdir = run_dir(run_id, factory_root=factory_root)
    path = rdir / "run.json"
    if not path.exists():
        raise FileNotFoundError(f"Unknown run: {run_id} ({path})")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def update_run(run_id: str, mutate: Any, *, factory_root: Path | str = FACTORY_ROOT) -> dict[str, Any]:
    rdir = run_dir(run_id, factory_root=factory_root)
    meta = load_run(run_id, factory_root=factory_root)
    mutate(meta)
    meta["updated_at"] = utc_now()
    atomic_write_json(rdir / "run.json", meta)
    return meta


def summarize_run(run_id: str, *, factory_root: Path | str = FACTORY_ROOT) -> dict[str, Any]:
    from factory.state import TaskStore

    rdir = run_dir(run_id, factory_root=factory_root)
    meta = load_run(run_id, factory_root=factory_root)
    store = TaskStore(rdir)
    try:
        summary = store.summary()
        tasks = store.read()["tasks"]
    except FileNotFoundError:
        summary = {}
        tasks = []

    stages_dir = rdir / "stages"
    stage_files = list(stages_dir.glob("*.json")) if stages_dir.exists() else []

    n = len(tasks) or 1
    done = summary.get("COMPLETED", 0)
    failed = summary.get("FAILED", 0)
    running = summary.get("RUNNING", 0)
    pending = summary.get("PENDING", 0)

    status = meta.get("status") or "PENDING"
    if failed and not running and not pending:
        status = "FAILED"
    elif done == len(tasks) and tasks:
        status = "COMPLETED"
    elif running or (done and pending):
        status = "RUNNING"
    elif meta.get("cancelled"):
        status = "CANCELLED"

    out = {
        **meta,
        "status": status,
        "summary": summary,
        "progress_pct": round(100.0 * done / n, 1),
        "task_counts": {
            "total": len(tasks),
            "completed": done,
            "failed": failed,
            "running": running,
            "pending": pending,
        },
        "stage_results": len(stage_files),
        "run_dir": str(rdir),
    }
    return out


def cancel_run(run_id: str, *, factory_root: Path | str = FACTORY_ROOT) -> dict[str, Any]:
    def mutate(meta: dict[str, Any]) -> None:
        meta["cancelled"] = True
        meta["status"] = "CANCELLED"
        meta["cancelled_at"] = utc_now()

    meta = update_run(run_id, mutate, factory_root=factory_root)
    append_event(run_dir(run_id, factory_root=factory_root), {"event": "run_cancelled", "run_id": run_id})
    return meta


def resolve_run_id(
    run_id: str | None = None,
    *,
    factory_root: Path | str = FACTORY_ROOT,
    create_if_missing: bool = False,
    template_path: Path | str | None = None,
    template_name: str | None = None,
) -> str:
    """Resolve run_id: explicit, LATEST_RUN, or create new."""
    root = Path(factory_root)
    if run_id and run_id not in ("auto", "new", "latest"):
        return validate_run_id(run_id)
    if run_id == "latest" or (run_id is None and not create_if_missing):
        latest = root / "runs" / "LATEST_RUN.json"
        if latest.exists():
            data = json.loads(latest.read_text(encoding="utf-8-sig"))
            return str(data["run_id"])
        if not create_if_missing:
            raise FileNotFoundError("No LATEST_RUN.json — create a run first")
    if not template_path:
        raise ValueError("template_path required to create a new run")
    meta = create_run(
        template_path=template_path,
        template_name=template_name,
        factory_root=root,
    )
    return str(meta["run_id"])
