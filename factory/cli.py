"""Unified factory CLI — Phase 7.

  python -m factory run --template continuous --dry-run
  python -m factory run --template continuous --execute --auto
  python -m factory status --latest
  python -m factory status --latest --format json
  python -m factory lineage
  python -m factory alert-test
  python -m factory logs --run-id <id>
  python -m factory cancel --run-id <id>
  python -m factory list-runs
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _factory_root() -> Path:
    return Path(__file__).resolve().parent


def cmd_run(args: argparse.Namespace) -> int:
    from factory.planner import main as planner_main

    argv = ["run"]
    if args.template:
        argv.extend(["--template", args.template])
    if args.execute:
        argv.append("--execute")
    if args.dry_run:
        argv.append("--dry-run")
    if args.auto:
        argv.append("--auto")
    if args.interval is not None:
        argv.extend(["--interval", str(args.interval)])
    if args.max_cpu_workers is not None:
        argv.extend(["--max-cpu-workers", str(args.max_cpu_workers)])
    # Always create a new isolated run when template given (Phase 7 default)
    if args.template and not args.run_id:
        argv.append("--new-run")
    elif args.run_id:
        argv.extend(["--run-id", args.run_id])
    if args.factory_dir:
        argv.extend(["--factory-dir", args.factory_dir])
    return planner_main(argv)


def cmd_status(args: argparse.Namespace) -> int:
    """P7-E01: human table by default; --format json for machines."""
    from factory.observability import (
        detailed_run_status,
        format_runs_table,
        format_status_table,
        list_detailed_runs,
    )
    from factory.run_store import resolve_run_id

    root = _factory_root()
    fmt = (args.format or "table").lower()
    if getattr(args, "json", False):
        fmt = "json"

    if args.run_id or args.latest:
        rid = args.run_id or "latest"
        try:
            rid = resolve_run_id(rid, factory_root=root)
            detail = detailed_run_status(rid, factory_root=root)
            if fmt == "json":
                print(json.dumps(detail, indent=2, default=str))
            else:
                print(format_status_table(detail))
            return 0
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
            return 1

    if fmt == "json":
        out = list_detailed_runs(factory_root=root, limit=args.limit or 20)
        print(json.dumps({"runs": out, "count": len(out)}, indent=2, default=str))
    else:
        print(format_runs_table(factory_root=root, limit=args.limit or 20))
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    from factory.run_store import resolve_run_id, run_dir

    root = _factory_root()
    rid = resolve_run_id(args.run_id or "latest", factory_root=root)
    events = run_dir(rid, factory_root=root) / "events.jsonl"
    if not events.exists():
        print(json.dumps({"run_id": rid, "events": [], "message": "no events yet"}))
        return 0
    lines = events.read_text(encoding="utf-8").splitlines()
    tail = lines[-(args.tail or 50) :]
    for line in tail:
        print(line)
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    from factory.run_store import cancel_run, resolve_run_id

    root = _factory_root()
    rid = resolve_run_id(args.run_id or "latest", factory_root=root)
    meta = cancel_run(rid, factory_root=root)
    print(json.dumps(meta, indent=2, default=str))
    return 0


def cmd_list_runs(args: argparse.Namespace) -> int:
    from factory.run_store import list_runs

    rows = list_runs(factory_root=_factory_root(), limit=args.limit or 30)
    print(json.dumps(rows, indent=2, default=str))
    return 0


def cmd_registry(args: argparse.Namespace) -> int:
    from factory.registry import status_report

    print(json.dumps(status_report(), indent=2, default=str))
    return 0


def cmd_workers(args: argparse.Namespace) -> int:
    """List worker catalog readiness (Phase 7 Wave B)."""
    from factory.workers.contracts import WORKER_CATALOG

    rows = [
        {"worker": name, **meta}
        for name, meta in sorted(WORKER_CATALOG.items())
    ]
    if args.ready_only:
        rows = [r for r in rows if r.get("readiness") == "ready"]
    print(json.dumps({"workers": rows, "count": len(rows)}, indent=2))
    return 0


def cmd_lineage(args: argparse.Namespace) -> int:
    """P7-E01 lineage: run → stages → registry (JSON)."""
    from factory.observability import lineage_snapshot

    try:
        snap = lineage_snapshot(args.run_id or "latest", factory_root=_factory_root())
        print(json.dumps(snap, indent=2, default=str))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1


def cmd_alert_test(args: argparse.Namespace) -> int:
    """P7-E03 dry-run alert webhook smoke."""
    from factory.alerts import smoke_alert_dry_run

    result = smoke_alert_dry_run()
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m factory",
        description="KrushiVerse Model Worker Factory CLI (Phase 7)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Create/attach run and schedule tasks")
    p_run.add_argument("--template", default="continuous", help="v3_18m_pro | continuous | path")
    p_run.add_argument("--run-id", default=None)
    p_run.add_argument("--factory-dir", default=None)
    p_run.add_argument("--execute", action="store_true")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--auto", action="store_true")
    p_run.add_argument("--interval", type=float, default=5.0)
    p_run.add_argument("--max-cpu-workers", type=int, default=2)
    p_run.set_defaults(func=cmd_run)

    p_st = sub.add_parser("status", help="Run status table (or --format json)")
    p_st.add_argument("--run-id", default=None)
    p_st.add_argument("--latest", action="store_true")
    p_st.add_argument("--limit", type=int, default=20)
    p_st.add_argument("--format", choices=["table", "json"], default="table")
    p_st.add_argument("--json", action="store_true", help="Alias for --format json")
    p_st.set_defaults(func=cmd_status)

    p_log = sub.add_parser("logs", help="Tail run events.jsonl")
    p_log.add_argument("--run-id", default=None)
    p_log.add_argument("--tail", type=int, default=50)
    p_log.set_defaults(func=cmd_logs)

    p_can = sub.add_parser("cancel", help="Cancel a run")
    p_can.add_argument("--run-id", default=None)
    p_can.set_defaults(func=cmd_cancel)

    p_ls = sub.add_parser("list-runs", help="List recent runs")
    p_ls.add_argument("--limit", type=int, default=30)
    p_ls.set_defaults(func=cmd_list_runs)

    p_reg = sub.add_parser("registry", help="Show model registry status")
    p_reg.set_defaults(func=cmd_registry)

    p_w = sub.add_parser("workers", help="List worker readiness catalog")
    p_w.add_argument("--ready-only", action="store_true")
    p_w.set_defaults(func=cmd_workers)

    p_lin = sub.add_parser("lineage", help="Run lineage snapshot (stages + registry)")
    p_lin.add_argument("--run-id", default=None)
    p_lin.set_defaults(func=cmd_lineage)

    p_al = sub.add_parser("alert-test", help="Dry-run alert webhook (Wave E)")
    p_al.set_defaults(func=cmd_alert_test)

    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
