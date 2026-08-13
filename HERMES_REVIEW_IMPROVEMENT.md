# 🔍 Hermes In-Depth Review — KrushiVerse-AI (and Improvement Plan)

**Reviewer:** Hermes Agent | **Date:** 2026-08-13 | **Scope:** Full repo at `C:\Users\haran\source\repos\KrushiVerse-AI`
**Method:** Static read of source, configs, corpus, checkpoints, docs + environment inspection. No code was executed (no GPU run). Every finding below is cited to a file/line that I actually read.

---

## 0. TL;DR — What is REAL vs what is FAKE / STUB / OVERSOLD

| Claim in README / ARCHITECTURE | Reality (verified) | Verdict |
|---|---|---|
| "Dense embeddings + Qdrant", semantic vector RAG | `sentence-transformers` not installed; `OPENAI_API_KEY` unset → `embeddings.py:_hash_embed` feature-hashing is the **live default**. Hash vectors are near-orthogonal, so cosine ≈ lexical overlap. Qdrant unused (`QDRANT_URL` unset). | ⚠️ Partly fake — "dense semantic" is a hash trick by default |
| "18M Pro Mini LLM synthesizer" (neural) | Real 195 MB SFT checkpoint exists (`factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`), real arch (`core/models/v3_18M_pro.py`: RoPE+GQA+SwiGLU+RMSNorm+QK-norm), runs on torch 2.6 cu124 (GPU). | ✅ REAL (model is genuinely trained) |
| Neural answer quality | ~1000+ lines of hard-coded regex-anchored fact cards (`core/inference/standalone_generator.py:anchor_critical_agri_facts`, ~L124–L500) **override** the neural output for ~20 fixed (crop, query) patterns. For those, the answer is a hand-written template, not the model. | ⚠️ "Neural" is backstopped by a hidden lookup table |
| "Vision AI leaf disease classifier (GPT-4o / Qwen-VL architecture)" | `apps/.../vision/disease_classifier.py:26` — **image bytes unused**; it is a KB keyword matcher (`MODEL_LABEL="KB keyword matcher (not neural CV)"`). Honestly labeled in code. | ❌ Oversold in ARCHITECTURE.md; honest in code |
| "Web RAG" live retrieval | `web_search.py:_offline_web_stubs` (L148–L200) returns **hard-coded ICAR snippets** with fake URLs (`icar.org.in`) when network/search fails, labeled as retrieved web sources. | ⚠️ Offline fallback masquerades as live web RAG |
| Predictive AI engines (yield/pest/irrigation) | Heuristic arithmetic (`predictive/yield_model.py`). `yield_model.py:48` returns `yield_confidence_score: 0.88` **unconditionally** for every crop. | ⚠️ "AI" = formulas; confidence is fabricated |
| "100% test pass / 30/30 integration" | `API_INTEGRATION_TEST_REPORT.md` is a self-authored markdown; `/api/knowledge/stats` returned `total_documents: 0` (L26) and eval app reports `model_version: v0.4` (legacy). | ⚠️ Reports not reproducible proof |
| "10.2 / v3 18M Pro production" | `CHAT_PROOF_RESULTS_v3.md` shows `Checkpoint: None`, `Grounding Verified: False` while labeling output "neural". | ⚠️ Proof doc inconsistent with live config |
| Weather never invented by model | `core/inference/product_router.py:260` routes weather to live Open-Meteo only, never neural. | ✅ REAL & correct (good safety design) |
| Antibiotic restricted to bacterial disease | `data/knowledge_quality_report.md` encodes Streptocycline→bacterial-only rule. | ✅ Good agronomy governance |

**Bottom line:** The *model* is real and the *safety routing* is genuinely good. But the "semantic RAG", the "neural answer quality", the "vision classifier", and the "web RAG" are substantially overstated by the docs, and key intelligence is delivered by hard-coded templates/stubs rather than learned behavior.

---

## 1. Critical Bugs & Gaps (P0)

