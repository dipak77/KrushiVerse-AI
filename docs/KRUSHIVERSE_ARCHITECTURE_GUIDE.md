# KrushiVerse-AI (`AI Krushi Mitra`) — Architect-Level System & Engineering Guide

> [!NOTE]
> This document describes the verified production architecture, frameworks, libraries, build pipelines, security boundaries, and AI/Vision subsystems of **KrushiVerse-AI** (`AI Krushi Mitra` / DipTech AI), derived directly from the repository source code.

---

## 1. Executive Architecture Overview

**KrushiVerse-AI** is a multi-surface, security-hardened agricultural AI platform built for Indian farmers (Marathi, Hindi, English). It pairs two React 18 frontend web applications on **Firebase Hosting** with a **Node.js Express security & routing gateway** (`krushi-api-node` on Google Cloud Run, `asia-south1`), a **Python FastAPI inference & multi-agent runtime** (`serve/infer` and `products/farmer`), a custom **18.12M-parameter Edge Small Language Model** (`kv-agri-18m`), and a **Hybrid Crop Vision V2** diagnostic stack.

![KrushiVerse-AI Full-Stack Production System Architecture](C:/Users/haran/.gemini/antigravity/brain/058ef273-75d6-4aec-9dfe-5e03f3453672/krushiverse_architecture_diagram_1797131503780.jpg)

### High-Level Request & Component Topology

```mermaid
flowchart TB
  subgraph Clients["Tier 1 — Client Surfaces (Firebase Hosting)"]
    MKT["Marketing Website\nproducts/marketing (aikrushimitra.in)\nReact 18 + Vite + Tailwind CSS"]
    CHATUI["AI Chat & Diagnosis Portal\nproducts/chat/web (chat.aikrushimitra.in)\nReact 18 + Vite + TanStack Virtual + Firebase Auth"]
  end

  subgraph Gateway["Tier 2 — Security & API Gateway (Cloud Run: asia-south1)"]
    NODE["krushi-api-node v2.0.0\nproducts/chat/index.js (Express 4.21)"]
    SEC["Security Stack\nHelmet · CORS · Firebase Admin\nRate Limit · Injection Filter"]
    CACHE["Fast-Path LRU Cache\n+ Pure-Node PNG Vision Engine\n+ Circuit Breaker Proxy"]
    NODE --> SEC --> CACHE
  end

  subgraph Python["Tier 3 — AI Inference & Multi-Agent Runtime (FastAPI)"]
    INFER["serve/infer/app.py\nProduction Cloud Inference Lane"]
    FARMER["products/farmer/main.py\nFull Agentic + RAG + Predictive Lane"]
    SLM["kv-agri-18m (18.12M Edge SLM)\nPyTorch 2.2 CPU + SentencePiece"]
    VISION["Hybrid Vision V2\ncore/vision/v2/v2_pipeline.py"]
    GRAPH["LangGraph Orchestrator\n+ Hybrid RAG (BM25 + GraphRAG)"]
    INFER --> SLM
    FARMER --> GRAPH
    FARMER --> VISION
  end

  subgraph DataObs["Tier 4 — Feeds, Storage & Observability"]
    GCS["Google Cloud Storage\nModel Checkpoints (gs://aikrushimitrav1-krushi-models)"]
    FEEDS["Live Feeds\nOpen-Meteo Weather · Agmarknet APMC"]
    OBS["Langfuse Cloud Tracing\n(Node SDK 3.36 / Python SDK 4.15)"]
  end

  MKT -->|"CTA / Deep Link"| CHATUI
  CHATUI -->|"/api/* · /health · /ready"| NODE
  CACHE -->|"X-Internal-Key Proxy"| INFER
  CACHE -->|"Agent / RAG / Vision Proxy"| FARMER
  INFER -.-> GCS
  FARMER -.-> FEEDS
  NODE -.-> OBS
  FARMER -.-> OBS
```

---

## 2. Applications & Subsystems Inventory

