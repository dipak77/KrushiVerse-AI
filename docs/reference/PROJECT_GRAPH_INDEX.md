# 🌾 KrushiVerse-AI — Structural Graph Index & Directory Map

> **Purpose**: This graph index provides a lightweight, token-optimized representation of the **KrushiVerse-AI** codebase. Use this document or `PROJECT_GRAPH_INDEX.json` to quickly search, query, and understand the repository layout, component roles, entry points, and data flow without scanning raw files.

---

## 🧭 Project Metadata

- **Project Name**: `KrushiVerse-AI`
- **Version**: `10.1.0` (Gen 10 Autonomous Agriculture OS)
- **Domain**: Agricultural AI, Marathi LLM, Agentic RAG, GraphRAG, Computer Vision, IoT & Satellite Telemetry
- **Primary Languages**: Python (3.11+), TypeScript, HTML/CSS
- **Core Frameworks**: FastAPI, PyTorch, Streamlit, Vite/React, Next.js, Qdrant

---

## 🌳 Full Directory Tree Structure & File Purpose Map

```
KrushiVerse-AI/
├── PROJECT_GRAPH_INDEX.json     # Machine-readable token-saving JSON Graph Index
├── README.md                    # Core project overview & quickstart guide
├── ARCHITECTURE.md              # System architectural blueprint
├── run.sh                       # Unified CLI runner (api, ui, test, dev)
├── run_dashboard.cmd            # Windows runner for Streamlit dashboard
├── run_factory.cmd              # Windows runner for Autonomous Training Factory
├── run_status.cmd               # Windows runner for system status report
├── requirements.txt             # Python dependency manifest
├── bulk_tester_master.py        # Master evaluation script across benchmark query sets
├── test_new_aliases.json        # Test suite alias mapping configuration
│
├── app/                         # CORE FASTAPI BACKEND & AGENTIC OS
│   ├── main.py                  # FastAPI REST API endpoints (Chat, RAG, Vision, Telemetry)
│   ├── config.py                # Environment configs, API keys, thresholds, database URLs
│   ├── ui_dashboard.py          # Legacy backend-bundled Streamlit runner
│   │
│   ├── agents/                  # AUTONOMOUS MULTI-AGENT SYSTEM
│   │   ├── planner.py           # Central Planner Agent: query decomposition & routing
│   │   ├── base.py              # Abstract Base Agent class interface
│   │   ├── crop_agent.py        # Specialized agent for crop selection & PoP guidelines
│   │   ├── disease_agent.py     # Specialized agent for plant disease diagnostics & treatments
│   │   ├── fertilizer_agent.py  # Specialized agent for soil nutrients & precision NPK calculations
│   │   ├── finance_agent.py     # Specialized agent for crop loans, insurance & farm economics
│   │   ├── government_agent.py  # Specialized agent for PM-Kisan & government subsidies
│   │   ├── market_agent.py      # Specialized agent for mandi prices & market price trends
│   │   ├── soil_agent.py        # Specialized agent for Soil Health Card analysis & EC/pH balance
│   │   ├── vision_agent.py      # Specialized agent integrating Leaf Disease Vision & OCR
│   │   ├── weather_agent.py     # Specialized agent for weather forecasts & climate advisory
│   │   ├── knowledge_adder_agent.py # Dynamic ingestion agent for live KB expansion
│   │   └── data_quality_gate.py # Incoming data sanitation and quality validation gate
│   │
│   ├── knowledge/               # MULTI-TIER RAG & RETRIEVAL ENGINE
│   │   ├── advanced_rag.py      # Multi-tier RAG orchestrator with cross-source RRF ranking
│   │   ├── graph_rag.py         # Knowledge graph entity-relation triplet retriever
│   │   ├── hybrid_search.py     # Lexical BM25 search + Cosine vector similarity fusion
│   │   ├── embeddings.py        # Embedding generator — feature_hash fallback (non-neural, not dense) or MiniLM/OpenAI dense when configured (acquisition_mode labeled; warning if fallback)
│   │   ├── qdrant_store.py      # Qdrant Vector DB client wrapper
│   │   ├── vector_store.py      # Local NumPy vector store fallback (disk-cached)
│   │   ├── query_understanding.py # EN/MR Crop entity extraction & intent classification
│   │   ├── reasoning_engine.py  # Structured chain-of-thought farming solution generator
│   │   ├── dataset_loader.py    # Ingests JSON/MD datasets from data/ directory
│   │   ├── web_search.py        # DuckDuckGo + Wikipedia live web fallback search client
│   │   └── tools/
│   │       └── registry.py      # External tool registry (Weather API, Mandi lookup, Scheme finder)
│   │
│   ├── live_feeds/              # TELEMETRY & PUBLIC APIS (honest acquisition_mode labeling)
│   │   ├── opendata_client.py   # Client for data.gov.in / Agmarknet Mandi commodity prices (live_api with fallback)
│   │   ├── weather_feed.py      # Open-Meteo REST API client (Temp, Humidity, Rainfall) — live_api or unavailable (no synthetic)
│   │   ├── market_feed.py       # Mandi price aggregator — live_api or local_kb_fallback (labeled)
│   │   ├── iot_feed.py          # Synthetic demo (replace with live feed) — demo soil moisture/temp telemetry (acquisition_mode: synthetic_demo)
│   │   ├── satellite_feed.py    # Synthetic demo (replace with live feed) — demo NDVI/NDWI (acquisition_mode: synthetic_demo; not Copernicus Sentinel-2)
│   │   └── predictive_feed.py   # Aggregates live_feeds into input for AI predictive models (propagates acquisition_mode)
│   │
│   ├── predictive/              # DOMAIN AI PREDICTIVE ENGINES
│   │   ├── yield_model.py       # Crop yield prediction model (Quintals/Acre)
│   │   ├── pest_outbreak_model.py # Outbreak risk percentage calculator (Temp, Humidity, Rainfall)
│   │   ├── irrigation_model.py  # Evapotranspiration (ET0) & daily drip irrigation hour calculator
│   │   └── fertilizer_planner.py# Precision target NPK fertilizer calculator (Urea, DAP, MOP per acre)
│   │
│   ├── vision/                  # COMPUTER VISION & OCR (honesty-labeled)
│   │   ├── disease_classifier.py# V14 STRICT heuristic — not a trained vision model; image bytes unused; wire KrushiVision MobileNet checkpoint core/vision/compiled/*.pt for real inference
│   │   └── ocr_processor.py     # Soil Health Card OCR parser (pH, N, P, K, EC, Organic Carbon)
│   │
│   ├── llm/                     # LLM GENERATOR & MODEL BRIDGES
│   │   ├── generator.py         # LLM response synthesizer (Marathi/English)
│   │   ├── mini_bridge.py       # Direct Python bridge connecting backend to local mini model
│   │   └── memory_store.py      # Session context & history cache
│   │
│   ├── memory/                  # FARMER PROFILE MEMORY
│   │   └── farm_memory.py       # Stores farmer location, acreage, past crop rotation, soil history
│   │
│   ├── workers/                 # KNOWLEDGE REFINEMENT WORKERS
│   │   ├── truth_crawler.py     # Web crawler for ICAR/SAU verified agricultural knowledge
│   │   ├── super_quality_worker.py # Dataset sanitation & quality auditor
│   │   ├── research_paper_parser.py # PDF/TXT parser for agricultural research papers
│   │   └── knowledge_worker.py  # Asynchronous background Knowledge Graph indexing worker
│   │
│   └── workflows/
│       └── automation.py        # Trigger-based farm automation alerts (frost, spray warnings)
│
├── mini/                        # CUSTOM SMALL LANGUAGE MODEL PLATFORM (12M - 18M SLM)
│   ├── model.py                 # Root Mini SLM module entrypoint
│   ├── paths.py                 # Centralized filesystem paths for checkpoints, runs, tokenizers
│   ├── contracts.py             # Data contracts and schema definitions
│   ├── aliases.py               # Marathi-English agricultural terminology alias mapper
│   ├── orchestrator.py          # High-level DAG orchestrator interface
│   │
│   ├── models/                  # PYTORCH MODEL ARCHITECTURE & TRAINING
│   │   ├── model.py             # Causal Decoder Transformer implementation (PyTorch)
│   │   ├── config.py            # Hyperparameter config class (vocab_size, n_layer, n_head, n_embd)
│   │   ├── pretrain.py          # Pre-training script on raw agricultural corpus
│   │   ├── sft.py               # Supervised Fine-Tuning (SFT) script for Agri-QA
│   │   ├── quantize.py          # INT8/FP16 dynamic weight quantization exporter
│   │   ├── deploy.py            # Packaging & artifact deployment exporter
│   │   ├── corpus.py            # Corpus dataset loader & tokenizer chunker
│   │   └── sft_data.py          # Instruction QA formatting loader
│   │
│   ├── tokenizer/               # CUSTOM BPE TOKENIZER
│   │   └── train.py             # Byte-Pair Encoding tokenizer training script (Marathi + English)
│   │
│   ├── eval/                    # LLM BENCHMARK & EVALUATION SUITE
│   │   ├── harness.py           # Evaluation suite harness runner
│   │   ├── gates.py             # Quality & safety assertion gate thresholds
│   │   ├── gold_sets.py         # Gold standard evaluation benchmark QA sets
│   │   ├── metrics.py           # ROUGE, BLEU, Perplexity, Exact Match calculators
│   │   └── probes.py            # Domain knowledge probing tests
│   │
│   ├── inference/               # HIGH-PERFORMANCE LOCAL INFERENCE
│   │   ├── pipeline.py          # Generation inference pipeline
│   │   ├── generate_mini.py     # Sample text generator script
│   │   ├── fallback.py          # Fallback handler when model confidence is low
│   │   └── rag_wrap.py          # RAG snippet wrapper around mini model inference
│   │
│   ├── taxonomy/                # DOMAIN ONTOLOGY & VERIFICATION
│   │   ├── domains.py           # Hierarchical agricultural taxonomy trees
│   │   ├── aliases.py           # Marathi crop name & regional dialect synonym mapping
│   │   ├── units.py             # Unit conversions (Acre, Guntha, Quintal, Kg, Hectare)
│   │   ├── regions.py           # Agro-climatic zone classifications (Maharashtra/India)
│   │   └── validator.py         # Taxonomy rule validator
│   │
│   ├── orchestrator/            # DAG TASK EXECUTION ENGINE
│   │   ├── dag.py               # DAG task builder
│   │   └── __main__.py          # CLI runner for DAG execution
│   │
│   ├── workers/                 # MODULAR LIFECYCLE WORKERS
│   │   ├── pretrain.py          # Pre-training task worker
│   │   ├── sft.py               # SFT task worker
│   │   ├── quantize.py          # Quantization task worker
│   │   ├── eval.py              # Evaluation task worker
│   │   ├── kg_build.py          # Knowledge Graph construction task worker
│   │   └── registry.py          # Task worker registry
│   │
│   ├── release/                 # RELEASE ENGINEERING & QUALIFICATION
│   │   ├── checklist.py         # Release sign-off checklist verification
│   │   ├── rc_gate.py           # Release Candidate quality gate checker
│   │   └── version_matrix.py    # Tracks dataset/tokenizer/model matrix
│   │
│   └── api/
│       └── backend_bulk_api.py  # Standalone FastAPI bulk inference service for mini model
│
├── factory/                     # AUTONOMOUS TRAINING FACTORY & SUPERVISOR
│   ├── monitor.py               # Supervisor process monitoring worker health & logs
│   ├── planner.py               # Multi-iteration DAG scheduler
│   ├── dashboard.py             # Web dashboard for monitoring training status
│   ├── gpu_manager.py           # Monitored GPU VRAM and process allocation
│   ├── state.py                 # State machine & heartbeats manager
│   └── TASK_DAG.json            # Master JSON DAG defining multi-stage training pipeline
│
├── data/                        # DOMAIN KNOWLEDGE BASE & DATA LAKE
│   ├── crops_and_diseases.json  # 20+ crops, pests, disease symptoms, organic & chemical cures
│   ├── soil_and_fertilizers.json# Soil types, pH ranges, NPK calculations, organic manures
│   ├── agri_advisories.json     # 75+ agricultural advisories & seasonal operations
│   ├── government_schemes.json  # PM-Kisan, crop insurance, solar pump, organic subsidies
│   ├── market_prices.json       # Fallback Mandi price data across Maharashtra
│   ├── knowledge_graph.json     # Knowledge Graph entity-relation triplets (GraphRAG)
│   ├── climate_zones.json       # Agro-climatic zone parameters
│   ├── seed_varieties.json      # Hybrid & indigenous seed varieties database
│   ├── irrigation_practices.json# Drip/sprinkler water requirements & crop factors
│   ├── truth_sources_whitelist.json # Whitelisted verified government agricultural URLs
│   └── lake/                    # Raw, processed, training, validation & quarantine lake
│
├── configs/                     # MODEL CONFIGURATIONS
│   ├── config_v3_18M_pro.json   # Hyperparameters for 18M Pro Mini LLM
│   ├── config_v2_12M_fixed.json # Hyperparameters for 12M Base Mini LLM
│   └── super_quality_config.json# Quality audit parameters
│
├── ui/                          # FRONTEND USER INTERFACES
│   ├── dashboard.py             # Feature-rich Streamlit interactive farmer app & AI dashboard
│   └── web/                     # Modern React + Vite + TypeScript frontend dashboard
│
├── frontend/                    # NEXT.JS WEB APP FRONTEND WRAPPER
│   └── app/                     # Next.js app directory
│
└── tests/                       # AUTOMATED TEST SUITE
    ├── test_advanced_rag.py     # Tests RAG hybrid search & RRF ranking
    ├── test_agents.py           # Tests Planner Agent and domain sub-agents
    ├── test_api.py              # Tests FastAPI REST endpoints
    ├── test_live_feeds.py       # Tests weather API and mandi price feeds
    ├── test_predictive.py       # Tests yield, pest, and fertilizer predictive engines
    ├── test_vision.py           # Tests disease classifier and soil card OCR
    └── test_mini_sprint*.py     # Sprint validation tests (Sprint 0 - 20)
```

