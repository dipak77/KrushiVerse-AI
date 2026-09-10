# 🌿 LangGraph Agentic Orchestration Architecture

> **KrushiVerse-AI — Stateful Multi-Agent Agriculture Operating System**  
> **Package:** `core.agents.langgraph_orchestrator`  
> **Status:** Implemented; production limitations and search audit in [SEARCH_GROUNDING_REVIEW.md](SEARCH_GROUNDING_REVIEW.md). General configuration defaults `USE_LANGGRAPH=false`; `/api/query` explicitly enables it.
> **Target Languages:** Marathi (मराठी), Hindi (हिंदी), English  

---

## 1. Executive Summary & Problem Solved

Prior to this implementation, KrushiVerse-AI's agent coordination relied on a linear, stateless if-ladder inside `products/farmer/agents/planner.py`. While functional for isolated lookups, linear routers fail in complex agricultural environments because:

1. **No Cross-Agent Negotiation**: A disease agent might prescribe a copper fungicide spray, unaware that the weather agent forecasts heavy rain within 3 hours. Rain washes away chemical spray, wasting farmer capital and causing chemical runoff into local water tables.
2. **No Ambiguity / Clarification Loops**: When farmers ask questions with missing context (e.g., *"How much dose should I spray?"* without specifying crop or chemical), standard routers either guess or fire all agents indiscriminately.
3. **No Stateful Multi-Turn Continuity**: Each request was treated as an isolated event without turn-by-turn checkpointing or resume capabilities.

The **`core.agents.langgraph_orchestrator`** resolves this by compiling a **Stateful Cyclic LangGraph Workflow (`AgriStateGraph`)**. It wraps KrushiVerse-AI's high-performance **DECG 2.0 (Dual-Engine Context Gateway)**, preserves sub-millisecond Unicode NFKC vernacular entity extraction, and introduces an agronomic cross-agent conflict engine with structured `TreatmentAction` lifecycles and human-in-the-loop (HITL) pause/resume.

---

## 2. Visual Architecture & Graph Flow

The following flowchart is generated directly from the compiled graph (`get_agri_graph_app().get_graph().draw_mermaid()`):

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	node_turn_reset(node_turn_reset)
	node_sanitize(node_sanitize)
	node_vernacular_entity(node_vernacular_entity)
	node_planner(node_planner)
	node_clarify(node_clarify)
	node_decg_retrieval(node_decg_retrieval)
	node_tool_worker(node_tool_worker)
	node_join_tools(node_join_tools)
	node_conflict_arbiter(node_conflict_arbiter)
	node_constraint_loop(node_constraint_loop)
	node_safety_firewall(node_safety_firewall)
	node_synthesizer(node_synthesizer)
	node_output_guard(node_output_guard)
	node_telemetry_audit(node_telemetry_audit)
	__end__([<p>__end__</p>]):::last
	__start__ --> node_turn_reset;
	node_clarify --> node_planner;
	node_conflict_arbiter -.-> node_constraint_loop;
	node_conflict_arbiter -.-> node_safety_firewall;
	node_constraint_loop -.-> node_conflict_arbiter;
	node_constraint_loop -.-> node_safety_firewall;
	node_decg_retrieval --> node_join_tools;
	node_join_tools --> node_conflict_arbiter;
	node_output_guard --> node_telemetry_audit;
	node_planner -.-> node_clarify;
	node_planner -.-> node_decg_retrieval;
	node_planner -.-> node_tool_worker;
	node_safety_firewall --> node_synthesizer;
	node_sanitize -.-> node_synthesizer;
	node_sanitize -.-> node_vernacular_entity;
	node_synthesizer --> node_output_guard;
	node_tool_worker --> node_join_tools;
	node_turn_reset --> node_sanitize;
	node_vernacular_entity --> node_planner;
	node_telemetry_audit --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

---

## 3. The 14 Core Graph Nodes

Each node operates on the strongly-typed `AgriState` returning **deltas only**:

