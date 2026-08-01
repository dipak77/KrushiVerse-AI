# 🌾 KrushiVerse-AI — Comprehensive Project Overview & Architecture Guide

> **Version:** 10.2 / v3 18M Pro  
> **Target Languages:** Marathi (मराठी), English  
> **Repository Owner / Platform:** KrushiVerse-AI (Dipak Harane)  
> **Document Purpose:** Complete architectural overview, module inventory, end-to-end flow descriptions, gap/duplication audit, and model factory refactoring blueprint for human engineers and AI coding assistants.

---

## 📋 Table of Contents

1. [Executive Summary & Core Vision](#1-executive-summary--core-vision)
2. [Comprehensive Module Inventory (The 6 Core Layers)](#2-comprehensive-module-inventory-the-6-core-layers)
   - [2.1 `app/` — Core Application & Multi-Agent RAG Engine](#21-app--core-application--multi-agent-rag-engine)
   - [2.2 `mini/` — Mini LLM Package & Model Framework](#22-mini--mini-llm-package--model-framework)
   - [2.3 `factory/` — Autonomous Training Factory & Pipeline](#23-factory--autonomous-training-factory--pipeline)
   - [2.4 `gateway/` & `backend-node/` — Node.js Gateway & Security Firewall](#24-gateway--backend-node--nodejs-gateway--security-firewall)
   - [2.5 `ui/` — Client & Operator User Interfaces](#25-ui--client--operator-user-interfaces)
   - [2.6 `configs/`, `data/`, `prod_ready/`, `eval/`, `docs/`, `tests/` — Governance & Data](#26-configs-data-prod_ready-eval-docs-tests--governance--data)
3. [End-to-End Operational Architecture & Data Flows](#3-end-to-end-operational-architecture--data-flows)
   - [3.1 Farmer Request Lifecycle (Inference Data Flow)](#31-farmer-request-lifecycle-inference-data-flow)
   - [3.2 Autonomous Model Pipeline (Training & Build Data Flow)](#32-autonomous-model-pipeline-training--build-data-flow)
4. [Deep-Dive Audit: Gaps, Code Duplications & Structural Fragmentation](#4-deep-dive-audit-gaps-code-duplications--structural-fragmentation)
   - [4.1 Mirrored Code Duplication in `functions/`](#41-mirrored-code-duplication-in-functions)
   - [4.2 Worker Fragmentation Across Three Directories](#42-worker-fragmentation-across-three-directories)
   - [4.3 UI Layer Fragmentation (Dual Streamlit + React)](#43-ui-layer-fragmentation-dual-streamlit--react)
   - [4.4 Training Logic Split (`mini/models/` vs `factory/`)](#44-training-logic-split-minimodels-vs-factory)
   - [4.5 Server Entrypoint & API Router Scatter](#45-server-entrypoint--api-router-scatter)
   - [4.6 Evaluation & Benchmark Script Dispersal](#46-evaluation--benchmark-script-dispersal)
5. [Proposed Refactoring Blueprint: Modular Model Build Pipeline](#5-proposed-refactoring-blueprint-modular-model-build-pipeline)
   - [5.1 Refactored Factory Module Architecture](#51-refactored-factory-module-architecture)
   - [5.2 Stage 1: Multilingual Data Ingestion & Ingestion Pipeline](#52-stage-1-multilingual-data-ingestion--ingestion-pipeline)
   - [5.3 Stage 2: Super Data Quality Refiner (Automated Quality Gate)](#53-stage-2-super-data-quality-refiner-automated-quality-gate)
   - [5.4 Stage 3: Domain Tokenizer & Binary Corpus Pre-processing](#54-stage-3-domain-tokenizer--binary-corpus-pre-processing)
   - [5.5 Stage 4: Model Build & Fine-Tuning Engine (Model Factory Pattern)](#55-stage-4-model-build--fine-tuning-engine-model-factory-pattern)
   - [5.6 Stage 5: Evaluation & Quality Gatekeeper Module](#56-stage-5-evaluation--quality-gatekeeper-module)
   - [5.7 Stage 6: Client App Packaging & Ready-to-Use Serving Layer](#57-stage-6-client-app-packaging--ready-to-use-serving-layer)
6. [Developer & AI Agent Operational Guide](#6-developer--ai-agent-operational-guide)

---

## 1. Executive Summary & Core Vision

**KrushiVerse-AI (AI Krushi Mitra / शेतीमित्र AI)** is an autonomous, regional-first agricultural intelligence operating system. Unlike traditional QA systems or static LLM wrappers, KrushiVerse-AI unifies **Multi-Agent Systems, Multi-Tier RAG (Vector + BM25 + GraphRAG + Web + Tools), Computer Vision Leaf Pathogen Diagnostics, Soil Health Card OCR, Live Meteorological/Market Feeds, Predictive Agri Models, and an In-House Autonomous LLM Model Training Engine** (custom 1M to 18M parameter domain models).

The platform is designed to run efficiently on low-resource infrastructure (local GPU/CPU or lightweight cloud instances) while providing actionable, grounded advice to Indian farmers in **Marathi (मराठी)** and **English**.

---

## 2. Comprehensive Module Inventory (Flagship 7-Directory Architecture)

The codebase is organized into **7 Canonical Top-Level Directories**:

```
KrushiVerse-AI/
├── 📦 apps/                         # 1. Self-Contained Application Packages
│   ├── krushiverse_chat_app/     #    - PRIMARY APP 1: Main User Chat Client (ChatGPT/Gemini-Style Express + Firestore)
│   ├── farmer_client_app/        #    - App 1 Backend: Farmer Client Services & FastAPI Backend (:8000)
│   │   ├── main.py               #      - FastAPI server entrypoint
│   │   └── ui/                   #      - Self-Contained UI (ui/web React SPA & ui/streamlit Dashboard)
│   ├── qa_eval_app/              #    - App 2: QA Evaluation & Gap Analysis App (:8002)
│   └── pipeline_monitor_app/     #    - App 3: Model Build Pipeline Monitor App (:8003)
├── 🧠 core/                         # 2. Shared ML Core, Models & Devanagari Marathi NLP
│   ├── taxonomy/                 #    - Marathi NLP stemmer, aliases & domain rules
│   ├── models/                   #    - PyTorch Transformer models (v0.3 - v3 18M Pro)
│   ├── tokenizer/                #    - SentencePiece 8k unigram tokenizer
│   └── inference/                #    - Standalone model generator & inference engine
├── ⚙️ factory/                      # 3. Autonomous Model Build Pipeline & Training Engine
│   ├── pretrain_18M_pro.py       #    - 18M Pro Pretraining engine
│   ├── sft_18M_pro.py            #    - Supervised Fine-Tuning engine
│   ├── checkpoints/              #    - Model checkpoints (checkpoint_sft_final.pt)
│   ├── logs/                     #    - Pipeline run logs (status.log, planner.log)
│   └── state/                    #    - Pipeline state files (STATUS.json, TASK_DAG.json)
├── 🚀 deploy/                       # 4. Deployment & Security Gateways
│   ├── gateway/                  #    - Port 3000 Node.js Express Security Gateway
│   ├── firebase/                 #    - Firebase Cloud Functions & Hosting config
│   └── docker/                   #    - Dockerfile & container build files
├── 📊 data/                         # 5. Datasets & Raw ICAR Truth Sources
├── 📚 docs/                         # 6. Architecture Guides & Platform Specifications
└── 🧪 tests/                        # 7. App-Wise Unit & Integration Test Suites
    ├── app1_client/              #    - App 1 tests
    ├── app2_eval/                #    - App 2 tests
    └── app3_pipeline_monitor/    #    - App 3 tests
```

---

### 2.1 `app/` — Core Application & Multi-Agent RAG Engine

The `app/` directory serves as the primary Python backend service (`FastAPI` running on port `8000`). It orchestrates intelligent farmer query processing, retrieval, diagnostics, and predictions.

* **`app/main.py`**: FastAPI entrypoint providing REST endpoints (`/api/rag/advanced`, `/api/agents/chat`, `/api/vision/predict`, `/api/predictive/*`, `/api/ui/*`).
* **`app/config.py`**: Central platform configuration loader (`Pydantic BaseSettings`).
* **`app/agents/`**: Multi-agent framework containing:
  * `planner.py`: `PlannerAgent` that breaks down farmer queries into structured execution DAGs.
  * `weather_agent.py`, `crop_agent.py`, `disease_agent.py`, `market_agent.py`, `soil_agent.py`, `fertilizer_agent.py`, `government_agent.py`, `vision_agent.py`, `finance_agent.py`: 9 specialized domain agents.
* **`app/knowledge/`**: Advanced multi-tier RAG engine:
  * `hybrid_search.py`: Lexical BM25 + Cosine Vector Semantic Search fused via Reciprocal Rank Fusion (RRF).
  * `graph_rag.py`: Knowledge Graph engine (`NetworkX` / triples) representing entity relationships (Crop ↔ Disease ↔ Fertilizer ↔ Scheme).
  * `advanced_rag.py`: Multi-source retriever combining local KB, live web (DuckDuckGo/Wikipedia), and external tools.
  * `embeddings.py`: Vector embedding manager (Hash, MiniLM, OpenAI, Qdrant integration).
  * `dataset_loader.py`: Ingestion loader for ICAR advisories, mandis, schemes, and crop PoP catalogs.
  * `tools/`: Executable tools registry (Agmarknet, Open-Meteo, Crop PoP lookup).
* **`app/live_feeds/`**: Real-time agricultural telemetry connectors:
  * `weather_feed.py`: Open-Meteo API reader with IMD weather advisories.
  * `market_feed.py` & `opendata_client.py`: Mandi price reader with `data.gov.in` Agmarknet API integration.
  * `iot_feed.py`: IoT soil moisture, EC, and temperature sensor telemetry simulator.
  * `satellite_feed.py`: Sentinel-2 vegetation indices (NDVI / NDWI) computation.
* **`app/vision/`**: Vision and OCR diagnostic engines:
  * `disease_classifier.py`: Plant leaf disease identification & treatment plan generator.
  * `ocr_processor.py`: Soil Health Card text extraction parser (extracts pH, NPK, EC).
* **`app/predictive/`**: Agronomic mathematical models:
  * `yield_model.py`: Crop yield output forecaster.
  * `pest_outbreak_model.py`: Microclimate humidity/temperature pathogen risk calculator.
  * `irrigation_model.py`: Evapotranspiration (ETc) & drip irrigation runtime scheduler.
  * `fertilizer_planner.py`: Soil-test-backed NPK fertilizer bag target calculator.
* **`app/memory/`**: `farm_memory.py` managing multi-season farmer profile logs and field history.
* **`app/llm/`**: `marathi_synthesizer.py` generating grounded Marathi responses with source citations.
* **`app/ui_dashboard.py`**: JSON endpoint data supplier for the React frontend dashboard (`/api/ui/*`).

---

### 2.2 `mini/` — Mini LLM Package & Model Framework

The `mini/` package provides the core PyTorch model definitions, tokenizer, taxonomy, and baseline execution workers for small language models (1M, 12M, 18M parameters).

* **`mini/models/`**:
  * `model.py` & `v3_18M_pro.py`: Llama-style PyTorch Transformer models (RoPE embeddings, SwiGLU activations, GQA attention).
  * `pretrain.py`: Baseline pretraining loop for raw text corpora.
  * `sft.py`: Supervised Fine-Tuning trainer using instruction-response pairs.
  * `quantize.py`: Weight quantization engine (FP16 → INT8 / GGUF / ONNX).
  * `config.py`: Architecture parameter definitions (`vocab_size`, `n_layers`, `n_heads`, `dim`).
  * `corpus.py` & `sft_data.py`: PyTorch dataset wrappers and token batching utilities.
  * `deploy.py`: Export and packaging helper for inference deployment.
* **`mini/tokenizer/`**: Custom SentencePiece / BPE tokenizer trained on bilingual Marathi-English agricultural corpora.
* **`mini/taxonomy/`**: Domain taxonomy maps (`aliases.py`, `service.py`) for standardizing crop names, local Marathi terms, disease aliases, and units.
* **`mini/eval/`**: Model evaluation framework (`harness.py`, `gold_sets.py`, `gates.py`, `metrics.py`).
* **`mini/inference/`**: Lightweight streaming text generator and RAG-augmented inference wrapper.
* **`mini/orchestrator/`**: DAG-based execution pipeline (`TASK_DAG.template.pro.json`) orchestrating worker tasks.
* **`mini/workers/`**: Suite of 25 modular python workers (data ingestion, QA synthesis, dataset standardization, quality audit, RAG integration, testing, etc.).

---

### 2.3 `factory/` — Autonomous Training Factory & Pipeline

The `factory/` directory provides the production-grade v3 18M Pro model build factory, autonomous execution servers, data quality pipelines, and system monitoring.

* **`factory/pretrain_18M_pro.py`**: Production pre-trainer script for the 18M parameter model.
* **`factory/sft_18M_pro.py`**: Production SFT trainer using high-quality instruction datasets.
* **`factory/server.py` & `server_hardened.py`**: Dedicated FastAPI factory management server (Port `8001` or isolated process) controlling background DAG execution, worker lifecycle, and status reports.
* **`factory/data_ops/`**: Data pipeline operations:
  * `audit_data.py`, `clean_data.py`, `enhance_data.py`, `build_dataset.py`, `synthesize_data.py`.
* **`factory/health_monitor.py` & `gpu_manager.py`**: Real-time VRAM, RAM, CPU, and temperature tracking with auto-throttling safety controls.
* **`factory/risk_manager.py`**: Failure handling and automated checkpoint rollback engine.
* **`factory/eval_gold_sft.py` & `eval_bulk30_neural.py`**: Gold-standard evaluation scripts assessing instruction following and reasoning quality.
* **`factory/workers/`**: 14 factory worker wrapper scripts.

---

### 2.4 `gateway/` & `backend-node/` — Node.js Gateway & Security Firewall

* **`gateway/index.js` (Port 3000)**: Express-based API Gateway acting as the public entrypoint:
  * Security headers via `Helmet` and CORS enforcement.
  * IP-based rate limiting (Anti-DDoS).
  * LRU cache storing repeated queries (0 GPU cost, <2ms response time).
  * Reverse proxy routing `/api/*` to FastAPI (`:8000`) and serving static UI builds.
* **`backend-node/index.js` (Port 5000)**: Secondary Express server managing user session authentication, farm data storage, and legacy API endpoints.

---

### 2.5 `ui/` — Client & Operator User Interfaces

* **`ui/web/`**: **Primary Client Interface**. Modern React + Vite + TypeScript application with Tailwind CSS styling, providing farmer dashboards, chat interfaces, disease diagnostics, and telemetry visualizers.
* **`ui/dashboard.py`**: Legacy/Developer Streamlit UI for rapid operational testing.
* **`factory/chat_ui_v3.py`**: Streamlit interface specifically used for factory testing of fine-tuned model checkpoints.

---

### 2.6 `configs/`, `data/`, `prod_ready/`, `eval/`, `docs/`, `tests/` — Governance & Data

* **`configs/`**: Canonical system configurations (`config_v3_18M_pro.json`, `config_v2_12M_fixed.json`, `super_quality_config.json`).
* **`data/`**: Structured agricultural datasets (ICAR crop PoP, mandis, government schemes, disease databases, KG triples).
* **`prod_ready/`**: Verified, super-quality instruction JSONL datasets (`COMPLETE_2K_chat_new.jsonl`, `super_quality_1k_clean.jsonl`, `synth_identity_founder_500.jsonl`).
* **`eval/`**: Standalone evaluation and proof-generation scripts.
* **`docs/`**: Comprehensive developer documentation, sprint logs (S00–S20), model cards, and architectural specifications.
* **`tests/`**: Pytest test suite containing 47 test modules validating RAG, multi-agent routing, vision, live feeds, model training, and API endpoints.

---

## 3. End-to-End Operational Architecture & Data Flows

### 3.1 Farmer Request Lifecycle (Inference Data Flow)

```
[Farmer Input: Marathi/English Voice/Text/Image]
                       │
                       ▼
          [Gateway Firewall (Port 3000)]
         (Rate Limiting & LRU Query Cache)
                       │ (Cache Miss)
                       ▼
          [FastAPI Server (Port 8000)]
                       │
                       ▼
             [Planner Agent Router]
  (Deconstructs query into intent & target sub-tasks)
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
  [Vision/OCR]   [Live Feeds]   [Knowledge Layer]
  (Leaf/Soil)   (IMD/Mandi/IoT) (GraphRAG+Vector+BM25)
        │              │              │
        └──────────────┼──────────────┘
                       │
                       ▼
             [Unified Evidence Fusion]
           (Reciprocal Rank Fusion RRF)
                       │
                       ▼
          [Mini LLM / Synthesizer Engine]
        (Grounded Marathi/English Answer)
                       │
                       ▼
       [Client App (React UI / REST JSON / TTS)]
```

---

### 3.2 Autonomous Model Pipeline (Training & Build Data Flow)

```
 [Raw Agricultural Corpora & Knowledge Base]
                       │
                       ▼
     [Stage 1: Ingestion & Taxonomy Normalizer]
      (Standardizes Marathi terms, crop aliases)
                       │
                       ▼
     [Stage 2: Super Data Quality Refiner]
  (MinHash Deduplication & Quality Threshold Filters)
                       │
                       ▼
    [Stage 3: SentencePiece Tokenizer & Packing]
 (Binary pretrain corpus build & SFT pair formatting)
                       │
                       ▼
     [Stage 4: Model Build & SFT Factory]
 ├── Pretraining (v3 18M Pro Transformer Base)
 ├── Supervised Fine-Tuning (SFT Instruction Tuning)
 └── Quantization (FP16 -> INT8 / GGUF Export)
                       │
                       ▼
      [Stage 5: Evaluation & Quality Gate]
  (Benchmarking against MRR, RAGAS, Gold SFT Sets)
                       │
                       ▼
    [Stage 6: Registry & Client App Deployment]
    (Updates VERSION_REGISTRY.json for API Serving)
```

---

## 4. Deep-Dive Audit: Gaps, Code Duplications & Structural Fragmentation

During our comprehensive code audit, we identified several critical gaps and areas of structural duplication that impact maintainability, deployment consistency, and developer efficiency.

---

### 4.1 Mirrored Code Duplication in `functions/`

> ⚠️ **CRITICAL ISSUE:** The `functions/` directory contains complete mirrored duplicates of `app/`, `mini/`, `factory/`, `configs/`, and `data/`.

* **Root Cause:** A copy-paste deployment approach for Firebase Cloud Functions.
* **Risk:** High probability of **code drift**. Edits made to `app/main.py` or `mini/models/` are not automatically synchronized with `functions/app/` or `functions/mini/`, leading to non-reproducible bugs in cloud deployments.
* **Solution:** Remove physical duplicates in `functions/` and replace them with a dynamic build/packaging script (e.g., using `setup.py`, Docker containers, or build step copying during deployment CI/CD).

---

### 4.2 Worker Fragmentation Across Three Directories

> ⚠️ **ISSUE:** Worker logic is currently split across three unlinked locations:

1. `mini/workers/`: 25 worker modules (`pretrain.py`, `sft.py`, `quality.py`, `synthetic_pro.py`, `standardize.py`, etc.).
2. `factory/workers/`: 14 wrapper worker scripts (`base_worker.py`, `training_worker.py`, `quality_worker.py`, etc.).
3. `app/workers/`: 4 application workers (`knowledge_worker.py`, `research_paper_parser.py`, `super_quality_worker.py`, `truth_crawler.py`).

* **Risk:** Duplicate logic for data quality audits, synthetic instruction generation, and knowledge scraping. Developers cannot easily identify the single source of truth for a worker capability.
* **Solution:** Consolidate all worker implementations into a single `factory/workers/` module with clean class abstractions.

---

### 4.3 UI Layer Fragmentation (Dual Streamlit + React)

> ⚠️ **ISSUE:** The UI layer contains four distinct entrypoints:

1. `ui/web/`: Production React + Vite + TypeScript web application.
2. `ui/dashboard.py`: Streamlit operator dashboard.
3. `app/ui_dashboard.py`: Backend Python data supplier for UI endpoints.
4. `factory/chat_ui_v3.py`: Streamlit factory test chat interface.

* **Risk:** Confusion regarding which UI is active in production, duplicated UI state management, and redundant maintenance overhead.
* **Solution:** Declare `ui/web/` as the single production client interface. Retain a single unified operator CLI/Streamlit script under `factory/ui/` for model developers.

---

### 4.4 Training Logic Split (`mini/models/` vs `factory/`)

> ⚠️ **ISSUE:** PyTorch training and fine-tuning loops exist independently in both `mini/models/pretrain.py` / `sft.py` and `factory/pretrain_18M_pro.py` / `sft_18M_pro.py`.

* **Risk:** Inconsistent hyperparameter handling, divergent loss logging, duplicate PyTorch boilerplate, and maintenance fragmentation.
* **Solution:** Standardize training logic into a unified **Model Build Factory Engine** inside `factory/core/`.

---

### 4.5 Server Entrypoint & API Router Scatter

> ⚠️ **ISSUE:** The project runs four separate server scripts across Python and Node.js:
* Python: `app/main.py` (FastAPI :8000), `factory/server.py` & `server_hardened.py` (FastAPI :8001).
* Node.js: `gateway/index.js` (Express :3000), `backend-node/index.js` (Express :5000).

* **Risk:** Complicated deployment setups, duplicated CORS and authentication configurations, and unnecessary port management overhead.
* **Solution:** Unify the API serving topology: Gateway (`:3000`) proxies to a consolidated FastAPI Application Server (`:8000`), with factory management endpoints integrated via clean FastAPI APIRouters (`/api/v1/factory/*`).

---

### 4.6 Evaluation & Benchmark Script Dispersal

> ⚠️ **ISSUE:** Evaluation scripts are scattered across `mini/eval/`, `eval/`, `factory/eval_*.py`, and `bulk_tester_master.py` at the root level.

* **Risk:** Lack of a single automated test-and-eval command, inconsistent metric reporting, and un-tracked evaluation artifacts.
* **Solution:** Move all evaluation harnesses, gold sets, and benchmark reporting tools into `factory/eval/`.

---

## 5. Proposed Refactoring Blueprint: Modular Model Build Pipeline

To eliminate fragmentation, establish clear module ownership, and create an end-to-end autonomous model building pipeline, we propose restructuring the factory layer into a unified **Factory Module Pattern**.

---

### 5.1 Refactored Factory Module Architecture

```
factory/
├── __init__.py
├── config.py                 # Factory pipeline configs & quality thresholds
├── pipeline.py               # Master Pipeline DAG Orchestrator
├── stage1_ingestion/         # Stage 1: Data Crawling & Multilingual Ingestion
│   ├── crawler.py            # ICAR, Agmarknet, Web crawlers
│   ├── parser.py             # PDF/HTML/Markdown document parser
│   └── taxonomy.py           # Crop entity & Marathi term normalizer
├── stage2_refiner/           # Stage 2: Super Data Quality Refiner Engine
│   ├── minhash.py            # Deduplication & similarity filter
│   ├── quality_gate.py       # Super quality config threshold filters
│   └── qa_synthesizer.py     # Synthetic instruction generator (Synthetic Pro)
├── stage3_corpus/            # Stage 3: Domain Tokenizer & Binary Corpus Prep
│   ├── tokenizer_trainer.py  # SentencePiece BPE trainer
│   └── pack_corpus.py        # Tokenized binary dataset packing & splitting
├── stage4_builder/           # Stage 4: Model Build & Fine-Tuning Factory
│   ├── model_factory.py      # PyTorch Model Factory (1M, 12M, 18M Pro)
│   ├── pretrainer.py         # Autonomous Pre-Trainer Engine
│   ├── sft_trainer.py        # Supervised Fine-Tuning Engine
│   └── quantizer.py          # FP16 -> INT8 / GGUF / ONNX export engine
├── stage5_eval/              # Stage 5: Evaluation & Release Quality Gate
│   ├── evaluator.py          # Benchmark evaluator (Accuracy, MRR, Faithfulness)
│   ├── gold_sets/            # Gold SFT & reasoning evaluation sets
│   └── release_gate.py       # Quality gatekeeper & VERSION_REGISTRY updater
└── stage6_deploy/            # Stage 6: Client Serving & API Integration
    ├── export.py             # Packaging checkpoints for app deployment
    └── service.py            # Serving interface connector for app/main.py
```

---

### 5.2 Stage 1: Multilingual Data Ingestion & Ingestion Pipeline

* **Responsibility:** Ingest structured (JSON, CSV), unstructured (PDFs, research papers), and live agricultural knowledge.
* **Key Tasks:**
  1. Crawl official agricultural advisory sources (ICAR, SAU, Agmarknet).
  2. Extract text and table metadata.
  3. Standardize regional crop names and dialect variations using `taxonomy.py` (e.g., mapping "कांदा", "Onion", "Allium cepa" to a single entity key).

---

### 5.3 Stage 2: Super Data Quality Refiner (Automated Quality Gate)

* **Responsibility:** Ensure zero junk, high semantic density, and flawless instruction quality.
* **Key Tasks:**
  1. **MinHash Deduplication:** Remove near-identical sentences or redundant crawler scrapes.
  2. **Quality Gate Filtering:** Apply `super_quality_config.json` filters (minimum token length, Marathi language ratio, agricultural keyword density, toxicity checks).
  3. **QA Synthesis (Synthetic Pro):** Convert factual raw texts into high-quality instruction-response pairs (`<thought>`, `<answer>`, `<citations>`).

---

### 5.4 Stage 3: Domain Tokenizer & Binary Corpus Pre-processing

* **Responsibility:** Prepare efficient tokenized representations optimized for Marathi & English agricultural vocabulary.
* **Key Tasks:**
  1. Train custom SentencePiece BPE tokenizer with balanced subword allocations for Marathi Devanagari script and English terms.
  2. Tokenize and pack raw text into contiguous binary token arrays (`.bin` / `.idx`) for high-throughput PyTorch streaming during pretraining.

---

### 5.5 Stage 4: Model Build & Fine-Tuning Engine (Model Factory Pattern)

* **Responsibility:** Construct, pretrain, fine-tune, and compress PyTorch LLM models using a unified Factory pattern.
* **Key Tasks:**
  1. **Model Factory:** Instantiate model architectures based on configuration (`config_v3_18M_pro.json`):
     ```python
     class ModelFactory:
         @staticmethod
         def build_model(config_path: str) -> nn.Module:
             # Instantiates Transformer / Llama architecture with RoPE & SwiGLU
             ...
     ```
  2. **Autonomous Pretraining:** Train base model on tokenized binary corpus with automatic VRAM monitoring (`gpu_manager.py`) and checkpointing.
  3. **Supervised Fine-Tuning (SFT):** Fine-tune base model on gold instruction datasets using masked loss on answer tokens.
  4. **Quantization & Export:** Convert trained FP32/FP16 weights into INT8, GGUF, or ONNX formats for edge/CPU client app deployment.

---

### 5.6 Stage 5: Evaluation & Quality Gatekeeper Module

* **Responsibility:** Validate model output quality prior to production release.
* **Key Tasks:**
  1. Benchmark model performance against gold evaluation sets across four dimensions:
     * **Agri Accuracy:** Correctness of crop treatment and fertilizer doses.
     * **Marathi Fluency:** Natural Devanagari phrasing without grammatical collapse.
     * **Reasoning Depth:** Chain-of-thought step quality.
     * **Hallucination Rate:** Absence of unverified chemical prescriptions.
  2. If benchmarks meet target thresholds, `release_gate.py` updates `mini/models/VERSION_REGISTRY.json` and tags the checkpoint for deployment.

---

### 5.7 Stage 6: Client App Packaging & Ready-to-Use Serving Layer

* **Responsibility:** Serve fine-tuned checkpoints directly to client applications.
* **Key Tasks:**
  1. Load the active checkpoint registered in `VERSION_REGISTRY.json` during `app/main.py` startup.
  2. Expose streaming inference endpoints for the React UI (`ui/web`) and API consumers.
  3. Integrate local model inference with the RAG Knowledge Layer for hybrid grounded generation.

---

## 6. Developer & AI Agent Operational Guide

### 6.1 Quick Navigation Summary

| Task | Primary Directory / File |
|---|---|
| **API Endpoints & Multi-Agent RAG** | `app/main.py`, `app/agents/`, `app/knowledge/` |
| **React Web Client UI** | `ui/web/` |
| **Express API Gateway** | `gateway/index.js` |
| **PyTorch Model Definitions** | `mini/models/model.py`, `mini/models/v3_18M_pro.py` |
| **Model Pretraining & SFT** | `factory/pretrain_18M_pro.py`, `factory/sft_18M_pro.py` |
| **Data Quality & Synthesis** | `factory/data_ops/`, `mini/workers/synthetic_pro.py` |
| **System Benchmarks & Tests** | `tests/`, `factory/eval_gold_sft.py` |
| **Platform Configs** | `configs/config_v3_18M_pro.json` |

---

### 6.2 Standard Execution Commands

```bash
# 1. Run full PyTest test suite
pytest -v

# 2. Start Python FastAPI Application Backend (Port 8000)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 3. Start Node.js API Gateway (Port 3000)
cd gateway && npm start

# 4. Start React Web Client UI (Dev Mode)
cd ui/web && npm run dev

# 5. Run Factory 18M Pro Pretraining Pipeline
python -m factory.pretrain_18M_pro

# 6. Run Factory 18M Pro Fine-Tuning (SFT)
python -m factory.sft_18M_pro

# 7. Run Model Quality Evaluation
python -m factory.eval_gold_sft
```

---

### 6.3 Guidelines for AI Coding Assistants & Contributors

1. **Single Source of Truth:** Do NOT edit files inside `functions/` directly. Always make changes to core files under `app/`, `mini/`, `factory/`, or `configs/`.
2. **Preserve Language Specifications:** Ensure all user-facing prompts and synthesizers retain native **Marathi (मराठी)** Devanagari support alongside English.
3. **Always Run Verification:** After modifying code, run `pytest -v` to ensure zero regressions across multi-agent routing, RAG retrieval, and predictive models.
4. **Follow the Modular Factory Pattern:** When extending model training or data processing, place reusable worker logic inside `factory/` using modular stage abstractions.