### 1.1 Embeddings are a hash trick, not semantic — RAG quality is low by default
- `apps/farmer_client_app/knowledge/embeddings.py:32-44` resolves backend `auto` → tries `sentence_transformers` (NOT installed, confirmed by `venv/Lib/site-packages` grep) → tries OpenAI key (unset) → falls to `"hash"`.
- `embeddings.py:95-124` `_hash_embed` = md5 feature-hash + char-trigram hashing. These vectors are essentially random directions; **cosine similarity ≈ token Jaccard**, so "dense + RRF rerank" collapses to BM25-with-extra-steps.
- `requirements.txt` does **not** list `sentence-transformers`, `qdrant-client`, `openai`, `fasttext`. So a fresh `pip install -r requirements.txt` cannot produce real embeddings and cannot even import `qdrant_store.py`/`embeddings.py` if OpenAI path is taken.
- **Fix:** Add `sentence-transformers` + `qdrant-client` to `requirements.txt`; default `EMBEDDING_BACKEND` to `minilm` with a startup assertion that fails loud if no real backend is available; or document explicitly that default mode is lexical-only.

### 1.2 Model checkpoints are git-ignored & not portable → "production" is unreproducible
- `.gitignore:20` excludes `*.pt`. The 195 MB SFT checkpoint (`factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`) exists only because training ran on this machine.
- `factory/registry/__init__.py:88-93` points `production` sft stage at that git-ignored path. A clean `git clone` + `run.sh` yields `resolve_checkpoint()["checkpoint"]=None` → `StandaloneModelGenerator(None)` → first request silently falls back to template synthesis (see `mini_bridge.py:202`).
- **Fix:** Publish a released model artifact (GGUF/quantized) to a versioned release path that is NOT git-ignored (or fetched at boot via a manifest), and have the registry fall back to a clearly-labeled "no-model" mode instead of template masquerade.

### 1.3 "Neural" answers are backfilled by a 1000-line hard-coded fact table
- `core/inference/standalone_generator.py:anchor_critical_agri_facts` (≈ L124–L500) contains ~20 hand-written Marathi fact cards (tomato 60×45, chilli 15–20 traps, cotton drip 2–3h, market "do not invent ₹", etc.). If the neural output misses any token, the function **replaces** the answer with the template.
- This means eval "passes" for those queries measure the lookup table, not the model. It also means the same strings are injected at inference, inflating perceived quality.
- **Fix:** Move these to a transparent **retrieval/guideline KB** (served with citations) rather than a silent post-generation override; report `source="guideline_override"` in `meta` so quality is measurable.

### 1.4 Offline web "stubs" presented as retrieved sources
- `web_search.py:148-200` returns curated snippets with real-looking but generic URLs (`https://icar.org.in`, `agmarknet.gov.in`) when offline. `advanced_rag` can surface these as web citations.
- **Fix:** Tag offline results `provider="offline_catalog"` and strip/flag them in citation UI; never render as a fetched live source. (The code already sets `provider:"offline_catalog"` — ensure downstream citation rendering distinguishes it from a real fetch.)

---

## 2. Data Corpus Quality (the headline risk)

### 2.1 Pretraining corpus is templated, not real ICAR text
- `data/lake/gold/pretrain_corpus.txt`: **706,097 lines, ~278 MB**. First 40 lines show a repeating pattern: `<crop para> + identical "**बियाणे / प्रमाण:** … **खत (माती चाचणी आधारित):** … **कीड-रोग (IPM):** … **सिंचन:** … **सुरक्षा:** …"` block appended to **every** line.
- `grep -c "बियाणे / प्रमाण" = 161,740` lines (~22.9%) carry the same fertilizer/safety tail verbatim.
- Each crop is rendered as ~10 near-duplicate `Q: … A: <same para + same tail>` pairs. This is **synthetic augmentation by string repetition**, not diverse language modeling data.