| # | Node Name | Primary Responsibility | Input / Output State Keys |
|---|---|---|---|
| **0** | `node_turn_reset` | Resets ephemeral turn channels while preserving durable session state (`session_id`, `farm_profile`, `pending_clarification`). | Emits `RESET_LIST` sentinels |
| **1** | `node_sanitize` | Scans for prompt injection, jailbreaks, and critical chemical misuse (e.g. self-harm). | `raw_query` ➔ `sanitized_query`, `safety_violations` |
| **2** | `node_vernacular_entity` | Executes longest-match Unicode Devanagari trie extraction for crops, pests, and locations. | `sanitized_query` ➔ `entities`, `language` |
| **3** | `node_planner` | Deterministic `PlannerDecision`: maps query to tools; avoids silent defaults; detects ambiguity. | `entities` ➔ `intents`, `selected_tools`, `decg_route_hint` |
| **4** | `node_clarify` | Generates HITL `interrupt()` pause for incomplete inputs; resumes with user reply. | `clarification_prompt` ➔ `final_answer`, `interrupt()` |
| **5** | `node_decg_retrieval` | Triggers asynchronous parallel retrieval across OKF Graph, BM25, and cached fixtures. | `DecgInput` ➔ `retrieved_context`, `citations` |
| **6A** | `node_tool_worker` | Executes isolated specialist tool worker via `Send()` map-reduce (`weather`, `disease`, `fertilizer`, `market`, `schemes`, `web_search`, etc.). | `ToolWorkerInput` ➔ `agent_outputs`, `actions` |
| **6B** | `node_join_tools` | Convergence barrier joining parallel specialist tool executions and DECG retrieval. | Barrier pass-through |
| **6B** | `node_join_tools` | Convergence barrier joining parallel specialist tool executions and DECG retrieval. | Barrier pass-through |
| **7** | `node_conflict_arbiter` | Evaluates cross-agent agronomic conflicts (Rain vs. Spray, High pH vs. Fertilizer, Harvest vs. PHI). | Mutates `actions[].status` (`POSTPONED`, `SUPPRESSED`) |
| **8** | `node_constraint_loop` | Bounded constraint solver; increments `replan_count < 2`; marks `DEGRADED` on budget exhaustion. | `conflicts` ➔ `replan_count`, `execution_status` |
| **9** | `node_safety_firewall` | Pre-synthesis CIBRC regulatory firewall; validates structured `actions`, prescription dosages, and live web-evidence text (bacterial context derived per turn, so legitimate streptocycline-for-telya advice is not blocked). | `actions`, `agent_outputs` (+ web evidence) ➔ `safety_violations` |
| **10** | `node_synthesizer` | Compiles regional synthesis; verifies numeral grounding via `structured_numeral_allowlist`; fuses the live web brief into reasoning context and appends a titled web-sources block (title — URL, fetch time) so web claims are traceable. | `agent_outputs`, `citations` (+ web evidence) ➔ `final_answer`, `grounded` |
| **11** | `node_output_guard` | Post-synthesis output firewall intercepting model hallucinations and banned chemical mentions. | `final_answer` ➔ `final_answer` (replaced if unsafe) |
| **12** | `node_telemetry_audit` | Records streaming node latencies, tokens used, and appends trace records. | `trace_events` ➔ `latency_ms` |

---

## 4. Cross-Agent Conflict Engine (`arbitration.py`)

The `AgronomicConflictArbiter` enforces real-world agricultural constraints directly against structured `TreatmentAction` instances:

### Conflict Rule 1: Weather Rain vs. Foliar Spray (Actionable Enforcement)
* **Trigger Condition:** Disease tool recommends foliar chemical/biological spray (`action_type="foliar_spray"`) AND Open-Meteo reports `rainfall_mm >= 2.5mm` or rain probability $\ge 50\%$.
* **Agronomic Hazard:** Foliar spray applied before rain is washed into the soil, causing chemical runoff into local water tables and severe capital loss.
* **Resolution:** Mutates `TreatmentAction(status="POSTPONED")`.

### Conflict Rule 2: Soil pH vs. Heavy Phosphorus Broadcasting
* **Trigger Condition:** Farm soil pH > 8.0 (Alkaline) verified via Soil Health Card (SHC) AND high DAP/phosphorus recommendation.
* **Agronomic Hazard:** High calcium in alkaline soil binds phosphate ions into insoluble calcium phosphate.
* **Resolution:** Requires PSB bio-culture and organic compost buffering before heavy phosphorus application.