| Application / Module | Location | Runtime / Framework | Primary Responsibility | Deployment Target |
| :--- | :--- | :--- | :--- | :--- |
| **Marketing Website** | [products/marketing](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/marketing) | React 18, TypeScript, Vite 5, Tailwind CSS 3 | Public product landing (`aikrushimitra.in`), trilingual i18n (`mr`/`hi`/`en`), Vision V2 demo playground, ROI & blog/releases pages. | Firebase Hosting (`hosting:www` → `deploy/firebase/public`) |
| **AI Chat Web App** | [products/chat/web](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/chat/web) | React 18, TypeScript, Vite 5, Tailwind CSS 3, Firebase SDK 13, `@tanstack/react-virtual`, DOMPurify | Authenticated & guest farmer chat portal (`chat.aikrushimitra.in`), plant photo scan, live weather cards & SVG charts, voice mode, multi-theme UI (Milk Bright White + Forest-Green sidebar, Dark, Emerald, OLED, Dim), Admin Observability & QA modal. | Firebase Hosting (`hosting:chat` → `deploy/firebase/public-chat`) |
| **Node.js API Gateway** | [products/chat](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/chat) | Node.js >=20, Express 4.21, Firebase Admin 12, Helmet 7, `lru-cache` 10, `express-rate-limit` 7 | Public `/api/*` security gateway, Firebase Auth/App Check verification, prompt-injection & P0 guards, intent routing, free-tier quota enforcement, Pure-Node PNG Vision Scanner, LRU response cache, circuit-breaker proxy to Python, Langfuse tracing. | Google Cloud Run (`krushi-api-node`, `asia-south1`) |
| **Cloud Inference Service** | [serve/infer](file:///c:/Users/haran/source/repos/KrushiVerse-AI/serve/infer) | Python 3.12, FastAPI 0.110, Uvicorn 0.29, PyTorch 2.2 CPU, SentencePiece | Lean, isolated inference service (`kv-agri-18m@3.0.0`) loading SFT checkpoints from GCS with internal-key HMAC/secret enforcement, TTLCache, and input sanitization. | Cloud Run / Internal Python Service |
| **Farmer Agentic Backend** | [products/farmer](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/farmer) | Python 3.12, FastAPI 0.110, LangGraph 1.2, LangChain, `rank-bm25`, OpenCV, Pillow | Full multi-agent planner, Hybrid RAG (dense embeddings + BM25 + GraphRAG), live weather/market/satellite/IoT feeds, predictive yield/irrigation/pest models, Vision V2 + OCR. | Internal Python Backend |
| **Core Vision & AI Libraries** | [core](file:///c:/Users/haran/source/repos/KrushiVerse-AI/core) | PyTorch, Torchvision (MobileNetV3), OpenCV Headless, ONNX | Shared reusable AI engines: `core/vision` (Hybrid Detector, Grad-CAM++, Lesion Segmentation, TTA, V2 Confidence Router), `core/agents`, `core/inference`, `core/kg`, `core/observability`, `core/tokenizer`. | Imported by `serve/infer` & `products/farmer` |
| **18.12M Edge SLM** | [mini](file:///c:/Users/haran/source/repos/KrushiVerse-AI/mini) | PyTorch 2.2, SentencePiece | Compact vernacular agricultural Small Language Model training, pretraining, corpus, orchestrator, and release tooling. | Checkpoints exported to GCS & `factory/` |
| **Data & Model Factory** | [products/data](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/data), [products/factory](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/factory) | Python 3.12, Pandas 2.2, FastParquet | Offline data lake ingestion, Parquet dataset validation, SFT gold dataset synthesis, checkpoint lineage, and holdout evaluation. | Offline / CI Pipeline |
| **Internal QA & Monitor Apps** | [apps](file:///c:/Users/haran/source/repos/KrushiVerse-AI/apps) | Python / Pytest suites | `farmer_client_app`, `pipeline_monitor_app`, and `qa_eval_app` for automated evaluation and pipeline telemetry. | Internal / CI |

---

## 3. Complete Technology Stack & Dependencies

### 3.1 Frontend Stack (`products/marketing` & `products/chat/web`)

| Category | Library / Tool | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **UI Framework** | `react`, `react-dom` | `^18.3.1` | Component-driven SPA rendering |
| **Language** | `typescript` | `^5.6.3` | Strict static typing (`tsc --noEmit` gate) |
| **Bundler** | `vite`, `@vitejs/plugin-react` | `^5.4.11` / `^4.3.3` | Fast HMR dev server & hashed production bundles |
| **Styling** | `tailwindcss`, `postcss`, `autoprefixer` | `^3.4.15` | Utility-first styling + custom CSS variable theming (`--theme-*`, `--kv-*`, `--weather-*`) |
| **Class Utilities** | `clsx`, `tailwind-merge` | `^2.1.1` / `^2.5.4` | Safe conditional class composition (`cn()`) |
| **List Virtualization** | `@tanstack/react-virtual` *(chat/web)* | `^3.14.10` | Smooth virtualized message rendering for long sessions |
| **XSS Sanitization** | `dompurify` *(chat/web)* | `^3.4.16` | Sanitizes formatted markdown/HTML inside AI responses & weather cards |
| **Auth & Client SDK** | `firebase` *(chat/web)* | `^13.5.0` | Firebase Authentication & client integration |
| **Testing** | `vitest`, `playwright` *(chat/web)* | `^4.1.11` / `^1.62.1` | Unit/component tests (50 Vitest cases) & E2E browser automation |

### 3.2 Node.js Gateway Stack (`products/chat`)

| Category | Library / Tool | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime** | Node.js | `>=20.0.0` (CI uses Node 22) | Event-driven API gateway |
| **Web Server** | `express` | `^4.21.0` | HTTP routing, JSON body parsing, proxy orchestration |
| **Security & Auth** | `helmet`, `cors`, `firebase-admin`, `express-rate-limit` | `^7.1.0`, `^2.8.5`, `^12.6.0`, `^7.4.1` | Security headers, origin allowlisting, Firebase ID token verification, hybrid rate limiting |
| **Caching** | `lru-cache` | `^10.4.3` | Low-latency response caching keyed by query, language, city, `image_hash`, and `uid_hash` |
| **Sanitization** | `dompurify`, `jsdom` | `^3.1.7`, `^25.0.1` | Server-side HTML sanitization |
| **Observability** | `langfuse` | `^3.36.0` | Cloud LLM/agent tracing with PII scrubbing (`scrubTraceText`, `maskEmailForLogs`) |
| **IDs & Build** | `uuid`, `esbuild` | `^10.0.0`, `^0.25.0` | Request correlation IDs & bundling |

### 3.3 Python AI, Vision & Agent Stack (`requirements.txt` & `serve/infer/requirements.txt`)

| Category | Library / Tool | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **API Framework** | `fastapi`, `uvicorn[standard]`, `pydantic`, `python-multipart` | `0.110.2`, `0.29.0`, `>=2.7.4,<3.0.0`, `0.0.9` | High-throughput ASGI endpoints, strict request validation, file upload handling |
| **Deep Learning / SLM** | `torch` (CPU), `torchvision` (CPU), `sentencepiece`, `numpy` | `2.2.0+cpu`, `0.17.0+cpu`, `0.2.0`, `1.26.4` | `kv-agri-18m` inference, MobileNetV3 CNN backbone, BPE tokenization |
| **Computer Vision** | `opencv-python-headless`, `Pillow` | `4.9.0.80`, `10.4.0` | Lesion segmentation, spectral/color feature extraction, Grad-CAM++ overlays, image guards |
| **Agent Orchestration** | `langgraph`, `langgraph-checkpoint-sqlite`, `langchain` | `>=1.2,<1.3`, `>=2.0.0`, `>=1.4.0` | Stateful multi-agent workflows & checkpointing |
| **Search & Retrieval** | `rank-bm25`, `duckduckgo-search`, `httpx` | `0.2.2`, `>=6.0.0`, `0.27.0` | Hybrid lexical+semantic RAG & live web grounding |
| **Cloud & Data** | `firebase-admin`, `google-cloud-storage`, `pandas`, `fastparquet` | `6.5.0`, `>=2.14.0`, `2.2.3`, `2024.11.0` | GCS model checkpoint retrieval & offline Parquet data lake processing |
| **Observability** | `langfuse` | `4.15.2` | Python SDK v4 tracing (offline-safe no-op when keys are absent) |

---

## 4. Deep Dive: Core Subsystems

### 4.1 Hybrid Crop Vision V2 & Image Upload Pipeline

![Hybrid Vision V2 & Multi-Agent Diagnostic Pipeline](C:/Users/haran/.gemini/antigravity/brain/058ef273-75d6-4aec-9dfe-5e03f3453672/hybrid_vision_v2_pipeline_diagram_1797131500688.jpg)

Image uploads pass through a two-tier defense-and-diagnosis pipeline before any chemical prescription is emitted:

1. **Gateway Validation & Pure-Node Pre-Scan** ([products/chat/lib/node_png_scanner.js](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/chat/lib/node_png_scanner.js), [vision_engine.js](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/chat/lib/vision_engine.js)):
   - `parseAndValidateImageBase64` validates image payloads, computes a deterministic SHA-256 `image_hash` (preventing cross-image cache poisoning), and enforces size/mime limits.
   - The Pure-Node PNG scanner measures greenness and actual lesion/necrosis pixel percentages directly in Node.js to reject non-plant photos (e.g., blank walls) **before** crop fallback or expensive model escalation.
2. **Multi-Branch Hybrid Specialist Stack** ([core/vision/v2/v2_pipeline.py](file:///c:/Users/haran/source/repos/KrushiVerse-AI/core/vision/v2/v2_pipeline.py), [core/vision/hybrid_detector.py](file:///c:/Users/haran/source/repos/KrushiVerse-AI/core/vision/hybrid_detector.py)):
   - Combines `DeepCNNBranch` (`mobilenet_v3_small` with graceful fallback), `handcrafted_features.py`, `spectral_scanner.py`, `lesion_segmentation.py`, `organ_detector.py`, `tta_augmentor.py` (Test-Time Augmentation), and `grad_cam.py` for explainable visual overlays.
   - `LRUDiagnosticCache` (256 entries, 3600s TTL) caches results by SHA-256 `image_hash`.
3. **Calibrated Confidence Router** (`ConfidenceVLMRouter`):
   - Predictions `>= 0.85` confidence resolve on the **Specialist Fast Path** (~20ms, zero external VLM cost) grounded to **ICAR-CIBRC** IPM protocols.
   - Ambiguous or low-confidence scans (`< 0.85`) escalate to `VLMEscalator` (multimodal VLM) or return `needs_more_photos` / `not_covered` honestly without hallucinating chemical dosages.

### 4.2 Chat Request Lifecycle (End-to-End Sequence)

```mermaid
sequenceDiagram
  autonumber
  participant U as Farmer (chat.aikrushimitra.in)
  participant GW as Node Gateway (krushi-api-node)
  participant SEC as Auth, Rate-Limit & Guards
  participant PY as Python Runtime (serve/infer or farmer)
  participant LF as Langfuse Cloud

  U->>GW: POST /api/chat (query, language, city, optional image)
  GW->>SEC: Verify Firebase Token / Free-Tier Quota + Injection Filter
  alt Blocked or Rate Limited
    SEC-->>U: 400 / 401 / 429 Structured Error
  else Validated Request
    GW->>GW: Intent Router + LRU Cache Lookup (query + lang + city + image_hash + uid_hash)
    alt Cache Hit
      GW-->>U: Instant Cached Structured Response
    else Cache Miss
      GW->>PY: Proxy via Circuit Breaker (X-Internal-Key)
      PY->>PY: LangGraph / Hybrid RAG / Vision V2 / Live Feeds
      PY-->>GW: Grounded JSON Response (premium modules, safety notice, sources)
      GW->>GW: DOMPurify Sanitize + Cache Store
      GW-)LF: Async PII-Scrubbed Trace (masked email, redacted phone/Aadhaar)
      GW-->>U: 200 OK JSON Response
    end
  end
```

### 4.3 Security & Compliance Architecture

- **Edge Security Headers** ([firebase.json](file:///c:/Users/haran/source/repos/KrushiVerse-AI/firebase.json)): Strict `Content-Security-Policy` (`script-src-attr 'none'`, `object-src 'none'`, `frame-ancestors 'none'`), `Strict-Transport-Security` (`max-age=31536000; includeSubDomains`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `no-store, private` on `/api/**`.
- **Gateway Defense-in-Depth** ([products/chat/index.js](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/chat/index.js)): `helmet`, `cors`, Firebase Admin JWT verification, `express-rate-limit`, prompt-injection filtering, and PII scrubbing (`scrubTraceText` + `maskEmailForLogs`) before Langfuse ingestion.
- **Internal Service Isolation** ([serve/infer/app.py](file:///c:/Users/haran/source/repos/KrushiVerse-AI/serve/infer/app.py)): Production mode refuses to boot if `INTERNAL_KEY` is unset or starts with `"changeme"`, enforcing authenticated internal-only communication from the Node gateway.

### 4.4 Live Agmarknet & `data.gov.in` APMC Mandi Pricing Architecture

Market queries (`market_price` intent across `mr`, `hi`, and `en`) execute a deterministic, CAPTCHA-free fallback chain in both Node.js ([products/chat/lib/agmarknet_live.js](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/chat/lib/agmarknet_live.js)) and Python ([products/farmer/live_feeds/market_feed.py](file:///c:/Users/haran/source/repos/KrushiVerse-AI/products/farmer/live_feeds/market_feed.py)):
1. **Primary (`data.gov.in` Official REST API)**: Queries resource `9ef84268-d588-465a-a308-a864a43d0070` when `DATA_GOV_IN_API_KEY` is configured.
2. **Secondary (CAPTCHA-Free Daily Agmarknet Feed)**: Fetches daily APMC arrival & min/modal/max prices for 15 mapped Maharashtra commodities (`cotton`, `soybean`, `onion`, `wheat`, `pomegranate`, `tomato`, `gram`, `green-chilli`, etc.) with 30-minute in-memory TTL caching and district filtering.
3. **Gateway Endpoint**: Exposed via `GET /api/live/market` on `krushi-api-node` and formatted trilingually in `buildMarketResponse()`.

---

## 5. Build, Test & CI/CD Pipeline

### 5.1 Automated GitHub Actions CI ([.github/workflows/ci.yml](file:///c:/Users/haran/source/repos/KrushiVerse-AI/.github/workflows/ci.yml))

1. **`python-tests` (Python 3.12 on Ubuntu)**:
   - Installs `requirements.txt`, runs `python -m compileall -q products/farmer core deploy/firebase/functions`.
   - Executes checkpoint-independent `pytest` suites across `tests/app1_client`, `tests/app2_eval`, `tests/app3_pipeline_monitor`, `tests/serve`, `tests/agents`, `tests/gateway`, `tests/vision`, and `tests/module1_factory`.
2. **`node-chat-gateway` (Node.js 22)**:
   - Runs `products/chat` (`npm test` + `check-assets.js` validating 48 assets, 164 offline Node tests, and `test:live-market` real-API suite) and `deploy/gateway` security tests.
3. **`web-ui` (Node.js 22)**:
   - Runs TypeScript checks (`tsc --noEmit`), Vitest (`products/chat/web`: 7 files / 50 tests), and Vite production builds for both `products/marketing` and `products/chat/web`.

### 5.2 Production Build & Deployment Flow

```mermaid
flowchart LR
  SRC1["products/marketing\n(Vite Build)"] -->|"outputs to"| PUB1["deploy/firebase/public"]
  SRC2["products/chat/web\n(Vite Build)"] -->|"outputs to"| PUB2["deploy/firebase/public-chat"]
  PUB1 -->|"firebase deploy --only hosting:www"| HOST1["aikrushimitra.in\n(aikrushimitrav1.web.app)"]
  PUB2 -->|"firebase deploy --only hosting:chat"| HOST2["chat.aikrushimitra.in\n(aikrushimitra-chat.web.app)"]
  HOST2 -->|"/api/** rewrite"| CR["Cloud Run: krushi-api-node\n(asia-south1)"]
```

---

## 6. Design System Summary

Both user-facing web applications implement a unified **Hybrid Deep Botanical Forest-Green + Luminous Milk-White** design system:
- **Marketing (`products/marketing`)**: Deep Forest-Green single-row header and golden-hour hero backdrop (`#041A0E` → `#0B3B21`), lime-emerald primary CTAs (`#A3E635` → `#4ADE80`), white floating Trust Metrics ribbon, Milk Bright White (`#FAFBF8` / `#FFFFFF`) solution bento grids with pastel icon wells, dedicated **Research & Docs** (`/research`) architecture portal, and deep forest footer.
- **Chat Web App (`products/chat/web`)**: Dual-tone default Light theme pairing a Deep Forest-Green sidebar (`#062113` → `#0A3720`) with a Luminous Milk-White (`#FAFBF8` / `#FFFFFF`) workspace, daylight sky-blue Weather cards (`--weather-*`), color-coded diagnostic module headers, warm amber safety notices, and secondary Dark/Emerald/OLED/Dim themes.
