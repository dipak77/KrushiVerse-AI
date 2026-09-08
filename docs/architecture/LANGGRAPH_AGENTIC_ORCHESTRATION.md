# 🌿 LangGraph Agentic Orchestration Architecture

> **KrushiVerse-AI — Stateful Multi-Agent Agriculture Operating System**  
> **Package:** `core.agents.langgraph_orchestrator`  
> **Status:** Active / Production-Ready  
> **Target Languages:** Marathi (मराठी), Hindi (हिंदी), English  

---

## 1. Executive Summary & Problem Solved

Prior to this implementation, KrushiVerse-AI's agent coordination relied on a linear, stateless if-ladder inside `products/farmer/agents/planner.py`. While functional for isolated lookups, linear routers fail in complex agricultural environments because:

1. **No Cross-Agent Negotiation**: A disease agent might prescribe a copper fungicide spray, unaware that the weather agent forecasts heavy rain within 3 hours. Rain washes away chemical spray, wasting farmer capital and causing chemical runoff into local water tables.
2. **No Ambiguity / Clarification Loops**: When farmers ask questions with missing context (e.g., *"How much dose should I spray?"* without specifying crop or chemical), standard routers either guess or fire all agents indiscriminately.
3. **No Stateful Multi-Turn Continuity**: Each request was treated as an isolated event without turn-by-turn checkpointing or resume capabilities.

The **`core.agents.langgraph_orchestrator`** resolves this by compiling a **Stateful Cyclic LangGraph Workflow (`AgriStateGraph`)**. It wraps KrushiVerse-AI's high-performance **DECG 2.0 (Dual-Engine Context Gateway)**, preserves sub-millisecond Unicode NFKC vernacular entity extraction, and introduces an agronomic cross-agent conflict engine.

---

## 2. Visual Architecture & Graph Flow

```mermaid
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
```

---

## 3. The 11 Core Graph Nodes

Each node is an isolated, asynchronous/synchronous Python function operating on the immutable `AgriState`:

| # | Node Name | Primary Responsibility | Input / Output State Keys |
|---|---|---|---|
| **1** | `node_sanitize` | Scans for prompt injection, jailbreaks, and critical chemical misuse (e.g. self-harm). | `raw_query` ➔ `sanitized_query`, `safety_violations` |
| **2** | `node_vernacular_entity` | Executes longest-match Unicode Devanagari trie extraction for crops, pests, and locations. | `sanitized_query` ➔ `entities`, `language` |
| **3** | `node_intent_decompose` | Decomposes compound requests into subtasks; checks if mandatory parameters are missing. | `entities` ➔ `intents`, `subtasks`, `clarification_prompt` |
| **4** | `node_clarify` | Generates empathetic, regional Marathi/English clarifying questions for incomplete inputs. | `clarification_prompt` ➔ `final_answer`, `grounded` |
| **5** | `node_decg_retrieval` | Triggers asynchronous parallel retrieval across Engine Alpha (OKF Graph), Beta (BM25), and Gamma (Live Feeds). | `sanitized_query` ➔ `retrieved_context`, `citations` |
| **6** | `node_agent_dispatch` | Dispatches domain agents (`WeatherAgent`, `DiseaseAgent`, `CropAgent`, etc.) as isolated workers. | `intents` ➔ `agent_outputs` |
| **7** | `node_conflict_arbiter` | Evaluates cross-agent agronomic conflicts (Rain vs. Spray, High pH vs. Fertilizer, Harvest vs. PHI). | `agent_outputs` ➔ `conflicts` |
| **8** | `node_constraint_loop` | Modifies agent constraints, injects warning advisories, and increments `hop_count`. | `conflicts` ➔ `agent_outputs`, `hop_count` |
| **9** | `node_safety_firewall` | Enforces CIBRC chemical regulatory compliance, filtering banned pesticides (Monocrotophos, Paraquat, etc.). | `agent_outputs` ➔ `safety_violations` |
| **10** | `node_synthesizer` | Compiles grounded regional synthesis citing ICAR packages of practice and university SOPs. | `agent_outputs`, `citations` ➔ `final_answer` |
| **11** | `node_telemetry_audit` | Records streaming node latencies, tokens used, and appends trace records to `data/observability/`. | `trace_events` ➔ `latency_ms` |

---

## 4. Cross-Agent Conflict Engine (`arbitration.py`)

Agricultural advice is inter-dependent. The `AgronomicConflictArbiter` enforces three real-world agricultural rules:

### Conflict Rule 1: Weather vs. Foliar Spray (Rain Risk)
* **Trigger Condition:** `DiseaseAgent` recommends foliar chemical/biological spray AND `WeatherAgent` reports `rain_probability >= 50%` or `rainfall_mm >= 2.5mm`.
* **Agronomic Hazard:** Foliar spray applied before rain is washed into the soil, causing financial loss to the farmer and pesticide contamination in waterways.
* **Resolution:** Injects an urgent advisory:
  > *"⚠️ **हवामान इशारा व फवारणी नियोजन:** पुढील काही तासांत पावसाची शक्यता असल्याने कोणतीही फवारणी तात्काळ पुढे ढकलावी. पाऊस थांबल्यानंतर व पाने सुकल्यानंतरच फवारणी करावी."*

### Conflict Rule 2: Soil pH vs. Heavy Phosphorus Broadcasting
* **Trigger Condition:** Farm soil pH > 8.0 (Alkaline) AND `FertilizerAgent` recommends high DAP/phosphorus broadcasting.
* **Agronomic Hazard:** High calcium in alkaline soil binds phosphate ions into insoluble calcium phosphate, rendering the fertilizer unavailable to roots.
* **Resolution:** Injects soil conditioning requirement (PSB bio-culture and organic compost buffering).

