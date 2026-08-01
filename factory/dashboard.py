"""Phase 7 Wave E — read-only Streamlit dashboard over the run store.

  streamlit run factory/dashboard.py
  streamlit run factory/dashboard.py -- --factory-dir factory

Does not mutate runs, registry, or checkpoints.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _factory_root(factory_dir: str | Path = "factory") -> Path:
    p = Path(factory_dir)
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve()


def load_legacy_status(factory_dir: str | Path = "factory") -> dict[str, Any]:
    path = Path(factory_dir) / "STATUS.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {"error": "STATUS.json is being updated; refresh in a moment."}


def render_run_dashboard(factory_dir: str | Path = "factory") -> None:
    import streamlit as st

    from factory.observability import detailed_run_status, list_detailed_runs
    from factory.run_store import list_runs

    root = _factory_root(factory_dir)

    st.caption("Read-only view of `factory/runs/*` · Phase 7 Wave E")

    runs_meta = list_runs(factory_root=root, limit=30)
    run_ids = [str(r.get("run_id")) for r in runs_meta if r.get("run_id")]

    with st.sidebar:
        st.header("Filters")
        if not run_ids:
            st.warning("No runs yet. Create one with `python -m factory run --template continuous --dry-run`")
            selected = None
        else:
            selected = st.selectbox("Run", run_ids, index=0)
        auto = st.toggle("Auto-refresh (5s)", value=True)
        st.markdown("---")
        st.markdown("**CLI**")
        st.code("python -m factory status --latest", language="bash")
        st.code("python -m factory lineage", language="bash")

    if not selected:
        st.info("Waiting for a factory run…")
        # Still show registry if possible
        try:
            detail = {"registry": detailed_run_status(run_ids[0], factory_root=root).get("registry")} if run_ids else {}
        except Exception:
            detail = {}
        reg = (detail or {}).get("registry") or {}
        if reg:
            st.metric("Production model", reg.get("model_variant") or "n/a")
        return

    try:
        detail = detailed_run_status(selected, factory_root=root)
    except Exception as exc:
        st.error(f"Failed to load run: {exc}")
        return

    status = detail.get("status") or "UNKNOWN"
    pct = float(detail.get("progress_pct") or 0)

    # Header KPIs
    with st.container(horizontal=True):
        st.metric("Run status", status, border=True)
        st.metric("Progress", f"{pct:.1f}%", border=True)
        counts = detail.get("task_counts") or {}
        st.metric("Completed", f"{counts.get('completed', 0)}/{counts.get('total', 0)}", border=True)
        st.metric("Failed", counts.get("failed", 0), border=True)
        st.metric("Errors", detail.get("error_count", 0), border=True)

    reg = detail.get("registry") or {}
    if reg.get("model_variant"):
        st.info(
            f"**Registry production:** `{reg.get('model_variant')}` · "
            f"sft_ok={reg.get('sft_ok')} · active_stage=`{detail.get('active_stage') or '—'}`"
        )

    st.progress(min(max(pct / 100.0, 0.0), 1.0), text=f"Run progress {pct:.1f}%")

    # Tasks table
    with st.container(border=True):
        st.subheader("Stages")
        rows = []
        for t in detail.get("tasks") or []:
            rows.append(
                {
                    "Task": t.get("task_id"),
                    "Status": t.get("status"),
                    "Worker": t.get("worker"),
                    "Loss": t.get("loss"),
                    "ETA / message": (t.get("eta") or t.get("message") or "")[:60],
                    "Error": (t.get("error") or t.get("error_code") or "")[:80],
                }
            )
        if rows:
            st.dataframe(rows, hide_index=True, width="stretch")
        else:
            st.write("No tasks in DAG yet.")

    # Errors
    if detail.get("errors"):
        with st.container(border=True):
            st.subheader("Errors")
            for e in detail["errors"]:
                st.error(f"**{e.get('task_id')}** [{e.get('status')}] {e.get('error_code') or ''} — {e.get('error') or ''}")

    # Recent runs overview
    with st.container(border=True):
        st.subheader("Recent runs")
        try:
            overview = list_detailed_runs(factory_root=root, limit=8)
            ov_rows = [
                {
                    "Run": o.get("run_id"),
                    "Status": o.get("status"),
                    "Progress": f"{o.get('progress_pct', 0)}%",
                    "Template": o.get("template"),
                    "Errors": o.get("error_count", 0),
                }
                for o in overview
                if o.get("ok") is not False
            ]
            if ov_rows:
                st.dataframe(ov_rows, hide_index=True, width="stretch")
        except Exception as exc:
            st.caption(f"Overview unavailable: {exc}")

    # Legacy STATUS.json (optional, collapsed)
    legacy = load_legacy_status(factory_dir)
    if legacy:
        with st.expander("Legacy factory/STATUS.json"):
            st.json(legacy)

    st.caption(
        f"run_dir=`{detail.get('run_dir')}` · template=`{detail.get('template')}` · "
        f"updated={detail.get('updated_at') or detail.get('created_at')}"
    )
    if auto:
        st.caption("Auto-refresh via fragment (5s).")


def render(factory_dir: str | Path = "factory") -> None:
    try:
        import streamlit as st
    except ImportError as exc:
        raise RuntimeError("Install streamlit to run the factory dashboard: pip install streamlit") from exc

    st.set_page_config(
        page_title="MWF Factory Runs",
        page_icon="🏭",
        layout="wide",
    )
    st.title("KrushiVerse MWF — factory runs")

    if hasattr(st, "fragment"):
        @st.fragment(run_every=5)
        def live():
            render_run_dashboard(factory_dir)

        live()
    else:
        render_run_dashboard(factory_dir)


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--factory-dir", default="factory")
    args, _ = parser.parse_known_args()
    render(args.factory_dir)


if __name__ == "__main__":
    main()