### 2.2 Provenance / truth claim is unverified
- Lines assert `Source: ICAR-CICR open advisory` but the text is machine-generated summary, not scraped ICAR content. There is **no URL, no fetch log, no license field** on corpus lines.
- The "Truth Source Whitelist" (`data_quality_gate.py:gate1_whitelist`) validates *domains of incoming docs*, but the pretraining corpus was built outside that gate (the gate is for new ingested docs, not the existing 278 MB corpus). So the corpus claims ICAR provenance it cannot prove.

### 2.3 What was missed while pretraining (coverage gaps)
From `super_quality_report.json` and `data/*`:
- **Fertilizer category = 0** documents (`super_quality_report.json:"Fertilizer": 0`). Fertilizer recommendation is a top farmer need, yet no structured fertilizer corpus beyond the repeated tail.
- **Market category = 22** (static `market_prices.json`), and the corpus explicitly avoids storing live mandi rates (`anchor_critical_agri_facts` market block tells the model "do not invent ₹"). So **market price intelligence is absent from the model corpus** — correct for safety, but it means the model can never answer price questions from knowledge; only the live API can.
- **Soil = 6, Irrigation = 8, Climate = 6** — thin. Soil health card reasoning is barely represented.
- **Per-crop dosage facts** live only in the hard-coded `anchor_critical_agri_facts` table and in `crops_and_diseases.json`, not distributed across a diverse corpus. The model likely memorizes the repeated tail instead of learning dose math.
- **Hindi** is listed as a target language (ARCHITECTURE §product targets) but the corpus is overwhelmingly Marathi+English; Hindi coverage is unverified.
- **No negative/safety counter-examples** in pretraining (e.g., "doubling dose is dangerous") beyond the appended PPE tail — safety is enforced at inference/routing, not trained in.

### 2.4 Deduplication claim is questionable
- `super_quality_report.json:"dedup_threshold": 0.92` and `knowledge_quality_report.md` claim dedup, yet 161k lines share an identical tail. Either dedup ran on paragraphs before tail-append, or the threshold is ineffective against template-append duplication. **The effective unique-information density of the corpus is far below 278 MB.**

**Recommended corpus rework:**
1. Strip the duplicated fertilizer/safety tail from pretraining lines; keep it as a **separate safety-guardrail module** applied at generation time (with citations).
2. Add real, fetched ICAR/SAU PoP PDF text (with URLs + license) via a proper ingestion pipeline (Docling/Unstructured) — provenance per chunk.
3. Build a **diverse** SFT set: paraphrase variants, real farmer Q&A from field surveys, multidoc reasoning — not template clones.
4. Add a dedicated **fertilizer & soil** corpus (currently ~0 and ~6).
5. Add explicit safety contrastive examples ("never double dose", "antibiotic ≠ viral") into pretraining/SFT.

---

## 3. Architecture Issues

### 3.1 Severe documentation/structure drift
- README.md, ARCHITECTURE.md, PROJECT_OVERVIEW.md describe `app/`, `mini/models/`, `gateway/`, `backend-node/`, `deploy/firebase/functions` as the layout.
- **Actual** code lives in `apps/farmer_client_app/` (the "app"), `core/` (models/tokenizer/lake/workers/inference), `factory/` (training). `mini/` is **empty** (`ls mini` → only `__init__.py`). `gateway/` and `backend-node/` **do not exist** at top level (only `apps/krushiverse_chat_app` Node app + `deploy/firebase/functions`).
- Impact: any AI agent or new engineer following the docs will look in the wrong directories. PROJECT_OVERVIEW even describes a 7-dir "flagship" layout that contradicts the real tree.

### 3.2 Code duplication / fragmentation
- **4 `registry.py`**: `apps/.../knowledge/tools/registry.py`, `core/lake/registry.py`, `core/workers/registry.py`, `factory/registry/`.
- **Multiple `planner.py`**: `apps/.../agents/planner.py` and `factory/planner.py`.
- **Workers split across 3 dirs**: `apps/.../workers/`, `factory/workers/`, `core/workers/` (docs §4.2 acknowledge this).
- **Two UI stacks**: Streamlit (`apps/.../ui/streamlit/dashboard.py` + `ui_dashboard.py`) and React (`apps/krushiverse_chat_app/web`, `ui/web`). PROJECT_OVERVIEW §4.3 flags it; still unresolved.
- **Two model frameworks**: legacy `core/models/` (v0.3–v0.6, v2-12M) and `factory/` (v3). Old lines carry forward (`FROZEN_LEGACY.md`) but still importable.

