"""
Graph Telemetry & Tracing Engine for KrushiVerse-AI LangGraph Orchestrator.

Logs streaming node transitions, state changes, latencies, tokens, and safety events
in an OpenInference / OpenTelemetry compatible format to local JSONL and memory sinks.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("GraphTracer")

TRACES_DIR = Path("data/observability")
TRACES_DIR.mkdir(parents=True, exist_ok=True)
TRACE_LOG_PATH = TRACES_DIR / "agent_traces.jsonl"


def record_graph_trace(
    session_id: str,
    query: str,
    traces: List[Dict[str, Any]],
    total_latency_ms: float,
    grounded: bool,
    conflicts: int,
    violations: int,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Appends a structured trace record for an executed LangGraph session."""
    now_iso = datetime.now(timezone.utc).isoformat()

    event = {
        "timestamp": now_iso,
        "session_id": session_id,
        "query": query,
        "total_latency_ms": round(total_latency_ms, 2),
        "grounded": grounded,
        "conflict_count": conflicts,
        "safety_violations_count": violations,
        "node_count": len(traces),
        "nodes": traces,
        "metadata": extra or {},
    }

    try:
        with open(TRACE_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.warning("Failed to append graph trace to %s: %s", TRACE_LOG_PATH, e)

    return event


def read_latest_traces(limit: int = 20) -> List[Dict[str, Any]]:
    """Reads the most recent execution traces from disk."""
    if not TRACE_LOG_PATH.exists():
        return []

    records: List[Dict[str, Any]] = []
    try:
        with open(TRACE_LOG_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()
            for line in reversed(lines[-limit:]):
                if line.strip():
                    records.append(json.loads(line.strip()))
    except Exception as e:
        logger.error("Error reading trace log: %s", e)

    return records
