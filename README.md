# 🌾 KrushiVerse-AI — Autonomous AI Agriculture Platform (AI Krushi Mitra)

**Generation 10 Autonomous Agriculture Operating System** combining RAG, GraphRAG, AI Agents, Computer Vision, Live Feeds, IoT, Satellite Intelligence, Predictive Models, Workflow Automation, and Farm Memory.

Designed specifically to deliver actionable agricultural solutions in **Marathi (मराठी)** and **English**.

---

## 🌟 Architecture Highlights

```
                    Farmer Query
                        │
                        ▼
               AI Krushi Assistant
                        │
                        ▼
                  Planner Agent
                        │
 ┌──────────────────────┼──────────────────────┐
 │                      │                      │
 Weather Agent     Crop Agent          Disease Agent
 │                      │                      │
 Market Agent      Soil Agent        Fertilizer Agent
 │                      │                      │
 Government Agent  Vision Agent       Finance Agent
                        │
                        ▼
                 Knowledge Layer
       (GraphRAG + Hybrid Search + Vector Search)
                        │
                        ▼
               Unified Knowledge Platform
                        │
                        ▼
               Marathi LLM Synthesizer
                        │
                        ▼
                 Marathi Answer
```

---

## 🚀 Key Features

### 1. Agentic Multi-Agent System
- **Planner Agent:** Central coordinator that deconstructs complex farmer questions and delegates sub-tasks to specialized agents.
- **9 Specialized Agents:** Weather, Crop, Disease, Market, Soil, Fertilizer, Government, Vision, and Finance Agents.

### 2. Multi-Tiered Advanced RAG Knowledge Layer (v10.1)
- **Hybrid Search RAG:** Lexical BM25 search + Cosine Vector Semantic search fused via Reciprocal Rank Fusion (RRF).
- **GraphRAG Engine:** Knowledge Graph mapping relationships between Crops, Diseases, Soil, Weather, Fertilizers, and Government Schemes.
- **Expanded open-source KB:** 20+ crops, 20 pests/diseases, 15 schemes, 20 mandis, 75+ advisories, seed varieties, irrigation practices, climate zones (ICAR/SAU/gov-style open compilations).
- **Dense embeddings + Qdrant:** Hash / MiniLM / OpenAI-compatible embeddings; Qdrant when `QDRANT_URL` is set, otherwise local numpy dense index (disk-cached under `.cache/`).
- **data.gov.in / Agmarknet:** Live commodity prices with API key; automatic local market KB fallback.
- **Web RAG:** DuckDuckGo Instant Answers + Wikipedia (+ offline open-catalog fallbacks) for latest public knowledge.
- **Tool-augmented RAG:** Open-Meteo weather, mandi + Agmarknet tools, scheme lookup, crop PoP tools, open-source catalog — fused with local docs via cross-source RRF.
- **Streamlit “Advanced RAG & Sources” tab:** Fused docs, citations, web hits, tools, Agmarknet explorer.
- **Query understanding:** Crop entity extraction (EN/MR), intent tags, multi-query expansion.
- **Memory RAG:** Stores personalized farmer profiles, past crop rotation, soil test history, and previous interventions.
- **Live RAG:** Weather (Open-Meteo + regional feed), Agmarknet-style mandi prices, IoT sensor telemetry, and Sentinel-2 style NDVI metrics.

### 3. Computer Vision & OCR
- **Plant Leaf Disease Diagnostic Classifier:** Identifies crop diseases and provides instant organic/chemical treatment plans.
- **Soil Health Card OCR Parser:** Extracts pH, EC, Organic Carbon, Nitrogen, Phosphorus, and Potassium from scanned report text.

### 4. Predictive AI Engines
- **Yield Forecasting:** Predicts total output based on soil health, irrigation quality, and crop stage.
- **Pest Outbreak Risk Model:** Calculates outbreak probabilities using real-time humidity, temperature, and rainfall.
- **Smart Irrigation Schedule:** Calculates daily crop evapotranspiration and drip runtime hours.
- **Target Fertilizer Calculator:** Computes exact bags of Urea, DAP, and MOP required per acre.

---

## 🛠️ Quickstart Guide

### Prerequisites
- Python 3.11+
- Virtualenv / PIP

### Setup & Installation
```bash
# Clone the repository
git clone https://github.com/dipak77/KrushiVerse-AI.git
cd KrushiVerse-AI

# Execute convenience script to set up environment and run tests
./run.sh test
```

### Running the Services

#### 1. Start FastAPI Backend API:
```bash
./run.sh api
# Server starts at http://localhost:8000
```

#### 2. Start Streamlit Interactive UI Dashboard:
```bash
./run.sh ui
# Dashboard opens at http://localhost:8501
```

#### Advanced RAG API (multi-source)
```bash
# Knowledge base stats
curl http://localhost:8000/api/knowledge/stats

# Advanced retrieval: local + tools + web
curl -X POST http://localhost:8000/api/rag/advanced \
  -H "Content-Type: application/json" \
  -d "{\"query\":\"latest cotton pest advisory Maharashtra\",\"force_web\":true,\"top_k\":8}"
```

Environment flags (see `.env.example`):
- `ENABLE_WEB_RAG=true|false` (default true)
- `ENABLE_TOOL_RAG=true|false` (default true)
- `ENABLE_DENSE_RAG=true|false` (default true)
- `EMBEDDING_BACKEND=auto|hash|minilm|openai`
- `QDRANT_URL=http://127.0.0.1:6333` (optional; local dense index if unset)
- `DATA_GOV_IN_API_KEY=` free key from https://data.gov.in for live Agmarknet
- `WEB_CACHE_TTL_SEC=300`
- `RAG_TOP_K=8`