### 3.3 Nested committed venv (repo hygiene)
- `deploy/firebase/functions/venv/Lib/site-packages` is present on disk (full Python env). `.gitignore` ignores top-level `venv/` but **not** `deploy/firebase/functions/venv`. This bloats the repo and risks committing 1 GB+ of dependencies.
- **Fix:** add `deploy/**/venv/` and `**/node_modules/` patterns; verify with `git check-ignore`.

### 3.4 Config inconsistency
- `.env.example:5` `ENABLE_TOOL_RAG=true` but `config.py:47` default `ENABLE_TOOL_RAG=false`.
- `requirements.txt` pins `torch==2.2.0+cpu` while the working env is `torch 2.6.0+cu124` and config requests `use_flash_attn: true` (`config_v3_18M_pro.json`). `flash-attn` is **not** in `requirements.txt` or the site-packages grep → fresh install from requirements.txt would (a) install CPU torch, (b) likely fail to import flash-attn. The requirements file is stale vs the real GPU env.
- `EMBEDDING_DIM=384` is fixed; switching to OpenAI `text-embedding-3-small` (1536-d) without changing the dim would silently break the vector store.

---

## 4. Real vs Fake Flow — Quick Audit Table (cited)

| Flow | File | Status |
|---|---|---|
| Farmer chat → Planner → Agents → Synthesizer | `main.py`, `agents/planner.py`, `llm/generator.py`, `mini_bridge.py` | Real orchestration; synthesizer defaults to template unless `USE_MINI_LLM` |
| Neural generation | `core/inference/standalone_generator.py` | Real model load; heavily post-patched by `anchor_critical_agri_facts` |
| Weather | `product_router.py:260`, `live_feeds/weather_feed.py` | ✅ Real live API, honest |
| Disease vision | `vision/disease_classifier.py` | ❌ Keyword matcher, image unused (honest label) |
| Web RAG | `knowledge/web_search.py` | ⚠️ Offline stub = hard-coded text |
| Market live | `live_feeds/market_feed.py`, `opendata_client.py` | Real Agmarknet client (needs `DATA_GOV_IN_API_KEY`) |
| Yield/Pest/Irrigation | `predictive/*.py` | Formula models; fabricated confidence |
| GraphRAG | `knowledge/graph_rag.py` | Real NetworkX; `kg_build.py:592` Neo4j is a **stub** (`write_neo4j_stub`) |
| Qdrant | `knowledge/qdrant_store.py` | Code present; unused unless `QDRANT_URL` set |

---

## 5. Missing Skills / Capabilities

1. **No real evaluation harness output committed.** `apps/qa_eval_app/state/eval_sft_report.json` and `core/eval/` exist, but the "proof" docs show `Grounding Verified: False`. There is no RAGAS/faithfulness/MRR gate wired into CI. ARCHITECTURE targets MRR≥0.89, faithfulness≥0.91 — **unmeasured**.
2. **No multimodal vision model.** Disease diagnosis has no CNN/ViT; image upload is non-functional for classification.
3. **No voice/STT/TTS pipeline.** ARCHITECTURE describes Whisper + Marathi TTS; not present in code (only text UI).
4. **No hallucination guard at retrieval.** The "anchor" override can inject text even when retrieval is empty; no contradiction check vs retrieved evidence.
5. **No provenance/en lineage tracking** on corpus chunks (claimed in ARCHITECTURE L102 but absent in `pretrain_corpus.txt`).
6. **No Redis cache** (claimed L118) — not in deps or code.
7. **No LangGraph / agent framework** — `planner.py` is a hand-rolled dict router, not LangGraph as ARCHITECTURE L50 claims.
8. **No observability** (OpenTelemetry) despite ARCHITECTURE L140.
9. **Hindi + transliteration** minimally supported; mainly MR/EN.
10. **Continuous-learning loop** referenced (`feedback` endpoint exists) but no LoRA/SFT-on-feedback pipeline is wired end-to-end.

