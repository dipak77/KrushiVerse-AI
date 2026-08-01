"""Phase 7 Wave E — run observability: rich status, tables, lineage.

Reads only from the run store (no mutations). Used by CLI, dashboard, alerts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.run_store import FACTORY_ROOT, list_runs, load_run, resolve_run_id, run_dir, summarize_run


def _safe_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _load_stages(rdir: Path) -> list[dict[str, Any]]:
    stages_dir = rdir / "stages"
    if not stages_dir.exists():
        return []
    rows: list[dict[str, Any]] = []
    for p in sorted(stages_dir.glob("*.json")):
        data = _safe_json(p)
        if data:
            data["_path"] = str(p)
            rows.append(data)
    return rows


def _load_heartbeats(rdir: Path) -> dict[str, dict[str, Any]]:
    hb_dir = rdir / "heartbeats"
    out: dict[str, dict[str, Any]] = {}
    if not hb_dir.exists():
        return out
    for p in hb_dir.glob("*.json"):
        data = _safe_json(p)
        if data:
            out[p.stem] = data
    return out


def _task_rows(tasks: list[dict[str, Any]], stages: list[dict[str, Any]], heartbeats: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    stage_by_id = {str(s.get("task_id")): s for s in stages}
    rows: list[dict[str, Any]] = []
    for t in tasks:
        tid = str(t.get("id") or t.get("task_id") or "")
        stg = stage_by_id.get(tid) or {}
        hb = heartbeats.get(tid) or {}
        metrics = t.get("metrics") or stg.get("metrics") or {}
        loss = metrics.get("loss") or metrics.get("train_loss") or hb.get("loss")
        eta = (
            t.get("eta")
            or metrics.get("eta")
            or metrics.get("eta_human")
            or hb.get("eta_human")
            or hb.get("message")
            or ""
        )
        err = t.get("error") or stg.get("message") if not (stg.get("ok", True)) else t.get("error")
        if stg.get("status") in ("FAILED", "BLOCKED") and not err:
            err = stg.get("message") or stg.get("error_code")
        rows.append(
            {
                "task_id": tid,
                "worker": t.get("worker") or stg.get("worker"),
                "status": t.get("status") or stg.get("status") or "UNKNOWN",
                "progress_pct": t.get("progress_pct") or hb.get("progress_pct") or metrics.get("progress_pct"),
                "loss": loss,
                "eta": str(eta)[:80] if eta else "",
                "error": (str(err)[:200] if err else "") or None,
                "error_code": stg.get("error_code") or metrics.get("error_code"),
                "attempts": t.get("attempts") or t.get("attempt") or 0,
                "gpu": bool(t.get("gpu")),
                "finished_at": t.get("finished_at") or stg.get("finished_at"),
                "stage_ok": stg.get("ok"),
                "message": (stg.get("message") or hb.get("message") or "")[:120],
            }
        )
    return rows


def detailed_run_status(
    run_id: str | None = None,
    *,
    factory_root: Path | str = FACTORY_ROOT,
) -> dict[str, Any]:
    """Rich status: progress, per-stage rows, errors, loss/ETA from heartbeats."""
    root = Path(factory_root)
    rid = resolve_run_id(run_id or "latest", factory_root=root)
    base = summarize_run(rid, factory_root=root)
    rdir = run_dir(rid, factory_root=root)

    from factory.state import TaskStore

    try:
        tasks = TaskStore(rdir).read().get("tasks") or []
    except Exception:
        tasks = []

    stages = _load_stages(rdir)
    heartbeats = _load_heartbeats(rdir)
    task_rows = _task_rows(tasks, stages, heartbeats)

    errors = [
        {
            "task_id": r["task_id"],
            "status": r["status"],
            "error": r.get("error"),
            "error_code": r.get("error_code"),
        }
        for r in task_rows
        if r.get("status") in ("FAILED", "BLOCKED") or r.get("error")
    ]

    active = next((r for r in task_rows if r["status"] == "RUNNING"), None)
    loss_vals = [r["loss"] for r in task_rows if r.get("loss") is not None]
    latest_loss = loss_vals[-1] if loss_vals else (active or {}).get("loss")

    # Registry pointer (read-only)
    registry: dict[str, Any] = {}
    try:
        from factory.registry import production_version, resolve_checkpoint

        ver = production_version()
        res = resolve_checkpoint(version="production", stage="sft")
        registry = {
            "production_version": ver,
            "model_variant": res.get("model_variant") or f"kv-agri-18m@{ver}",
            "sft_ok": bool(res.get("ok")),
            "checkpoint": res.get("checkpoint_repo_relative") or res.get("checkpoint"),
        }
    except Exception as exc:
        registry = {"error": str(exc)}

    return {
        "ok": True,
        "schema_version": "1.0",
        "run_id": rid,
        "status": base.get("status"),
        "template": base.get("template"),
        "progress_pct": base.get("progress_pct"),
        "task_counts": base.get("task_counts"),
        "summary": base.get("summary"),
        "created_at": base.get("created_at"),
        "updated_at": base.get("updated_at"),
        "run_dir": str(rdir),
        "active_stage": (active or {}).get("task_id"),
        "latest_loss": latest_loss,
        "eta": (active or {}).get("eta") or "",
        "errors": errors,
        "error_count": len(errors),
        "tasks": task_rows,
        "stage_results_count": len(stages),
        "registry": registry,
        "cancelled": bool(base.get("cancelled")),
    }


def lineage_snapshot(
    run_id: str | None = None,
    *,
    factory_root: Path | str = FACTORY_ROOT,
) -> dict[str, Any]:
    """Compact lineage for smoke: run → stages → registry production."""
    detail = detailed_run_status(run_id, factory_root=factory_root)
    return {
        "run_id": detail["run_id"],
        "status": detail["status"],
        "progress_pct": detail["progress_pct"],
        "template": detail.get("template"),
        "stages": [
            {"task_id": t["task_id"], "status": t["status"], "error_code": t.get("error_code")}
            for t in detail.get("tasks") or []
        ],
        "registry": detail.get("registry"),
        "error_count": detail.get("error_count", 0),
    }


def format_status_table(detail: dict[str, Any]) -> str:
    """Human-readable table for one run."""
    lines: list[str] = []
    rid = detail.get("run_id", "?")
    status = detail.get("status", "?")
    pct = detail.get("progress_pct", 0)
    counts = detail.get("task_counts") or {}
    lines.append("=" * 100)
    lines.append(f"MWF RUN  {rid}")
    lines.append(
        f"status={status}  progress={pct}%  "
        f"done={counts.get('completed', 0)}/{counts.get('total', 0)}  "
        f"failed={counts.get('failed', 0)}  running={counts.get('running', 0)}  "
        f"pending={counts.get('pending', 0)}"
    )
    if detail.get("active_stage"):
        lines.append(f"active_stage={detail['active_stage']}  eta={detail.get('eta') or 'n/a'}  loss={detail.get('latest_loss')}")
    reg = detail.get("registry") or {}
    if reg.get("model_variant"):
        lines.append(f"registry  {reg.get('model_variant')}  sft_ok={reg.get('sft_ok')}")
    lines.append("-" * 100)
    lines.append(
        f"{'TASK':<22} {'STATUS':<11} {'WORKER':<18} {'LOSS':<8} {'ETA/MSG':<28} {'ERROR'}"
    )
    lines.append("-" * 100)
    for t in detail.get("tasks") or []:
        loss = t.get("loss")
        loss_s = f"{loss:.4f}" if isinstance(loss, (int, float)) else (str(loss)[:8] if loss else "-")
        eta = (t.get("eta") or t.get("message") or "-")[:28]
        err = (t.get("error") or t.get("error_code") or "")[:40]
        lines.append(
            f"{str(t.get('task_id') or '')[:22]:<22} "
            f"{str(t.get('status') or '')[:11]:<11} "
            f"{str(t.get('worker') or '-')[:18]:<18} "
            f"{loss_s:<8} "
            f"{eta:<28} "
            f"{err}"
        )
    if detail.get("errors"):
        lines.append("-" * 100)
        lines.append(f"errors ({detail.get('error_count', 0)}):")
        for e in detail["errors"][:10]:
            lines.append(f"  - {e.get('task_id')}: {e.get('status')} {e.get('error_code') or ''} {(e.get('error') or '')[:80]}")
    lines.append("=" * 100)
    return "\n".join(lines)


def format_runs_table(factory_root: Path | str = FACTORY_ROOT, *, limit: int = 15) -> str:
    """Multi-run overview table."""
    root = Path(factory_root)
    rows = list_runs(factory_root=root, limit=limit)
    lines = [
        f"{'RUN_ID':<36} {'STATUS':<12} {'PROGRESS':>8} {'TEMPLATE':<16} {'CREATED'}",
        "-" * 100,
    ]
    for r in rows:
        rid = str(r.get("run_id") or "")
        try:
            s = summarize_run(rid, factory_root=root)
            status = s.get("status", "?")
            pct = f"{s.get('progress_pct', 0)}%"
            tmpl = str(s.get("template") or "")[:16]
            created = str(s.get("created_at") or "")[:19]
        except Exception:
            status = r.get("status", "?")
            pct = "-"
            tmpl = str(r.get("template") or "")[:16]
            created = ""
        lines.append(f"{rid:<36} {status:<12} {pct:>8} {tmpl:<16} {created}")
    if not rows:
        lines.append("(no runs)")
    return "\n".join(lines)


def list_detailed_runs(*, factory_root: Path | str = FACTORY_ROOT, limit: int = 20) -> list[dict[str, Any]]:
    root = Path(factory_root)
    out: list[dict[str, Any]] = []
    for r in list_runs(factory_root=root, limit=limit):
        rid = r.get("run_id")
        if not rid:
            continue
        try:
            out.append(detailed_run_status(str(rid), factory_root=root))
        except Exception as exc:
            out.append({"run_id": rid, "ok": False, "error": str(exc)})
    return out