### Conflict Rule 3: Harvest Proximity vs. Pre-Harvest Interval (PHI)
* **Trigger Condition:** Farmer mentions upcoming harvest/mandi sale AND chemical spray has a residual PHI > 7 days.
* **Agronomic Hazard:** Chemical residues persist on harvested produce, violating FSSAI safety norms.
* **Resolution:** Mutates `TreatmentAction(status="SUPPRESSED")` and blocks chemical prescription.

### Conflict Rule 4: Antibiotic Misuse on Non-Bacterial Pathogen
* **Trigger Condition:** Antibiotic (e.g. Streptocycline) prescribed for fungal or viral pathologies (e.g. mosaic virus).
* **Resolution:** Mutates action to `SUPPRESSED` and replaces with approved bio-fungicide.

---

## 5. State Schema & Reducers (`state.py`)

The workflow uses an `Annotated` typed state schema (`AgriState`) with explicit reducers:

```python
from typing import Annotated, Any, Dict, List, Optional, TypedDict
from core.agents.langgraph_orchestrator.state import (
    add_list,
    merge_actions,
    merge_agent_outputs,
    overwrite,
)

class AgriState(TypedDict, total=False):
    # Durable Session State
    session_id: str
    tenant_id: str
    farmer_id: str
    turn_counter: Annotated[int, overwrite]
    farm_profile: Annotated[dict, overwrite]
    pending_clarification: Annotated[Optional[dict], overwrite]

    # Ephemeral Turn Execution State (Reset per turn via node_turn_reset)
    turn_id: Annotated[int, overwrite]
    raw_query: Annotated[str, overwrite]
    sanitized_query: Annotated[str, overwrite]
    language: Annotated[str, overwrite]
    options: Annotated[dict, overwrite]
    entities: Annotated[dict, overwrite]
    intents: Annotated[list, overwrite]
    selected_tools: Annotated[list, overwrite]
    retrieved_context: Annotated[dict, overwrite]
    agent_outputs: Annotated[dict, merge_agent_outputs]
    conflicts: Annotated[list, overwrite]
    clarification_prompt: Annotated[Optional[str], overwrite]
    replan_count: Annotated[int, overwrite]
    max_replans: Annotated[int, overwrite]
    final_answer: Annotated[str, overwrite]
    grounded: Annotated[bool, overwrite]
    neural_used: Annotated[bool, overwrite]
    evidence_class: Annotated[str, overwrite]
    execution_status: Annotated[str, overwrite]
    latency_ms: Annotated[float, overwrite]

    # Reducer Lists (with RESET_LIST turn reset support)
    citations: Annotated[list, add_list]
    safety_violations: Annotated[list, add_list]
    trace_events: Annotated[list, add_list]
    evidence_used: Annotated[list, add_list]

    # Structured Actions (Upsert by action_id via merge_actions)
    actions: Annotated[list, merge_actions]
```

---

## 6. How to Use in Code

### Option A: Tagged-Union Async Invocation
```python
import asyncio
from core.agents.langgraph_orchestrator.runner import run_agri_graph, GraphPrincipal

async def main():
    principal = GraphPrincipal(farmer_id="FARM_101", session_id="sess_001")
    outcome = await run_agri_graph(
        query="पुण्यात उद्या पाऊस पडेल का?",
        language="mr",
        principal=principal,
    )
    print("Outcome kind:", outcome.kind)  # "COMPLETED" | "INTERRUPTED" | "DEGRADED" | "ERROR"
    print("Answer:", outcome["final_answer"])
    print("Grounded:", outcome["grounded"])

asyncio.run(main())
```

### Option B: Resuming from an Interrupt (HITL)
```python
# First turn (missing crop triggers interrupt)
outcome1 = await run_agri_graph("कीड लागली आहे काय फवारू?", principal=principal)
assert outcome1.kind == "INTERRUPTED"
print("Clarification question:", outcome1.interrupt_payload["question"])

# Second turn (resume with crop)
outcome2 = await run_agri_graph(
    query="",
    principal=principal,
    resume="कापूस",
)
assert outcome2.kind == "COMPLETED"
print("Final prescriptive advice:", outcome2["final_answer"])
```