---

## 6. What was done WELL (keep)

- ✅ Genuine small-LLM training (18M, real arch, real 195 MB checkpoint, GPU-capable).
- ✅ Weather routed to live API, never invented by model (`product_router.py`).
- ✅ Disease classifier honestly self-labels as non-neural (`is_neural_cv: False`).
- ✅ Agronomic safety governance: antibiotic→bacterial-only, PPE, "follow label", "do not invent price".
- ✅ Versioned registry (`factory/registry`), 8-gate data quality design (`data_quality_gate.py`).
- ✅ CORS locked to explicit origins by default (`config.py:_cors_origins`), no wildcard.
- ✅ Graceful fallback chain (mini → template) so the service never hard-crashes.

---

## 7. Prioritized Improvement Roadmap

**P0 (correctness / honesty)**
1. Fix embeddings: add `sentence-transformers`+`qdrant-client` to requirements; fail-loud if no real backend. *(impact: RAG actually becomes semantic)*
2. Publish a portable released model artifact; registry must not point at a git-ignored path. *(reproducibility)*
3. Re-label `anchor_critical_agri_facts` as a transparent guideline KB with `source` tagging; stop silent answer replacement. *(honesty / measurability)*
4. Mark offline web stubs clearly in citations. *(no fake sources)*

**P1 (corpus & training)**
5. Rebuild pretraining corpus without the duplicated tail; add real fetched ICAR/SAU text with provenance; add Fertilizer+Soil corpora (currently ~0/6).
6. Diversify SFT: paraphrases, real farmer Q&A, multi-doc reasoning; add safety contrastive examples.
7. Add a real eval gate (MRR, faithfulness, intent-acc) in CI; stop self-authored "100% pass" markdown as proof.

**P2 (architecture & hygiene)**
8. Reconcile docs with reality (`app/`→`apps/farmer_client_app/`, `mini/` empty, `gateway/` absent). Single source-of-truth layout doc.
9. De-duplicate the 4 registries / 2 planners / 3 worker dirs; pick one UI stack.
10. Add `deploy/**/venv/` + missing `node_modules` to `.gitignore`; run `git gc`/check size.
11. Sync `requirements.txt` with the actual GPU env (torch 2.6 cu124, flash-attn, sentence-transformers, qdrant-client, openai).

**P3 (capabilities)**
12. Real vision model (fine-tune a small CNN/ViT on leaf images) or explicitly scope disease as KB-match.
13. Wire voice (Whisper + Marathi TTS) if claimed.
14. Add Redis cache + OpenTelemetry observability per ARCHITECTURE.
15. Close the loop: feedback → LoRA/SFT retraining pipeline.

---

## 8. Verification Scope (honesty note)

- ✅ **Verified by reading source/configs/corpus/checkpoints**: hash-embedding default, missing deps, templated corpus (161,740/706,097 lines w/ tail), git-ignored checkpoints, keyword disease classifier (image unused), offline web stubs, hardcoded yield confidence, doc/structure drift, nested venv, config inconsistencies, registry path.
- ✅ **Verified present & real**: 195 MB SFT checkpoint, model architecture, live weather routing, safety rules, CORS lock.
- ❌ **NOT executed**: I did not run the model inference, the test suite, or training. The "100% pass / neural proof" claims are therefore **unconfirmed** and, where the proof docs show `Checkpoint: None` / `Grounding: False`, likely stale or partially inaccurate.
- ⚠️ **Assumption**: The 195 MB `.pt` files are genuine trained weights (size + real arch + torch loads them are consistent); I did not weight-inspect them for corruption or label-leak.

---
*Generated by Hermes Agent review. Findings are extractive from the repo as read on 2026-08-13; line numbers reference the files at that state.*
