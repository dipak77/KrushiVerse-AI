"""
LangGraph Interactive Debugger & Visual Inspector for KrushiVerse-AI.

Features:
- CLI replay & inspection of persisted SQLite checkpoints.
- Mermaid visual flow generation.
- Node latency & trace profiler.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from core.agents.langgraph_orchestrator.graph import CHECKPOINT_DB_PATH, build_agri_graph


def export_mermaid_markdown() -> str:
    """Generates Mermaid diagram code representing the compiled AgriStateGraph."""
    mermaid = """```mermaid
flowchart TD
    Start([Farmer Query]) --> node_sanitize[1. Sanitize & P0 Guardrails]
    
    node_sanitize -->|P0 Misuse Detected| node_synthesizer[10. Grounded Answer Synthesis]
    node_sanitize -->|Safe Input| node_vernacular_entity[2. Vernacular Entity & Language Trie]
    
    node_vernacular_entity --> node_intent_decompose[3. Intent Decompose & Ambiguity Check]
    
    node_intent_decompose -->|Missing Crop / Vital Info| node_clarify[4. Clarification Dialogue]
    node_intent_decompose -->|Complete Intent| node_decg_retrieval[5. DECG 2.0 Parallel RAG Retrieval]
    
    node_clarify --> node_telemetry_audit[11. Telemetry & Observability Audit]
    
    node_decg_retrieval --> node_agent_dispatch[6. Domain Agents Dispatch]
    
    subgraph SubAgents [Specialized Domain Agents]
        weather_ag[Weather Agent]
        disease_ag[Disease Agent]
        crop_ag[Crop Agent]
        market_ag[Market Agent]
        fert_ag[Fertilizer Agent]
        soil_ag[Soil Agent]
        gov_ag[Government Agent]
    end
    node_agent_dispatch -.-> SubAgents
    SubAgents -.-> node_conflict_arbiter[7. Agronomic Cross-Agent Conflict Arbiter]
    
    node_conflict_arbiter -->|Conflict Detected| node_constraint_loop[8. Constraint Loop & Advisory]
    node_conflict_arbiter -->|No Conflict| node_safety_firewall[9. CIBRC Safety & Dosage Firewall]
    
    node_constraint_loop --> node_safety_firewall
    node_safety_firewall --> node_synthesizer
    
    node_synthesizer --> node_telemetry_audit
    node_telemetry_audit --> Done([Output & Citations Delivered])
    
    style node_conflict_arbiter fill:#fff3cd,stroke:#ffc107,stroke-width:2px;
    style node_constraint_loop fill:#ffebee,stroke:#f44336,stroke-width:2px;
    style node_decg_retrieval fill:#e8f5e9,stroke:#4caf50,stroke-width:2px;
    style node_safety_firewall fill:#e1f5fe,stroke:#03a9f4,stroke-width:2px;
```"""
    return mermaid


def list_stored_sessions(limit: int = 15) -> None:
    """Lists saved session threads from SQLite checkpointer."""
    if not CHECKPOINT_DB_PATH.exists():
        print("No checkpoint database found at", CHECKPOINT_DB_PATH)
        return

    try:
        conn = sqlite3.connect(str(CHECKPOINT_DB_PATH))
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        print(f"Database contains tables: {tables}")

        # Checkpoints table query
        if "checkpoints" in tables:
            cursor.execute("SELECT thread_id, checkpoint_id, checkpoint FROM checkpoints ORDER BY rowid DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            print(f"\n--- Stored Session Checkpoints (Latest {len(rows)}) ---")
            for tid, cid, _ in rows:
                print(f"Thread ID: {tid} | Checkpoint ID: {cid}")
        else:
            print("Checkpoints table not yet populated.")
        conn.close()
    except Exception as e:
        print("Error reading checkpoints:", e)


def main():
    p = argparse.ArgumentParser(description="KrushiVerse-AI LangGraph Debugger")
    p.add_argument("--mermaid", action="store_true", help="Print Mermaid diagram markdown")
    p.add_argument("--save-mermaid", type=str, help="Save Mermaid diagram to a file")
    p.add_argument("--sessions", action="store_true", help="List active session checkpoints in SQLite")
    p.add_argument("--test-run", type=str, help="Run an ad-hoc query through the graph")
    args = p.parse_args()

    if args.mermaid:
        print(export_mermaid_markdown())
    elif args.save_mermaid:
        Path(args.save_mermaid).write_text(export_mermaid_markdown(), encoding="utf-8")
        print(f"Saved Mermaid diagram to {args.save_mermaid}")
    elif args.sessions:
        list_stored_sessions()
    elif args.test_run:
        import asyncio
        from core.agents.langgraph_orchestrator.graph import run_agri_graph
        print(f"Executing: {args.test_run}")
        res = asyncio.run(run_agri_graph(args.test_run))
        print("\n--- Final Answer ---")
        print(res.get("final_answer"))
        print("\n--- Conflicts Detected ---")
        print(json.dumps(res.get("conflicts", []), indent=2, ensure_ascii=False))
        print("\n--- Node Latencies ---")
        for t in res.get("trace_events", []):
            print(f"  {t.get('node')}: {t.get('duration_ms')} ms")
    else:
        p.print_help()


if __name__ == "__main__":
    main()
