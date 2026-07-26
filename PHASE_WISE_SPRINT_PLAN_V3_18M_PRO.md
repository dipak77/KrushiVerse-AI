# 🌾 KrushiVerseAI — Phase-wise & Sprint-wise Implementation Plan
## v3 18M Pro Premium — Super Data Quality Factory + Machine Health + Audit Watcher
### Strict Execution Rule: Complete one phase fully, test 100%, then proceed to next phase. No overlap.

> Target Configuration: `configs/config_v3_18M_pro.json` (12L GQA 8Q/4KV, 18.12M params, block 1024 ext 2048, RoPE 50000, FlashAttn2, torch_compile)
> Hardware Target: NVIDIA RTX 2050 4GB (Windows Safe Mode, VRAM budget <= 3.6GB)

---

## 📊 Master Phase Overview & Verification Gates

| Phase | Description | Sprints | Key Output / Deliverable | Quality / Health Gate |
|---|---|---|---|---|
| **Phase 0** | Foundation Audit & GAP Analysis | 0.1, 0.2 | `GAP_REPORT.json`, `truth_sources_whitelist_v3.json` | 12 gaps identified, 20+ whitelisted domains verified |
| **Phase 1** | Machine Health + Risk Manager + Watcher | 1.1, 1.2, 1.3 | `factory/health_monitor.py`, `risk_manager.py`, `audit_watcher.py` | VRAM < 3.6GB auto-throttle, live 3s dashboard |
| **Phase 2** | Super Data Quality Gate & Enhancer | 2.1, 2.2 | 8-Gate `data_quality_gate.py`, `super_quality_worker.py` | Gate PASS > 75%, 0 hallucinated dosages |
| **Phase 3** | Truth Crawl + PDF Parse + 30k QA | 3.1, 3.2, 3.3 | 150 PDFs, 5k chunks, `synth_pro_30k.jsonl` | 30k QA with `<think>` & `<answer>` + citations |
| **Phase 4** | Tokenizer & Corpus V3 18M Pro | 4.1, 4.2 | `vocab-8192-pro`, `data/lake_balanced_50MB` | Tokenizer coverage 0.9995, block size 1024 |
| **Phase 5** | Pretrain V3 (15,000 steps) | 5.1, 5.2 | `v0.7-pro-base/last.pt` | Loss 8.5 ➔ 3.2, 15k steps 100% complete |
| **Phase 6** | SFT 3-Stage (Instruct + RAG + Reason) | 6.1, 6.2, 6.3 | `v0.7-pro-18M/last.pt` | Chat + RAG grounding + Reasoning math PASS |
| **Phase 7** | Evaluation, Quantization & Deployment | 7.1, 7.2 | INT8/INT4 models, updated REST API & Chat | 28/30 PASS (93%+), Latency < 900ms |

---

## PHASE 0: Foundation Audit & GAP Analysis — 2 Days

**Goal:** Know exactly what is missing before building.

### Sprint 0.1 — Project Health Check (1 day)
- **Tasks:**
  - Read `PROJECT_GRAPH_INDEX.json` and `docs/reference/PROJECT_GRAPH_INDEX.md` directory maps.
  - Verify `factory/TASK_DAG.json` vs `factory/TASK_DAG.template.pro.json`.
  - Audit `data/lake/` file sizes and clean up zombie `.tmp` status files in `factory/` and `mini/models/checkpoints/`.
  - Audit `bulk_tester_master.py` benchmark gaps (Sesame flowering, Green Gram sowing, Black Gram, Mustard).
- **Deliverables:** `factory/state/health_baseline.json`, `factory/state/GAP_REPORT.json`
- **Tests:**
  - `pytest tests/test_mini_sprint0.py`
  - `python -m factory.monitor --dry-run`
- **Exit Criteria:** `GAP_REPORT.json` has 12 gaps cataloged, VRAM baseline estimated < 3.5GB.

### Sprint 0.2 — Whitelist & Truth Sources (1 day)
- **Tasks:**
  - Audit `data/truth_sources_whitelist.json` and create `data/truth_sources_whitelist_v3.json` adding ICAR e-krishipathshala, MPKV, DBSKKV, PDKV, VNMKV, TNAU, FAO /3, data.gov.in, Agmarknet.
  - Verify 100 free open-access agricultural PDFs/URLs.
  - Update `PROJECT_GRAPH_INDEX.json` dependency edges.
- **Deliverables:** `data/truth_sources_whitelist_v3.json` with 20+ domains, 100 URLs.
- **Tests:** `python app/workers/truth_crawler.py --test-whitelist` (95%+ URLs 200 OK).
- **Exit:** Whitelist validated, GAP_REPORT linked to whitelist URLs.

---

## PHASE 1: Machine Health Monitor + Risk Manager + Audit Watcher — 3 Days

**Goal:** Real-time metrics, system health telemetry, automatic OOM prevention on RTX 2050 4GB.

### Sprint 1.1 — Health Monitor (1 day)
- **File:** `factory/health_monitor.py` (upgrades `gpu_manager.py` + `state.py`).
- **Functionality:**
  - `pynvml` / `torch.cuda` VRAM tracking (used, total, %, temp, utilization).
  - `psutil` system RAM, CPU, and disk monitoring.
  - Periodic writer to `factory/state/health.json` every 5 sec.
- **Deliverables:** `factory/health_monitor.py`, `factory/state/health.json`, `factory/logs/health.log`.
- **Exit Criteria:** Health JSON updates dynamically every 5 sec without memory leak.

