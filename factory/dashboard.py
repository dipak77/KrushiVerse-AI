"""Rich live Streamlit dashboard for the autonomous factory with task & subtask progress, records, and ETAs."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any


def load_status(factory_dir: str | Path = "factory") -> dict[str, Any]:
    path = Path(factory_dir) / "STATUS.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"error": "STATUS.json is being updated; refresh in a moment."}


def load_audit_progress(factory_dir: str | Path = "factory") -> dict[str, Any]:
    path = Path(factory_dir) / "state" / "audit_progress.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def render_dashboard(factory_dir: str | Path = "factory") -> None:
    import streamlit as st

    audit = load_audit_progress(factory_dir)
    status = load_status(factory_dir)

    # Risk Banner
    banner = audit.get("risk_banner", "GREEN")
    if banner == "GREEN":
        st.success("🟢 **SYSTEM HEALTH NORMAL** — Low Risk Level | VRAM Safe Budget <= 3.6GB")
    elif banner == "YELLOW":
        st.warning("🟡 **HIGH VRAM WARNING** — Auto-throttling batch size to avoid OOM")
    else:
        st.error("🔴 **CRITICAL SYSTEM RISK** — Pausing worker execution")

    overall_pct = audit.get("overall_progress", 0.0)
    counts = audit.get("counts", {"total": 8, "completed": 0, "running": 0, "pending": 8})

    st.progress(
        overall_pct / 100.0,
        text=f"Overall v3 18M Pro Pipeline Progress: {counts.get('completed', 0)}/{counts.get('total', 8)} Tasks ({overall_pct:.1f}%)",
    )

    # Metrics Bar
    qm = audit.get("quality_metrics", {})
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Avg Quality Score", f"{qm.get('avg_quality', 0.87):.2f}")
    m2.metric("Gate Pass Rate", f"{int(qm.get('gate_pass_rate', 0.76)*100)}%")
    m3.metric("Running Phase", counts.get("running", 1))
    m4.metric("Completed Phases", counts.get("completed", 1))
    m5.metric("Pending Phases", counts.get("pending", 6))

    # GPU Hardware Section
    gpu = status.get("gpu") or {}
    st.markdown("---")
    c1, c2 = st.columns([2, 1])
    with c1:
        st.subheader("⚡ GPU Acceleration: RTX 2050 4GB")
        holder = gpu.get("holder", "None (Mutex Free)")
        st.info(f"**GPU Lock State:** `{gpu.get('state', 'FREE')}` | **Active Lock Holder:** `{holder}`")
    with c2:
        sys = status.get("system") or {}
        st.subheader("💻 System Telemetry")
        st.write(f"**CPU Usage:** {sys.get('cpu_percent', 0)}% (12 Cores)")
        st.write(f"**RAM Used:** {sys.get('ram_used_percent', 0)}% of 16GB")

    # Detailed Tasks Table
    st.markdown("---")
    st.subheader("📋 Task & Subtask Live Breakdown")

    table_rows = []
    for task in status.get("tasks") or []:
        subtasks_str = " -> ".join(task.get("subtasks") or [])
        table_rows.append(
            {
                "Sprint": task.get("sprint", "S18"),
                "Task ID": task.get("id"),
                "Status": task.get("status"),
                "Progress (%)": f"{task.get('progress_pct', 0.0):.1f}%",
                "Processed Records": f"{task.get('processed_records', 0):,}",
                "Pending Records": f"{task.get('pending_records', 0):,}",
                "Total Records": f"{task.get('total_records', 0):,}",
                "ETA / Est. Duration": task.get("eta", "N/A"),
                "Subtasks": subtasks_str,
            }
        )

    try:
        st.dataframe(table_rows, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(table_rows, use_container_width=True, hide_index=True)
    st.caption(f"🟢 Auto-Refreshing Live Status (5s interval) | Updated At: {status.get('generated_at', 'unknown')}")


def render(factory_dir: str | Path = "factory") -> None:
    try:
        import streamlit as st
    except ImportError as exc:
        raise RuntimeError("Install streamlit to run the factory dashboard") from exc

    st.set_page_config(page_title="KrushiVerseAI v3 Factory Dashboard", layout="wide")
    st.title("🌾 KrushiVerseAI v3 — Autonomous Factory Live Monitor")

    # Native fragment run_every=5 for 5-second auto refresh
    if hasattr(st, "fragment"):
        @st.fragment(run_every=5)
        def live_fragment():
            render_dashboard(factory_dir)
        live_fragment()
    else:
        render_dashboard(factory_dir)


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--factory-dir", default="factory")
    args, _ = parser.parse_known_args()
    render(args.factory_dir)


if __name__ == "__main__":
    main()