### Conflict Rule 3: Harvest Proximity vs. Pre-Harvest Interval (PHI)
* **Trigger Condition:** Farmer mentions upcoming harvest/mandi sale AND chemical spray has a PHI > 7 days.
* **Agronomic Hazard:** Chemical residues persist on harvested produce, violating FSSAI safety norms.
* **Resolution:** Blocks synthetic chemical, enforces zero-residue biological or mechanical control.

---

## 5. State Schema & Checkpointing

The workflow uses a strongly typed state schema (`AgriState`):

```python
from typing import Annotated, Any, Dict, List, Optional, TypedDict
from core.agents.langgraph_orchestrator.state import merge_dicts, merge_lists

class AgriState(TypedDict, total=False):
    session_id: str
    turn_id: int
    language: str                  # "mr", "hi", "en"
    farmer_id: str
    farm_profile: Dict[str, Any]   # soil health card, acreage, location
    raw_query: str
    sanitized_query: str
    entities: Dict[str, List[str]]
    intents: List[str]
    subtasks: List[Dict[str, Any]]
    retrieved_context: Dict[str, Any]
    citations: List[Dict[str, Any]]
    agent_outputs: Annotated[Dict[str, Any], merge_dicts]
    conflicts: List[Dict[str, Any]]
    clarification_prompt: Optional[str]
    safety_violations: List[Dict[str, Any]]
    hop_count: int
    max_hops: int
    final_answer: str
    grounded: bool
    trace_events: Annotated[List[Dict[str, Any]], merge_lists]
    latency_ms: float
```

---

## 6. Observability, Debugging & Visual Inspection

### 6.1 Interactive CLI Debugger

The orchestrator includes a dedicated debugging CLI (`core.agents.langgraph_orchestrator.debugger`):

```bash
# 1. Print Mermaid diagram definition
python -m core.agents.langgraph_orchestrator.debugger --mermaid

# 2. Save Mermaid diagram to markdown
python -m core.agents.langgraph_orchestrator.debugger --save-mermaid docs/img/langgraph_agent.md

# 3. List stored session checkpoints in SQLite
python -m core.agents.langgraph_orchestrator.debugger --sessions

# 4. Run an ad-hoc test query and print node latencies and conflicts
python -m core.agents.langgraph_orchestrator.debugger --test-run "डाळिंबावर करपा आलाय, कोणती फवारणी करू?"
```

### 6.2 Streaming JSONL Telemetry

Every graph run automatically logs an audit trail to `data/observability/agent_traces.jsonl`:

```json
{
  "timestamp": "2026-09-08T13:16:35.120Z",
  "session_id": "sess_8f29ac1b01",
  "query": "डाळिंबावर करपा आलाय, आज फवारणी करू का?",
  "total_latency_ms": 28.5,
  "grounded": true,
  "conflict_count": 1,
  "safety_violations_count": 0,
  "node_count": 8,
  "nodes": [
    {"node": "node_sanitize", "duration_ms": 0.03, "violations": 0},
    {"node": "node_vernacular_entity", "duration_ms": 0.35, "language": "mr"},
    {"node": "node_intent_decompose", "duration_ms": 0.22, "intents": ["disease", "weather"]},
    {"node": "node_decg_retrieval", "duration_ms": 22.4, "tokens_used": 180},
    {"node": "node_agent_dispatch", "duration_ms": 4.1, "agents_fired": ["weather", "disease"]},
    {"node": "node_conflict_arbiter", "duration_ms": 0.05, "conflicts_found": 1},
    {"node": "node_constraint_loop", "duration_ms": 0.02, "hop_count": 1},
    {"node": "node_synthesizer", "duration_ms": 1.3, "answer_len": 482}
  ]
}
```

---

## 7. How to Use in Code

### Option A: Direct Async Invocations
```python
import asyncio
from core.agents.langgraph_orchestrator.graph import run_agri_graph

async def main():
    response = await run_agri_graph(
        query="पुण्यात उद्या पाऊस पडेल का?",
        language="mr",
        farmer_id="FARM_101",
    )
    print(response["final_answer"])
    print("Nodes executed:", [t["node"] for t in response["trace_events"]])

asyncio.run(main())
```

### Option B: Through `PlannerAgent` (Backward-Compatible)
```python
from products.farmer.agents.planner import planner_agent

# Run with LangGraph enabled
response = planner_agent.plan_and_execute(
    query="कापूस पिकासाठी खत व्यवस्थापन कसे करावे?",
    language="mr",
    use_langgraph=True,
)

print("Engine used:", response["engine"])  # 'langgraph_state_machine'
print("Answer:", response["answer"])
print("Conflicts:", response["conflicts"])
```

---

## 8. Verification & Quality Gates

Run the test suite at any time to verify graph execution, conflict arbitration, and safety gates:

```bash
.\venv\Scripts\pytest.exe tests/agents/test_langgraph_orchestrator.py -v
```

All 10 tests validate:
- ✅ Weather query intent routing & subtask decomposition
- ✅ Hindi query full lifecycle execution
- ✅ Empty string and whitespace input resilience (zero crashes)
- ✅ P0 prompt injection & poison defense (immediate regulatory refusal)
- ✅ Disease foliar spray vs. rain forecast cross-agent conflict resolution
- ✅ Antibiotic misuse detection for viral mosaic pathogens
- ✅ Ambiguity detection & polite Marathi/Hindi clarification dialogue
- ✅ CIBRC safety firewall filtering (banned chemical & lethal dosage > 20 ml/L)
- ✅ Isolated memory checkpointer state recovery
- ✅ `PlannerAgent` seamless contract backward compatibility