### Sprint 1.2 — Risk Manager (1 day)
- **File:** `factory/risk_manager.py` (NEW).
- **Functionality:**
  - Real-time OOM predictor formula: `est_vram = params*2 + batch*block*embd*4`.
  - Severity thresholds (LOW, MEDIUM, HIGH, CRITICAL) triggering `reduce_batch`, `pause`, or `rollback`.
  - Automatic quarantine of corrupt input files to `data/lake/quarantine/`.
  - Zombie process killer for stale pids without heartbeats.
- **Exit Criteria:** Auto-resolves 3 test risks without crash.

### Sprint 1.3 — Audit Watcher Real-Time Dashboard (1 day)
- **Files:** `factory/audit_watcher.py`, updated `factory/dashboard.py`, `ui/web/src/components/AuditDashboard.tsx`.
- **Functionality:**
  - Emits `factory/state/audit_progress.json` every 3 sec with total counts, task %, quality metrics, and risk status.
  - Live progress display on Streamlit/React dashboards.
- **Exit Criteria:** Real-time polling updates accurate percentage and counts.

---

## PHASE 2: Super Data Quality Gap Filler — 4 Days

**Goal:** Enforce 8 quality gates, automated metadata enrichment, and typo correction.

### Sprint 2.1 — Quality Checker 8 Gates (2 days)
- **File:** `app/agents/data_quality_gate.py` upgrade.
- **Gates:**
  1. Whitelist Gate (domain in verified list)
  2. Language Gate (FastText MR/EN, Marathi coverage >= 0.9995)
  3. Dose Gate (dosage numerical range validation, e.g., Urea 0-200 kg/acre)
  4. Unit Gate (`mini/taxonomy/units.py` per acre standard)
  5. Dedup Gate (MiniLM cosine similarity > 0.92 rejection)
  6. Taxonomy Gate (Crop & pest lookup in `domains.py` / `aliases.py`)
  7. Safety Gate (Mandatory PPE + label dose warnings)
  8. Citation Gate (Valid source URL + timestamp required)
- **Deliverables:** 8 gate evaluation functions, `factory/state/quality_report.json`.

### Sprint 2.2 — Enhancer + Corrector (2 days)
- **File:** `app/workers/super_quality_worker.py`.
- **Functionality:**
  - Enhances short documents (< 300 tokens) with agronomic practices (sowing, NPK calculations, disease remedies).
  - Corrects Marathi typos and infers missing agricultural units.
  - Logs modifications to `data/lake/processed/corrections_log.json`.

---

## PHASE 3: Truth Crawl + PDF Parse + 30k Synthetic Expansion — 5 Days

### Sprint 3.1 — Truth Crawler (2 days)
- **File:** `app/workers/truth_crawler.py`.
- Download open-access ICAR, TNAU, MPKV, and FAO PDFs covering target gap crops (Sesame, Green Gram, Black Gram, Mustard, Potato). Save to `data/lake/raw/`.

### Sprint 3.2 — PDF Parser (1 day)
- **File:** `app/workers/research_paper_parser.py`.
- Extract text and markdown tables using `PyMuPDF` into 512-token chunks with 64-token overlap.

### Sprint 3.3 — Synthetic QA Generator (2 days)
- **File:** `mini/workers/synthetic_pro.py`.
- Generate 30,000 instruction QA pairs using Multi-Agent delegation in `<think> reasoning </think><answer> solution with citation </answer>` format. Save to `data/lake/training/synth_pro_30k.jsonl`.

---

## PHASE 4: Tokenizer & Corpus V3 18M Pro — 2 Days

### Sprint 4.1 — Tokenizer V3 (1 day)
- Train Byte-Level BPE / Unigram tokenizer with vocabulary size 8,192 including special tokens `<think>`, `</think>`, `<answer>`, `</answer>`. Output to `mini/tokenizer/v3-8k-pro/`.

### Sprint 4.2 — Corpus Build (1 day)
- Assemble `data/lake_balanced_50MB` combining 50% processed domain literature and 50% synthetic QA, configured for block size 1,024.

---

## PHASE 5: Pretrain V3 15k Steps — 3 Days

### Sprint 5.1 — Pretrain Config & Dry Run (1 day)
- Configure `configs/config_v3_18M_pro.json` and `factory/TASK_DAG_V3_PRO.json`. Run dry-run verification to confirm VRAM <= 3.6GB.

### Sprint 5.2 — Real Pretrain Execution (2 days)
- Train for 15,000 steps with GQA (8 query / 4 KV heads), RoPE theta 50,000, FlashAttention-2, and torch.compile. Track loss reduction from 8.5 ➔ ~3.2. Save checkpoint to `mini/models/v0.7-pro-base/last.pt`.

---

## PHASE 6: SFT 3-Stage Alignment — 4 Days

- **Stage 1 (Instruct 3,000 steps):** Fine-tune assistant conversation capabilities.
- **Stage 2 (RAG 3,000 steps):** Ground response generation using top-2 context citations.
- **Stage 3 (Reasoning 3,000 steps):** Train CoT `<think>` reasoning for dosage math, multi-hop agronomy, and weather risk analysis.
- Output checkpoint: `mini/models/v0.7-pro-18M/last.pt`.

---

## PHASE 7: Evaluation, Quantization & Deployment — 2 Days

### Sprint 7.1 — Benchmark Evaluation (1 day)
- Run `bulk_tester_master.py` against `bulk_q061_q090.json`.
- Target metrics: Crop match > 98%, Intent match > 92%, Keyword hit > 75%, Latency < 900ms, Pass rate >= 93% (28/30).

### Sprint 7.2 — Quantization & Production Deploy (1 day)
- Export INT8 and INT4 quantized weights using `mini/models/quantize.py`.
- Wire `mini/api/backend_bulk_api.py`, `app/llm/mini_bridge.py`, and `app/main.py` for live production chat and RAG routing.