---

## 🔗 Key Component Graph Relationships

```mermaid
graph TD
    User["Farmer / Expert User"] --> UI["Streamlit / React UI (ui/dashboard.py)"]
    UI --> API["FastAPI Backend (app/main.py)"]
    
    API --> Planner["Planner Agent (app/agents/planner.py)"]
    
    Planner --> CropAgent["Crop Agent"]
    Planner --> DiseaseAgent["Disease Agent"]
    Planner --> FertAgent["Fertilizer Agent"]
    Planner --> WeatherAgent["Weather Agent"]
    Planner --> MarketAgent["Market Agent"]
    Planner --> SoilAgent["Soil Agent"]
    Planner --> GovAgent["Government Agent"]
    Planner --> VisionAgent["Vision Agent"]
    Planner --> FinanceAgent["Finance Agent"]
    
    CropAgent & DiseaseAgent & FertAgent & WeatherAgent & MarketAgent --> RAG["Advanced RAG (app/knowledge/advanced_rag.py)"]
    
    RAG --> VectorStore["Vector Search / Qdrant"]
    RAG --> BM25["BM25 Lexical Search"]
    RAG --> GraphRAG["GraphRAG (data/knowledge_graph.json)"]
    RAG --> LiveFeeds["Live Feeds (Weather, Mandi, IoT, Satellite)"]
    
    RAG --> LLMSynth["Marathi LLM Synthesizer (app/llm/generator.py)"]
    LLMSynth --> Bridge["Mini Model Bridge (app/llm/mini_bridge.py)"]
    Bridge --> MiniSLM["Custom 18M Mini SLM (mini/models/model.py)"]
    
    LLMSynth --> Response["Structured Answer in Marathi / English"]
```

---

## ⚡ Quick Reference Commands

| Task | Command |
|---|---|
| Run FastAPI Server | `./run.sh api` (or `python -m app.main`) |
| Run Streamlit App | `./run.sh ui` (or `streamlit run ui/dashboard.py`) |
| Run Automated Tests | `./run.sh test` (or `pytest tests/`) |
| Run Factory Supervisor | `python -m factory.monitor` |
| Train Mini Tokenizer | `python mini/tokenizer/train.py` |
| Pretrain Mini Model | `python mini/models/pretrain.py --config configs/config_v3_18M_pro.json` |
| SFT Mini Model | `python mini/models/sft.py --config configs/config_v3_18M_pro.json` |
| Quantize Mini Model | `python mini/models/quantize.py` |