#### Open data + embeddings endpoints
```bash
curl http://localhost:8000/api/rag/backends
curl "http://localhost:8000/api/opendata/agmarknet?commodity=Cotton&state=Maharashtra"
```

---

## 🧪 Running Unit & Integration Tests

```bash
./venv/bin/pytest -v
```
The test suite validates:
- Multi-Agent execution & Planner routing
- Hybrid RAG & GraphRAG traversal
- Vision diagnostic & Soil OCR parsing
- Live weather, market, IoT, and satellite feeds
- Predictive AI yield, irrigation, and fertilizer models
- FastAPI REST endpoints

---

## 📁 Repository Directory Structure

```
KrushiVerse-AI/
├── app/                              # Core Application Layer
│   ├── config.py                     # Platform settings & configuration
│   ├── main.py                       # FastAPI application entrypoint & REST API
│   ├── ui_dashboard.py               # Streamlit UI dashboard
│   ├── agents/                       # Planner Agent & 9 Specialized Sub-Agents
│   ├── knowledge/                    # Hybrid Search (BM25+Vector), GraphRAG & KB Loader
│   ├── services/                     # Chat service & hybrid retriever
│   ├── memory/                       # Personalized Farm Memory Store
│   ├── live_feeds/                   # Weather, Mandi, IoT & Satellite Feeds
│   ├── vision/                       # Leaf Disease Classifier & Soil Card OCR
│   ├── predictive/                   # Yield, Pest Risk, Irrigation & Fertilizer Models
│   ├── workflows/                    # Automated Telemetry Audits & Alert Dispatch
│   ├── workers/                      # Knowledge, truth crawler, quality workers
│   └── llm/                          # Marathi & English Response Synthesizer
├── configs/                          # ⚙️ Canonical Config Directory (single source of truth)
│   ├── config_v3_18M_pro.json        # v3 18M Pro Premium model config (ACTIVE)
│   ├── config_v2_12M_fixed.json      # v2 12M Base model config (legacy)
│   └── super_quality_config.json     # Data quality gate thresholds
├── data/                             # Built-in Datasets (ICAR Advisories, Mandis, Schemes, KG)
├── mini/                             # 🤖 Mini LLM Factory Package
│   ├── models/                       # Model architecture, training, SFT, quantization
│   ├── eval/                         # Evaluation harness, gold sets, metrics
│   ├── inference/                    # Pipeline, RAG wrap, standalone generator
│   ├── tokenizer/                    # Domain SentencePiece tokenizer
│   ├── taxonomy/                     # Crop domains, aliases, units, regions
│   ├── release/                      # RC gate, checklist, version matrix
│   └── orchestrator/                 # DAG-based worker orchestration
├── factory/                          # 🏭 v3 Autonomous Training Factory
│   ├── pretrain_18M_pro.py           # v3 18M Pro pretrainer
│   ├── sft_18M_pro.py               # v3 18M Pro SFT trainer
│   ├── data_ops/                     # Data pipeline: audit, enhance, cleanup, build
│   ├── workers/                      # Factory worker adapters
│   └── health_monitor.py             # GPU/RAM health monitoring
├── docs/                             # 📚 Documentation (see docs/README.md for index)
│   ├── models/v1_1M_mini/            # v1 Mini model guide
│   ├── models/v3_18M_pro/            # v3 18M Pro: quality plan, chat proofs, prompts
│   ├── plans/                        # Implementation & sprint plans
│   ├── archive/v2_15M_plan/          # Historical v2 15M planning docs
│   ├── sprint-notes/                 # Sprint completion notes (S00–S20)
│   └── reference/                    # Codebase structural index
├── tests/                            # Comprehensive PyTest Suite (85 test files across 10 suites)
├── ui/                               # Streamlit Dashboard & React Web UI
├── eval/                             # Standalone evaluation scripts
├── ARCHITECTURE.md                   # Full 9-layer Architecture Blueprint
├── PHASE_WISE_SPRINT_PLAN_V3_18M_PRO.md  # Current v3 phase plan
├── requirements.txt
└── run.sh                            # Service Launcher Script
```

---

## 🤝 License
Released under the MIT License.

## 📐 Production architecture

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the complete 2026 nine-layer Agentic GraphRAG blueprint, multilingual voice flow, safety/governance requirements, evaluation plan, observability, and staged production roadmap.

## 📚 Documentation

→ **[`docs/README.md`](docs/README.md)** — Central documentation index with all docs organized by model version

### Key docs by model version:

| Model | Key Documents |
|-------|---------------|
| **v3 18M Pro** (current) | [Phase Plan](PHASE_WISE_SPRINT_PLAN_V3_18M_PRO.md) · [Data Quality](docs/models/v3_18M_pro/DATA_QUALITY_PLAN_v3.md) · [Chat Proofs](docs/models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md) |
| **v1 1M Mini** (shipped) | [Model Guide](docs/models/v1_1M_mini/MINI_MODEL_v1_GUIDE.md) · [Sprint Plan](docs/plans/v1_mini_sprint_plan.md) |
| **v2 15M** (archived) | [Archive](docs/archive/v2_15M_plan/) |

### React OS UI (reference design)

```bash
cd ui/web
npm install
npm run build
# then open http://127.0.0.1:8000/ui  (or / while FastAPI serves dist/)
# dev: npm run dev  → http://127.0.0.1:5173  (API proxy to :8000)
```

**Do not push:** `data/lake/**`, `mini/datasets/**`, tokenizer model binaries, `mini/models/checkpoints/**`, `ui/web/node_modules/**`, `prod_ready/`, `scratch/`, `factory/state/`, `factory/logs/`.

