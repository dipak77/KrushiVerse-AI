# Grok In-Depth Review & Improvement Plan

**Project:** KrushiVerse-AI (AI Krushi Mitra)  
**Reviewer:** Grok 4.6 (xAI)  
**Date:** 2026-08-13  
**Branch:** `feature/refactor-KrushiVerse-ai`  
**Scope:** Full repo — architecture, configuration, pretrain/SFT corpus, real vs stub product flows, missing skills, eval honesty, **duplicate/unused cleanup**, **keep-vs-cut of better unused code**, and **production `krushiverse_chat_app` + current Firebase deploy**.  
**Method:** Source and artifact inspection (Python measurements + file reads). Training and live inference were **not** re-run in this review. Every claim below is cited to a file that was read.  
**Prod chat (verified from repo artifacts, 2026-08-13):** `https://chat.aikrushimitra.in` · Hosting target `chat` · Cloud Run `krushi-api-node-00004-5bb` · architecture `hosting → node gateway → private infer` (`apps/krushiverse_chat_app/RELEASE_LATEST.json`).

This document is written from scratch. It is an independent Grok review, not a rewrite of `HERMES_REVIEW_IMPROVEMENT.md`. Where both reviews agree, that is because the files agree.

---

## 0. Executive verdict

KrushiVerse-AI is a **real small-model factory plus a real product router**, wrapped in **documentation and eval reports that describe a much larger system than the code implements**.

What is genuinely real:

- A custom decoder-only transformer (`MiniLMPro`: GQA, RoPE, SwiGLU, RMSNorm, QK-norm) with **16,270,080** parameters, not 18.12M.
- On-disk SFT weights at `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt` (~195 MB).
- A correct **product policy**: weather must come from a live API; the model must not invent temperatures or mandi ₹.
- A production Node gateway (`apps/krushiverse_chat_app`) that prefers labeled skill cards, then Open-Meteo, then neural last.
- Safety instincts that are agronomically sound (antibiotic ≠ virus, PPE, “do not invent price”).

What is not real, or is real only as a lookup table:

- “Dense semantic RAG + Qdrant” defaults to **MD5 feature-hash** embeddings.
- “Vision AI / GPT-4o / Qwen-VL” is a **keyword matcher**; image bytes are unused.
- Farmer-app “IMD & OpenWeather live feed” is **five hardcoded cities + `random.uniform`**.
- “Sentinel-2 NDVI” and “IoT telemetry” are **random numbers** with satellite/sensor labels.
- “100% eval / 102/102 / 30/30” is measured **after** `anchor_critical_agri_facts` overwrites the model, or after an infra-only pass bar.
- The pretrain corpus is **template clones + a 4-block seed/NPK/IPM/drip tail**, not fetched ICAR PoP text. Disk grew to 266 MB; the packer kept the first **400,000 lines**.

**One-line product truth:** the farmer is talking to a **router + skill cards + BM25 JSON KB + optional 16.3M local LM**, not to an 18M neural agriculture OS.

Until corpus uniqueness, eval honesty, and surface labeling are fixed, more pretrain steps will memorize the same tail harder.

---

## 1. Real vs fake / stub / template — full surface map

Two chat surfaces exist. They do not tell the same story.

| Surface | Path | What the farmer actually gets |
|---|---|---|
| Product chat | `apps/krushiverse_chat_app` → optional `factory.weather_service` / Python infer | Skill cards first (`edge-agri-card`, labeled `neural: false`), live Open-Meteo for weather, neural last. Farmer multi-agent proxy **off by default**. |
| Farmer API | `apps/farmer_client_app` planner + agents + synthesizer | Keyword planner, fake weather feed, hash RAG, template or 18M text that is often overwritten. Demo farm `FARM_101` (Ramesh Patil / pomegranate) is the default context. |

### 1.1 Honesty matrix

| Flow | Status | Honest to the farmer? | Evidence |
|---|---|---|---|
| 18M generate (checkpoint present) | **REAL** | Partial — output often replaced | `core/models/v3_18M_pro.py`; `standalone_generator.py` load path |
| Product weather (Open-Meteo) | **REAL** | Yes on success; fail-closed | `core/inference/product_router.py:260–311`; `factory/weather_service.py` |
| Farmer `WeatherAgent` | **FAKE** | **No** — labeled “IMD & OpenWeather Live Feed” | `live_feeds/weather_feed.py:9–43` |
| Skill / fact cards (Node) | **TEMPLATE** | **Yes** — `model_name: "edge-agri-card"` | `apps/krushiverse_chat_app/lib/p4_anchors.js` |
| Fact cards (Python refine) | **TEMPLATE** | **No** — `neural_used` stays `True` | `standalone_generator.py:124–594`, `:668–673`, `:1407–1432` |
| Mini pipeline fallback | **TEMPLATE** | **Yes** — `engine = "template_fallback"` | `core/inference/pipeline.py` |
| Hybrid BM25 + TF-IDF | **REAL machinery** | Yes | `knowledge/hybrid_search.py` |
| Dense MiniLM / Qdrant | **STUB by default** | Backend field honest; README is not | `embeddings.py:32–44`; `requirements.txt` has no ST/Qdrant |
| GraphRAG | **PARTLY REAL** | NetworkX 1-hop is real; Neo4j is a stub | `graph_rag.py`; `core/lake/kg_build.py:592` `write_neo4j_stub` |
| Web RAG offline path | **PARTLY FAKE** | `provider: offline_catalog` exists; citations still show `icar.org.in` | `web_search.py:148–200` |
| Vision | **STUB** | Classifier flags honest; `/api/vision` title is not | `disease_classifier.py:4–33` |
| Soil OCR | **STUB** | Class name claims PaddleOCR | `ocr_processor.py:6–8` — bytes → hardcoded pH 7.4 card |
| Market live | **PARTLY REAL** | `opendata` fallback is labeled | `market_feed.py`; `opendata_client.py` |
| Template market ₹ | **FAKE** | No | `core/inference/fallback.py` invents ₹8,500–14,500 |
| IoT | **STUB** | Unlabeled random | `iot_feed.py:8–11` |
| Satellite | **STUB / masquerade** | **No** — “Copernicus Sentinel-2 MSI”, “10 meters” | `satellite_feed.py:7–23` |
| Yield / pest / irrigation / fertilizer | **FORMULA** | Confidence 0.88 is a constant | `yield_model.py:48` |
| Finance agent | **STUB** | Unlabeled | `finance_agent.py:15–20` — ₹35k/₹22k/₹18k, ₹8000/q |
| Government agent | **THIN** | Returns whole scheme list | `government_agent.py` |
| Farm memory | **STUB** | Unlabeled demo farm | `memory/farm_memory.py` |
| LangGraph / Whisper / TTS / Redis / OTel | **ABSENT** | Docs claim them | `ARCHITECTURE.md` vs repo |

### 1.2 The most damaging masquerade

`refine_premium_chat_response` runs `anchor_critical_agri_facts(query, clean_ans)` and **replaces** the neural string when a regex card matches (`standalone_generator.py:668–673`). Generic cotton/soybean/sesame shells fire next (`:675–713`). `neural_used` is **not** flipped.

Phase E itself documents this:

> Remaining hard fails: **None on suite=all after E5** (`anchor_critical_agri_facts` in `standalone_generator.py`).  
> `data/lake/gold/phase_e/PHASE_E_RESULTS.md`

So **102/102 and 30/30 after E5 measure the lookup table**, not the 16.3M model.

Honest neural eval already exists and contradicts the flagship story:

```
factory/state/bulk30_neural_eval.json
  pass_rate_pct: 0.0
  crop_hit_rate: 0.0
  avg_keyword_score: 0.074
  content_pass: false
  overall_pass: true          ← infra bar only
  avg_latency_ms: 11234
  p95_latency_ms: 14131
```

`CHAT_PROOF_RESULTS_v3.md` is also honest if you read the answers: sesame flowering is answered as cotton bollworm; `Grounding Verified: False`.

---

## 2. Critical bugs and correctness gaps

Severity here means breakage, silent lie, or unreproducible “production.” Style nits are omitted.

### P0-1 — Dual weather brains (one is a lie)

- Product router / factory / Node gateway: **real Open-Meteo** (`product_router.py:260`, `factory/weather_service.py`).
- Farmer planner / `/api/live/weather`: **fake** (`weather_feed.py:9–43`). Source string: `"IMD (India Meteorological Department) & OpenWeather Live Feed"`. Implementation: 5 city constants + `random.uniform(-0.5, 0.5)`.
- `WeatherAgent` description still says “Analyzes IMD & OpenWeather live forecasts.”

**Fix:** Delete or quarantine `weather_feed.py`. Route every weather path through `factory.weather_service`. Never emit a source string the code did not fetch.

### P0-2 — Neural answers silently overwritten

- `anchor_critical_agri_facts` + crop shells in `standalone_generator.py`.
- `mini_bridge.py:167–176` **replaces** any neural answer shorter than 100 chars with agent notes, still `used_fallback: False`.
- Node `force_neural: true` still hits Python refine.

**Fix:** Treat cards as a **transparent guideline KB**. Response meta must carry `source=guideline_card|neural|live_api|template`. If a card wins, `neural_used=false`. Eval must have a `--no-anchors` mode and that mode is the promote gate.

### P0-3 — Embeddings are a hash trick

- `EMBEDDING_BACKEND=auto` → try `sentence_transformers` → try OpenAI key → **`hash`** (`embeddings.py:32–44`).
- `requirements.txt` does not list `sentence-transformers`, `qdrant-client`, or `openai`.
- `_hash_embed` is MD5 token / bigram / char-trigram hashing (`:95–124`). Cosine ≈ lexical overlap. “Dense + RRF” collapses to BM25-with-extra-steps.

**Fix:** Add a real encoder extra. Default `minilm` in any “dense RAG on” profile. Fail loud if `ENABLE_DENSE_RAG=true` and backend is hash. Or document lexical-only and stop saying “semantic.”

### P0-4 — Production checkpoint is not portable

- `.gitignore` ignores `*.pt` and `/factory/checkpoints/`.
- Registry production pointer is those ignored paths (`factory/registry/MODEL_REGISTRY.json:36–44`).
- `artifacts/models/kv-agri-18m/3.0.0/manifest.json` status is **`candidate`**, `metrics: {}`, `copied: [config.json]` only. No weights in the artifact dir.
- Promote record used `force=true` and `min_compare_probe_pass_rate: 0.0`.

A clean clone cannot serve “production 3.0.0.” `resolve_checkpoint()` returns `checkpoint=None` → synthesizer falls to templates.

**Fix:** One release object: weights + tokenizer + config + eval card, fetched by manifest. Registry `ok` must fail closed if the file is missing.

### P0-5 — Offline web stubs look like ICAR pages

`web_search.py:148–200` injects snippets with `url: "https://icar.org.in"` and cotton NSKE / soybean Thiamethoxam recipes when the network is thin. `provider` is `offline_catalog`, but citations surface `source`/`url`.

**Fix:** Citation UI must show `offline_catalog` as “curated local note, not fetched.” Do not attach live ICAR URLs to invented snippets.

### P0-6 — OCR / vision / satellite / IoT masquerade

| Endpoint | Claim | Code |
|---|---|---|
| `/api/vision/diagnose` | Leaf image AI | `image_bytes` unused; first KB row fallback (`disease_classifier.py:26–99`) |
| `/api/soil/ocr` | PaddleOCR | Bytes path returns canned `pH: 7.4, … Nitrogen: 175` (`ocr_processor.py:8`) |
| `/api/live/iot` | Sensor telemetry | `random.uniform` (`iot_feed.py`) |
| `/api/live/satellite` | Sentinel-2 10 m | `random.uniform(0.68, 0.82)` NDVI + Copernicus labels (`satellite_feed.py`) |
| Yield | Predictive AI | `"yield_confidence_score": 0.88` constant (`yield_model.py:48`) |

**Fix:** Rename endpoints and UI copy to “heuristic / demo / formula.” Do not ship Copernicus or IMD strings without a fetch.

### P0-7 — Farmer planner defaults to a fictional farm

`planner.py:42–56` uses `FARM_101` pomegranate / Pune / invented NPK when the query has no crop. Generic questions bleed pomegranate advice.

**Fix:** If no crop is resolved, set `crop=Generic` and do not inject demo soil numbers.

### P0-8 — `requirements.txt` cannot reproduce this machine

```
--extra-index-url https://download.pytorch.org/whl/cpu
torch==2.2.0+cpu
```

No `networkx`, `streamlit`, `pytest`, `sentence-transformers`, `qdrant-client`, `flash-attn`. Config claims FlashAttention2 + RTX 2050. Working env is torch 2.6 cu124. Fresh install is CPU and missing half the stack.

### P0-9 — Broken imports after the `app/` → `apps/` move

`factory/eval_gold_sft.py` and `factory/server.py` still `from app.agents...`. `mini/` is an empty shim. Docs still point at `app/`, `mini/models`, `gateway/`, `backend-node/`.

---

## 3. Data corpus quality (headline risk)

This is the most important section. An 16M model only becomes useful from **unique, cited, crop-conditioned facts**. The lake mostly contains **the same four blocks repeated**.

### 3.1 What is on disk (measured 2026-08-13)

| Asset | Measured | Notes |
|---|---|---|
| `data/lake/gold/pretrain_corpus.txt` | **706,097 lines, 265.82 MB** | After expand |
| Lines with identical `बियाणे / प्रमाण` tail | **161,740 (22.91%)** | Same fertilizer/IPM/drip shell |
| Lines with `सुरक्षा:` PPE tail | **160,739 (22.76%)** | Always-on boilerplate |
| `Q:` clone lines | **150,863 (21.37%)** | Answer + truncated Q/A of the same text |
| Lines mentioning `ICAR` | **5,049** | Label, not a URL |
| Lines containing `http` | **490** | Almost no provenance |
| Hindi farmer-lexicon hits (`खेती/फसल/किसान/उर्वरक`) | **8,124 (~1.15%)** | Mostly cloned templates |
| Unique 80-char prefixes | **72.4%** | Prefix diversity hides tail clones |
| `data/lake_balanced_50MB/corpus.txt` | **400,246 lines, 149.12 MB now** | Name still lies historically (plan said 7.3 MB / 80k lines) |
| Gold SFT `sft_instruct.jsonl` | **8,268** | **3,016 weather (36.5%)** |
| Phase C super SFT | **5,552** | 4,774 mr / **30 hi** |
| Gapmix SFT | **9,187** | 7,971 en / 1,210 mr / **6 hi**; all `source_tag=platform_derived` |
| `synth_records.jsonl` | **57,282** | 8-gate pass was **0%** on sample |
| `synth_pro_30k.jsonl` | **88 rows** | Name is a lie |
| Structured fertilizer docs (super-quality counter) | **0** | `super_quality_report.json` |
| Soil / irrigation / climate structured | **6 / 8 / 6** | Thin |

`QUALITY_READY.json` (2026-07-24) still says `pretrain_mb: 32.19`. The file was expanded **after** the quality gate. The gate was never re-run on 266 MB.

### 3.2 How the clones were made

`factory/data_ops/enhance.py` appends the same four blocks to thin rows: seed / NPK / IPM / drip, plus PPE. Then it writes **answer + a Q/A clone of the same paragraph**.

Live first lines of `pretrain_corpus.txt`:

```
Cotton (कापूस). Season: Kharif. ... Source: ICAR-CICR open advisory.
**बियाणे / प्रमाण:** ... **खत (माती चाचणी आधारित):** N:P:K ~ १००:५०:५० ...
**कीड-रोग (IPM):** ... **सिंचन:** हवामान व मातीनुसार ठिबक/वाफसा; अति पाणी टाळा.
Q: What should a farmer know about growing Cotton? A: <same paragraph + same tail>
```

The **DEFAULT** tail is also glued onto **scheme and market answers**. A KCC / “how should I sell sorghum” row still carries seed rate, NPK, IPM, drip, PPE. That is a unit-gate cheat, not knowledge.

Expand then adds up to 40k prefix/suffix paraphrases, including empty shells:

```
शेती सल्ला: Cotton (कापूस) crop cultivation. Pests: . Diseases: . Soil: .
```

That teaches the model those slots can be blank.

### 3.3 Provenance is a string rewrite, not a fetch

- `enhance.repair_provenance` rewrites `qa_synth:…processed…` → `https://icar.gov.in / platform curated`.
- Gapmix gold all carry `source_tag: "platform_derived"` and `verified: true` with that URL.
- `data/truth_sources_whitelist_v3.json` lists constructed PDF paths (`…/advisories/grapes_pop.pdf`). There is no fetch log.
- `factory/truth_synthesizer.py` sleeps and invents “PDF page 42.”
- Latest ingest: **0 copied, 15 skipped** (`data/lake/INGEST_LATEST.json`).
- Parsed “ICAR” lake: **9 short JSON stubs** (SRI chunk is ~38 words). Expand later scored `parsed: 0` new.

Gate 1 (whitelist) failed 100% on raw synth, then “passed” after the source string was rewritten.

### 3.4 Dedup did not touch the tail

| Layer | Behavior | Effect |
|---|---|---|
| Gold export | exact first-400-chars of answer | 35,829 / 57,241 dropped; 16,215 gold |
| Gate 5 Jaccard | `existing_corpus=[]` | **always pass** |
| Expand | exact full-line set | Q vs A vs `Q:…A:` all survive |
| Lake analyze | exact QA | 53.74% duplicate on standard set |

Dedup removed **the same question twice**, not **the same NPK/PPE paragraph on every crop**.

### 3.5 Structured KB is small and internally inconsistent

`data/super_quality_report.json` claims **100% coverage**. That is 22-crop checklist coverage on a toy KB (`72` graph nodes, `55` edges), which `DATA_QUALITY_PLAN_v3.md` already warned about.

Concrete holes:

- Fertilizer recommendations exist for **16 crops** inside `soil_and_fertilizers.json`, but the category counter is **0** because there is no top-level Fertilizer document type.
- Cotton NPK **contradiction:** enhance template `100:50:50 kg/ha` vs KB `40:20:20 kg/acre`. The model saw the template thousands of times.
- Missing first-class crops that later eval cares about: brinjal (वांगी), sesame, green gram, black gram, papaya, sunflower as full PoP — not just a disease alias.
- `market_prices.json` is a **2026-07-18 snapshot of invented ₹**. Teaching those numbers fights the “never invent price” policy.
- `configs/super_quality_config.json` is **documented and missing**.

### 3.6 SFT mix is the wrong shape for the product policy

Gold `sft_instruct.jsonl` category mix:

| Category | Rows | Share |
|---|---:|---:|
| **weather** | 3,016 | **36.5%** |
| soil | 1,839 | 22.2% |
| irrigation | 1,444 | 17.5% |
| crop | 509 | 6.2% |
| disease | 266 | 3.2% |
| fertilizer | 100 | 1.2% |
| scheme | 99 | 1.2% |
| identity | 47 | 0.6% |

The product router **forbids** the model from answering weather. Pretrain/SFT still spent more than a third of gold SFT on weather templates. Phase B later said “no synthetic live weather” — **after** the original gold was built.

Current file also **starts with identity clones** (`who is dipak harane` × many paraphrases). Fine for a brand router; toxic as the head of an agri SFT set if that file is ever packed first.

Phase C (preferred by `sft_18M_pro.py`) is better (disease 908, fertilizer 594, soil 660) but Hindi is **30 rows**. Gapmix Hindi is **6**.

---

## 4. What was missed while pretraining

This is not “add more tokens.” The trainer **overfit clones**. Later Phase C–F gold was built to **patch** pretrain and was **not** packed as LM text.

### 4.1 Packing math (why 266 MB did not train)

- Original gold used for tokenizer: **32,430 lines, 32.19 MB, ~4.48M tokens**, vocab **3506**, `tokens_per_param ≈ 0.25`, overfit risk **MEDIUM** (`TOKENIZER_READY.json`).
- Expand grew the file to **706,097 lines / 265.82 MB**.
- `core/models/corpus.py:49–52` **stops after 400,000 lines** of the first corpus file.
- After chunk 3 the packed set froze at **~22,851 train / 2,538 val blocks** (~23M tokens, ~1.3 tokens/param). Claimed 2.56 tokens/param was never packed.
- Val loss 0.054 → 0.034 with train loss → 0.018 and repeated early-stop is **memorization**.
- Latest `pretrain_summary.json` on disk is a **10-step smoke overwrite** (loss 9.26, batch 2). `TASK_DAG.json` still says pretrain 15k **COMPLETED 100%**.

`DATA_QUALITY_PLAN_v3.md` said: do not full-pretrain until Phase D/E exit. They trained anyway.

### 4.2 Tokenizer miss

| Claim | Reality |
|---|---|
| 8k Unigram | Requested 8192, **actual vocab 3506** |
| `train_seconds: 0` | Likely no real retrain |
| Config specials `think=4`, `answer=5` | `v3-8k-pro` has `system=4`, `user=5`, `<think>=7`, `<answer>=9` |
| Tokenizer trained on 32 MB | Never rebuilt on 266 MB |
| `core/tokenizer/v3-8k-pro` | Created **2026-08-02**, after the July 24 pretrain |
| Unused embedding rows | 8192 − 3506 = **4,686 dead rows** the model still carries |

Marathi stemmer forms that later eval treats as P0 (`कापसाला`, `द्राक्षावरील`) were not in the tokenizer mix.

### 4.3 Knowledge that never entered the packed blocks

- **First-class PoP** for sesame, मूग, उडीद, papaya, ginger, sunflower, **brinjal**.
- Intercrop geometry (6:1 / 8:2 cotton–tur, 2:1 maize–soy).
- Cotton drip **hours / LPH** (Phase F q001) — irrigation lake is 9 one-liners.
- Soil Health Card interpretation (pH / OC / micronutrients) — **0 soil rows** in the 5k quality-audit sample.
- Fertilizer as a domain: sulfur, gypsum, fertigation splits, deficiency diagnosis. Horticulture crops fall through to DEFAULT “माती चाचणीनंतर NPK.”
- Market **policy** examples (“do not invent today’s ₹”) — pretrain instead contains frozen ₹ snapshots.
- Scheme answers **without** NPK/PPE tails.
- Safety **contrastives** at scale: virus ≠ streptocycline, mixing incompatibles, PHI, banned combos. PPE is appended to everything, so the model emits PPE on KCC text.
- Streptocycline **is** in corpus for citrus greening (not a cure). Gate 7 only trips if `disease_type` looks viral.

### 4.4 Language and interaction miss

- Hindi = cloned `FERT_Q_HI` / `CROP_Q_HI`, not farmer Hindi.
- No Hinglish, typos, voice transcripts, or dialect.
- **Zero multi-turn** (`User:` / `<|user|>`) in `pretrain_corpus.txt`.
- Chat specials added only in the August tokenizer, not the one that trained.

### 4.5 Pipeline miss

- No real ICAR/SAU PDF ingest (Docling/Unstructured). Whitelist URLs never fetched.
- Test/val leakage: chunk 2 ingested **25,106** `jsonl_test_text` lines plus val-as-extra-text.
- `truth_synthesizer.py` is a simulation.
- Phase C–F skill packs (soil 660, fertilizer 594, safety, alias, math) were **SFT-only patches**.
- SFT trainer is **one CE loop**, pad-only mask — not the config’s 3-stage instruct → RAG citation → CoT. Empty dataset returns **random tokens** (`sft_18M_pro.py:167–169`).

**What the 16.3M therefore memorized:** a few dozen crop cards × a handful of Q templates × a 4-block tail × prefix paraphrases, replayed until train loss ~0.018. That matches honest eval: generic NPK/PPE/drip, wrong crop, no dose facts (`bulk30` crop_hit 0.0).

---

## 5. Configuration review

### 5.1 `configs/config_v3_18M_pro.json` vs the trained class

| Field | Config | Reality |
|---|---|---|
| `approx_params` | 18,120,000 | Breakdown sums to **16,268,800**; live `params: 16270080` |
| FlashAttention2 | `use_flash_attn: true` | `F.scaled_dot_product_attention` only; no `flash-attn` package |
| `torch_compile` | true | Disabled on Windows (`os.name != "nt"`) |
| SFT | 3×3000, assistant-only, RAG citation, CoT | One loop, pad mask only |
| Special ids | think=4, answer=5 | Tokenizer: system=4, user=5 |
| Dropout 0.02 / RoPE scale 2.0 | set | **Not implemented** on `core/models/v3_18M_pro.py` |
| Grad checkpoint | true | Sets unused `layer._use_checkpoint`; never read |
| KV cache | `use_cache: true` | `generate()` recomputes full prefix every token → **11s avg** |
| Latency | `<900ms` | Honest bulk **p95 14.1 s** |
| Tokenizer train corpus | `data/lake_balanced_50MB` | Gold tokenizer used 32 MB / 3506 vocab |

There are **two** MiniLMPro classes (`core/models/v3_18M_pro.py` vs `core/model.py`). Weight tying is inverted on the trainer class (`tok_embeddings.weight = lm_head.weight`). Resume uses `strict=False` and does not check `arch_hash`.

### 5.2 Env / docs / code disagree

| Knob | `.env.example` | `config.py` default | README |
|---|---|---|---|
| `ENABLE_TOOL_RAG` | true | **false** | “default true” |
| `RAG_TOP_K` | 8 | **4** | 8 |
| `USE_MINI_LLM` | true | true | generator comment still says “default off” |

CORS: farmer app is locked to localhost (good). `factory/server.py` is `origin: *` + credentials (unsafe). Hardened server and Node gateway default `changeme-internal-key-production` unless `ENV=production`.

### 5.3 Registry / DAG / STATUS theater

- `TASK_DAG.json` / `STATUS.json`: all phases COMPLETED, `processed_records: 0`.
- Heartbeat still: `cannot import name 'V02_CKPT' from 'mini.models.pretrain'`.
- Artifact 3.0.0 is `candidate`; registry says `production`.
- `factory/server.py` and `factory/chunk_pretrain_plan.py` are **gitignored**.

### 5.4 `.gitignore` vs “the data is the product”

Ignored: entire `data/`, all `*.jsonl`, all `*.pt`, factory checkpoints, factory state. The corpus and the model that this review is about **are not in git**. That is fine for size, fatal for reproducibility unless GCS/release artifacts exist and are wired.

`deploy/firebase/functions/venv/` is **not** ignored the way top-level `venv/` is.

---

## 6. Architecture review

### 6.1 Documented tree ≠ repo

Docs (`README.md`, `ARCHITECTURE.md`, `PROJECT_OVERVIEW.md`, `PROJECT_GRAPH_INDEX.json`) still describe `app/`, `mini/models`, `gateway/`, `backend-node/`.

Actual tree:

```
apps/farmer_client_app     # FastAPI + 9 keyword agents + Streamlit/React
apps/krushiverse_chat_app  # production Node gateway + Vite chat
apps/qa_eval_app
apps/pipeline_monitor_app
core/                      # model, tokenizer, inference, lake, workers
factory/                   # train, registry, weather, data_ops
deploy/gateway             # thin Express proxy
deploy/firebase/functions  # duplicated factory copy
mini/                      # empty shim
```

`factory/CANONICAL.md` is the honest layout. README was not updated.

### 6.2 Cycles and copies

From `docs/REFACTOR_PLAN.md` (still true):

- No `pyproject.toml`. **103** `sys.path.insert` calls.
- Cycle: `core` → `factory` → `apps` → `core`. Inference import pulls training + Streamlit.
- `deploy/firebase/functions/factory/` is a **byte copy** of `factory/`. Weather fixes must be applied twice.
- `agri_rag_db.json` exists in **five** places.

Workers live in three trees (`factory/workers`, `core/workers`, `apps/.../workers`). Registries: five. Planners: three. Eval: three. UIs: Streamlit + two Reacts + factory chat.

### 6.3 Agents are not agents

`PlannerAgent` is a keyword if-ladder (`planner.py:90–141`). If nothing matches, **all eight agents fire**. Not LangGraph. `parallel_search_agent.py` builds a prompt prefix and **never generates**.

Farm context is a single in-process demo dict.

### 6.4 Serve path is a stack of post-processors

```
query
  → Node skill card?          (honest)
  → Open-Meteo?               (honest)
  → Python product_router
       → weather API / brand script / neural
  → standalone_generator
       → decode cleanup
       → anchor_critical_agri_facts     (silent)
       → generic crop shell             (silent)
       → premium markdown wrapper
  → mini_bridge short-answer replace    (silent)
```

An 16M model cannot beat this stack on the 20 regex queries, so eval “passes” without the model learning.

### 6.5 What the architecture should be

Keep the **policy** (live weather, no invented ₹, PPE/label, brand script). Change the **implementation**:

```
ingest (real PDFs + license + URL + date)
  → quality gates that cannot be satisfied by appending a tail
  → unique pretrain text + rebuilt 8k tokenizer
  → MiniLMPro (one class, KV cache, honest param count)
  → SFT: agri instruct only (no weather, no identity clones as head)
  → eval: --no-anchors content_pass is the promote gate
  → serve:
       router (weather / brand / agri / ood)
       retrieval (BM25 + real MiniLM, citations)
       generator (neural OR labeled card, never both silently)
       safety check (dose range, strep-on-virus, PHI)
```

One builder (`factory`), one library (`core` with no factory imports), one farmer API, one chat gateway. Delete the firebase `factory/` copy; package at deploy time.

---

## 7. Missing skills

Two meanings: **product capabilities** and **repo skills for Grok / coding agents**.

### 7.1 Product / model skills that are missing or fake

| Skill a farmer needs | Status |
|---|---|
| Crop-conditioned dose (kg/acre, ml/10 L) | Card table, not learned |
| Soil-test → bag plan for 22+ crops | 5-crop spreadsheet |
| Disease from a **leaf photo** | Absent |
| Soil Health Card from a **scan** | Absent |
| Live mandi ₹ | API optional; model must refuse — OK — but no trained refusal set in pretrain |
| Live weather | Real only on product path |
| Scheme **eligibility** (district, acreage, caste/category) | Whole-list dump |
| Hindi + Marathi stemmer forms | Essentially absent |
| Multi-turn farm context | Demo RAM farm |
| Voice STT/TTS | Absent |
| Safety contrast (“don’t double the dose”, “don’t spray strep on virus”) | PPE tail only |
| Hallucination vs retrieved evidence | No contradiction check |
| Continual learning / LoRA on feedback | Registry policy only |

### 7.2 Grok / agent skills missing in `.agents/skills/`

Only `developing-with-streamlit` exists. For this repo that is the wrong default skill.

Add (or the next Grok session will keep repeating the same mistakes):

1. **`agri-honesty-labels`** — never claim neural / IMD / Sentinel / ICAR fetch unless the code path did that; require `source=` in every response contract.
2. **`agri-corpus-quality`** — forbid DEFAULT tails on non-agronomy rows; require URL + license + date; Jaccard vs running corpus; no Q/A clone of the same paragraph.
3. **`agri-eval-gates`** — promote only on `--no-anchors` content_pass; never treat PPE-tail dose_ok as correctness.
4. **`kv-factory-train`** — one MiniLMPro, tokenizer special-id contract test, no 400k silent cap, no weather in SFT.
5. **`kv-layout`** — `apps/farmer_client_app`, `core`, `factory`, `deploy`; do not create `app/` or `mini/models`.

---

## 8. What to keep

Do not throw these away while cleaning theater:

- Product router policy (weather live, brand script, agri neural, OOD refuse).
- Node gateway skill cards **as labeled cards**, not as fake neural.
- Open-Meteo weather service and fail-closed “do not invent °C.”
- Market “do not invent ₹” policy (move it to the router, out of the LM).
- Antibiotic → bacterial-only rule in the KB.
- CORS lock on the farmer app.
- Checkpoint fail-loud (no random weights).
- Honest bulk30 harness (`is_honest_model_eval: true`) — **use it**, don’t bury it under `overall_pass`.
- `factory/CANONICAL.md` and `docs/REFACTOR_PLAN.md` as the layout source of truth.
- Real MiniLMPro block (GQA + RoPE + SwiGLU + RMSNorm + QK-norm).

---

## 9. Improvement plan (execute in this order)

### Phase 0 — Honesty week (no new training)

**Goal:** The product stops lying. Eval stops scoring the lookup table as the model.

| ID | Action | Done when |
|---|---|---|
| H1 | Route farmer weather through `factory.weather_service`. Delete IMD-labeled random feed. | `/api/live/weather` returns `provider=open-meteo` or an explicit error |
| H2 | Tag every answer `source=neural\|card\|live_api\|template\|offline_catalog`. Flip `neural_used` after overwrite. | Meta contract test green |
| H3 | Citation UI distinguishes `offline_catalog` from fetched web | No `icar.org.in` on stub snippets |
| H4 | Relabel vision / OCR / IoT / satellite / yield confidence in API + UI | Health endpoint already honest; public copy matches |
| H5 | Split eval: `content_pass` (no anchors) vs `product_pass` (anchors allowed). Promote uses content_pass. | `bulk30` `overall_pass` cannot be true when `content_pass` is false |
| H6 | Rewrite README / ARCHITECTURE executive stack to match `CANONICAL.md`. Move 9-layer GraphRAG to “target.” | A new engineer can find `apps/farmer_client_app` |
| H7 | Fix `ENABLE_TOOL_RAG` / `RAG_TOP_K` so env, config, README agree | One table in `.env.example` |
| H8 | Stamp **one** deploy doc as current (`apps/krushiverse_chat_app/RELEASE.md`). Mark Aug-3 Function-primary docs superseded. | New engineer reads RELEASE.md first |

### Phase 1 — Corpus rebuild (the real model work)

**Goal:** Unique, cited, category-balanced text. No DEFAULT tail on schemes.

| ID | Action | Done when |
|---|---|---|
| C1 | Strip the 4-block tail from pretrain. Keep PPE as a **generation guard**, not training text. | `बियाणे / प्रमाण` rate &lt; 2% of lines |
| C2 | Ingest real ICAR/SAU/PoCRA PDFs with URL, license, fetch timestamp, page. Quarantine anything without a URL. | ≥ N unique pages with `source_url` host on the whitelist **and** a fetch log |
| C3 | Build first-class fertilizer + soil + irrigation tables (currently 0 / 6 / 8). Resolve Cotton 100:50:50 vs 40:20:20. | Super-quality Fertilizer count &gt; 0; one NPK per crop |
| C4 | Add missing crops that eval already asks: brinjal, sesame, मूग, उडीद, papaya, sunflower, intercrop geometry, drip hours. | Phase F q001–q011 have **corpus** hits, not only cards |
| C5 | Hindi + Marathi stemmer forms + Hinglish + real farmer phrasing. **No weather rows** in SFT (router owns weather). **No identity clones** as SFT head. | Weather share of SFT = 0; hi ≥ 15%; identity ≤ 2% |
| C6 | Safety contrastives: strep-on-virus refuse, no double dose, PHI, mix incompatibles. | Dedicated `safety_negative` split |
| C7 | Dedup Jaccard against a **running** corpus (Gate 5 must stop using `[]`). Ban Q/A clones of the same paragraph. | Unique-information report published |
| C8 | Restore `configs/super_quality_config.json`. Make Gate 1 fail on rewritten `icar.gov.in / platform curated` unless a real URL exists. | Soft-accept path gone |
| C9 | Keep test/val out of LM text. | Ingest refuse `split=test` |

### Phase 2 — Tokenizer + train loop fidelity

**Goal:** The config describes the run that actually happens.

| ID | Action | Done when |
|---|---|---|
| T1 | Retrain Unigram 8k on the **new** unique corpus. Forced agri/district symbols. One `special_ids` table shared by config, SP, SFT, generate. | Contract test: think/answer/user/system ids match |
| T2 | Remove the 400k line packer cap or make it config + logged. Report packed tokens, not disk MB. | `tokens_packed` in pretrain summary |
| T3 | One MiniLMPro. Delete or quarantine `core/model.py` serve path. Set `approx_params=16270080`. Implement KV cache + real grad checkpoint. | p95 generate &lt; 2 s on RTX 2050 for 200 tokens |
| T4 | SFT = assistant-only loss; no random empty-batch labels; no weather; optional RAG citation stage **or** delete that config block. | Config and `sft_18M_pro.py` agree |
| T5 | `requirements.txt` extras: `.[cpu]`, `.[cu124]`, `.[rag]` (`sentence-transformers`, `qdrant-client`). Do not claim flash-attn unless imported. | Fresh venv can import the advertised stack |
| T6 | Release artifact: safetensors/pt + tok + config + eval card under `artifacts/models/kv-agri-18m/<semver>/`. Registry points there. | Clone + manifest fetch serves |

### Phase 3 — Architecture cleanup (from `docs/REFACTOR_PLAN.md`, still open)

| ID | Action | Done when |
|---|---|---|
| A1 | `pyproject.toml`; kill `sys.path.insert` | `pip install -e .` works |
| A2 | Break `core` → `factory` cycle (move `utc_now` / weather client into `core` or a tiny `shared`) | `import core.inference` does not import factory trainers |
| A3 | Deploy packaging copies factory at build time; delete committed `deploy/firebase/functions/factory` tree | `diff` is empty by construction |
| A4 | One worker tree (`factory/workers` adapters → `core` implementations) | No third copy in `apps/.../workers` except app-specific jobs |
| A5 | One production UI: `apps/krushiverse_chat_app`. Streamlit stays operator-only. | README says so |
| A6 | Farmer planner: no “run all agents”; no demo-farm default crop | Generic query does not mention pomegranate |
| A7 | Wire MiniLM embeddings when dense RAG is on; otherwise turn the flag off | `/api/rag/backends` never reports hash under a “semantic” label |

### Phase 4 — Capabilities (only after Phases 0–2)

Do **not** start these while cards still impersonate the model.

| ID | Action | Notes |
|---|---|---|
| K1 | Real leaf CNN/ViT **or** permanently scope disease as “text/KB match” | Prefer honesty over a 2-class toy net |
| K2 | Real Soil Health Card OCR (Paddle/Donut) on image bytes | Today’s bytes path is a canned string |
| K3 | Scheme eligibility engine (rules + RAG), not full-list dump | |
| K4 | Optional voice (Whisper + Marathi TTS) if the product still wants it | Not a v3 18M problem |
| K5 | LoRA on **labeled** farmer feedback, never on card-overwritten traces | |
| K6 | Observability: route, source, latency, card-hit rate, Open-Meteo errors | Skip OTel theater until this exists |

### Phase A0 — Product lanes (folder design)

**Canonical design:** [`docs/PRODUCT_ARCHITECTURE.md`](docs/PRODUCT_ARCHITECTURE.md).

Do **not** create `client/` + `server/`. Split by **who may deploy**: `products/` (chat + marketing live; farmer parked) · `factory/` (lake, train, eval — never deploy) · `serve/` (slim infer + checkpoint) · `internal/` (qa monitor, Streamlit).

This week: **M0 fences only** (allowlist, dockerignore, farmer “parked” banner). Rename folders only after infer is slim (M1) and chat is smoked (M3).

### Phase C0 — Cleanup (docs, unused trees, keep-better)

Do this in **week 1 alongside Phase 0**. Deleting the wrong file is worse than leaving clutter. Follow the keep/cut tables in §12–13. Do **not** delete production chat, marketing, or `server_hardened`.

| ID | Action | Done when |
|---|---|---|
| X1 | Create `docs/archive/superseded-2026-08/` and move stale deploy/review docs (see §12.1) | Root `docs/` has one current deploy index |
| X2 | Point `docs/README.md` at `RELEASE.md` + this Grok plan; stop listing 18.12M / `mini/` / Function-as-primary | Index matches live topology |
| X3 | Quarantine unused-but-better code (do **not** delete) — list in §13 | Each item has a `KEEP — reuse` note in the archive README |
| X4 | Delete only proven junk: `deploy/firebase/functions/venv/`, `deploy/dist/`, committed RAG JSON copies under `docs/plans/` | `git check-ignore` + no Hosting rewrite break |
| X5 | Remove leftover CDN chat build (`index.source.html` + `chat-app.jsx` + `build:ui`) after Vite is confirmed as the Hosting source | `release_chat_prod.ps1` is the only UI build |

### Phase CH — Production chat (Firebase + Cloud Run)

Live product. Treat as a **separate track** from corpus/training. Details in §14–15.

| ID | Action | Done when |
|---|---|---|
| P1 | Confirm Hosting `chat` rewrites still hit `krushi-api-node` (not Function `api`) | `curl https://chat.aikrushimitra.in/health` returns Node `version` |
| P2 | Turn App Check on (`ENABLE_APP_CHECK` + `VITE_ENABLE_APPCHECK` + reCAPTCHA) | Unauthenticated curl `/api/chat` = 401 from App Check **and** Auth |
| P3 | Delete or un-deploy Function `api` after 7 days of zero traffic | `firebase functions:list` has no `api`, or it 410s |
| P4 | Drop `NEURAL_DEFAULT=1` until honest `content_pass` is green; keep skill cards + Open-Meteo | Cloud Run `krushi-infer` bill stays near idle |
| P5 | Remove Helmet `unsafe-eval` / CDN Tailwind leftovers from Node CSP | Matches Vite CSP in `firebase.json` |
| P6 | Release script runs `test:p3` too; stamp `RELEASE_LATEST.json` after every prod ship | One command, one version |

### Suggested calendar

| Week | Phase | Exit |
|---|---|---|
| 1 | Phase 0 honesty **+ Phase C0 cleanup + Phase CH P1–P3** | Dual weather gone; stale docs archived; chat health is Node |
| 2–4 | Phase 1 corpus | Unique cited gold; fertilizer/soil filled; weather out of SFT |
| 2 | Phase CH P2/P4/P5 (can overlap corpus) | App Check on; neural default off; CSP cleaned |
| 5 | Phase 2 tokenizer + short pretrain smoke | Packed tokens logged; special ids match |
| 6 | Phase 2 SFT + honest eval | `content_pass` ≥ agreed bar **without** anchors |
| 7 | Phase 3 packaging | `pyproject`, one artifact, no firebase factory copy |
| 8+ | Phase 4 only if 6 is green | Vision/OCR/voice as explicit scoped projects |
| Later | Phase 2 neural on Cloud Run | Only after explicit approval + `content_pass` |

If week 6 `content_pass` is still near 0, **do not** add more anchors. Add facts to the corpus and retrain.

---

## 10. Eval contract (replace the current theater)

Promote to `production` only if **all** of these are true on a **held-out** set that is not in SFT:

1. `--no-anchors` crop hit ≥ agreed floor (start at 0.70).
2. Keyword / dose facts that are **not** the universal PPE tail.
3. Weather queries never produce a model-invented °C (router test, not LM test).
4. Market queries never produce a bare ₹ amount unless `source=live_agmarknet`.
5. Streptocycline never recommended for viral/mosaic/leaf-curl.
6. Latency p95 published separately; not a promote blocker until KV cache exists.
7. Artifact manifest `status` matches registry `status`. No `force=true`.

Retire as proof:

- `TASK_DAG.json` 100% COMPLETED
- `API_INTEGRATION_TEST_REPORT.md` HTTP-200-as-pass (`total_documents: 0` still “PASS”)
- `eval_sft_report.json` 100% dose/citation on templated tails
- `PHASE_E_RESULTS.md` 102/102 **after E5 anchors**
- `CHAT_PROOF_RESULTS_v3.md` as a quality certificate

Keep as diagnostics: honest bulk30, chat-proof crop_token_hits, `QUALITY_READY` **recomputed** on the new corpus.

---

## 11. Verification scope

**Read and measured in this review**

- Pretrain corpus: 706,097 lines, 265.82 MB; 22.91% identical tail; 490 http lines.
- SFT mixes: weather 36.5% of gold instruct; Phase C 5,552 / 30 Hindi; synth_pro_30k = 88.
- Checkpoints present locally: SFT 195,408,302 bytes; base 195,414,642 bytes.
- `pretrain_summary.json`: 10-step smoke, `params: 16270080`, loss 9.26.
- `TOKENIZER_READY.json`: vocab 3506, 32.19 MB, 0.25 tokens/param.
- `bulk30_neural_eval.json`: 0% pass, 0% crop hit, 7.4% KW, 11.2 s avg, `overall_pass: true`.
- Source: embeddings hash default, weather_feed random, satellite/IoT random, OCR canned bytes, yield confidence 0.88, anchors + `neural_used`, product_router Open-Meteo, Node `p4_anchors`, registry vs artifact, `corpus.py` 400k cap, config vs MiniLMPro.

**Not executed**

- Live Open-Meteo call, Agmarknet call, GPU generate, full pytest, weight integrity beyond file size.

**Assumption**

- The 195 MB `.pt` files are genuine trained weights (size + `MiniLMPro` + prior CUDA proofs). Contents were not checksum-verified against `manifest.json` `sha256_partial` in this pass.

---

## 12. Cleanup: old / duplicate / confusing docs, unused folders

Rule: **archive first, delete only proven junk.** Anything that is unused **but better** goes to §13 (keep).

### 12.1 Documents — one current set, rest archived

Create `docs/archive/superseded-2026-08/` and move files there with a one-line `SUPERSEDED.md` pointing at the replacement. Do not rewrite history in place.

| File | Problem | Action |
|---|---|---|
| `docs/COST_OPTIMIZED_DEPLOY_HANDOFF.md` (2026-08-03) | Says live API is Function `api`; repo `firebase.json` + `RELEASE_LATEST.json` now rewrite to **Cloud Run `krushi-api-node`** | **Archive.** Keep for cost rules (no min-instances, no `.pt` in Functions). |
| `docs/PROD_CHAT_SECURITY_COST_REVIEW.md` (2026-08-03) | Same stale topology: “Hosting does NOT rewrite to Node” | **Archive.** Steal the C1–C4 issue list into §15; many items are fixed on Node, still open on leftover Function. |
| `docs/PENDING_AND_NEXT_PLAN.md` (2026-07-27) | “Deploy krushi-api-node” still pending; it shipped (`krushi-api-node-00004-5bb`) | **Archive.** |
| `docs/PENDING_MODEL_PROD_DEPLOY.md` | Mixes “Function is live” with Phase-2 neural. Still useful for **weights → GCS → krushi-infer** | **Keep, retitle** “Phase-2 neural only.” First paragraph must say Node is already the chat API. |
| `docs/DEPLOYMENT_PROCEDURE.md` (v8.1) | Cloud Run procedure; overlaps RELEASE.md | **Keep as operator runbook.** Add a banner: “Chat UI/API ship via `scripts/release_chat_prod.ps1`.” |
| `docs/plans/MWF_PHASE6_DEPLOY_PLAN.md` | “Live Cloud Run ⬜ operator” — now done for Node | **Archive** or stamp COMPLETED for P6-05 Node only. |
| `docs/PRODUCT_SURFACES.md` | Matches live www + chat split | **Keep. Canonical product map.** |
| `apps/krushiverse_chat_app/RELEASE.md` | Matches `firebase.json` + release script | **Keep. Canonical chat deploy.** |
| `ARCHITECTURE.md` + `PROJECT_OVERVIEW.md` + `README.md` | Three trees (`app/`, `mini/`, `gateway/`) that do not exist | **Rewrite executive sections** (H6). Do not delete; they still hold product intent. |
| `docs/reference/PROJECT_GRAPH_INDEX.md` + `PROJECT_GRAPH_INDEX.json` | Stale paths | **Regenerate after cleanup** or archive. |
| `docs/README.md` | Still sells 18.12M, `mini/README`, Function-era index | **Rewrite** to point at this plan + RELEASE.md + PRODUCT_SURFACES.md. |
| `HERMES_REVIEW_IMPROVEMENT.md` | Same-day review; overlaps this file | **Keep both.** Hermes = first pass. This file = Grok plan + cleanup + chat. Add a pointer at the top of Hermes: “Execution plan: GROK_REVIEW_IMPROVEMENT_PLAN.md.” |
| `docs/models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md` **and** `apps/docs/models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md` | Duplicate proof dump | Keep **one** under `docs/models/…`. Delete `apps/docs/` copy. |
| `docs/plans/PHASE_C_SUPER_QUALITY_DATA_PLAN.md` + `apps/docs/PHASE_E_*.md` + `apps/docs/PHASE_F_*.md` | Split across `docs/` and `apps/docs/` | **Move all phase data plans** to `docs/plans/data/`. Leave `apps/docs/` empty or deleted. |
| `docs/sprint-notes/S00–S20` | Historical, not operational | **Already fine as notes.** Move folder to `docs/archive/sprint-notes/` so they stop looking current. |
| `docs/archive/v2_15M_plan/` | Already archived | **Keep.** |
| `docs/plans/v1_mini_sprint_plan.md` | v1, shipped | **Archive.** |
| `PHASE_WISE_SPRINT_PLAN_V3_18M_PRO.md` (root) | Overlaps factory DAG theater | **Archive** after extracting any still-open tasks into this file. |
| `docs/plans/optimised speed using rag…/` | Typos in folder name + **5th copy** of `agri_rag_db.json` / flagship JSON | **Archive the .md.** Delete the JSON copies (source of truth is `factory/rag/db/`). |
| `docs/plans/new design plan for main home landing page/` + `weather ui response change/` | Screenshots + `.mak` notes | **Keep as design refs** under `docs/archive/design-refs/`. |
| `docs/Ai-Krushi-Mitra-Ultra-Premium-UI.html` | gitignored design dump | **Leave ignored.** |
| `factory/CANONICAL.md` | Honest layout | **Keep. Promote to `docs/CANONICAL_LAYOUT.md` copy or link.** |
| `docs/REFACTOR_PLAN.md` | Measured LOC, cycles, copies | **Keep.** Best architecture audit besides this file. |
| `docs/plans/REFACTOR_TOPCALASS_UPGRADE.md` | Duplicate/overlap of REFACTOR_PLAN | **Archive** (typo title, superseded). |
| `docs/plans/CHAT_P3_GROK_UI.md` | Chat UI history | **Keep** until CDN UI is deleted; then archive. |
| `API_INTEGRATION_TEST_REPORT.md` (root) | HTTP-200 theater | **Archive.** Do not cite as proof. |

**After the move, current docs should be:**

```
docs/README.md                         ← index (rewritten)
docs/PRODUCT_SURFACES.md               ← hosts
apps/krushiverse_chat_app/RELEASE.md   ← how to ship chat
docs/DEPLOYMENT_PROCEDURE.md           ← secrets + Cloud Run
docs/PENDING_MODEL_PROD_DEPLOY.md      ← Phase-2 neural only
docs/REFACTOR_PLAN.md                  ← package/cycle cleanup
GROK_REVIEW_IMPROVEMENT_PLAN.md        ← this file (execution)
factory/CANONICAL.md                   ← tree
docs/models/v3_18M_pro/DATA_QUALITY_PLAN_v3.md
```

Everything else is archive or generated.

### 12.2 Folders / files — cut vs quarantine

| Path | Why it confuses | Action |
|---|---|---|
| `deploy/firebase/functions/venv/` | Nested full Python env; `.gitignore` misses it | **Delete from disk. Add `deploy/**/venv/` to `.gitignore`.** Never commit. |
| `deploy/dist/firebase-light/` | Third Firebase package (light Function) | **Delete.** Light path is unused now that Node is the API. |
| `deploy/firebase/functions/` (the Function source) | Still in `firebase.json` `functions` block. Dual backend. | **Quarantine, do not delete this week.** Wait for P3 (7 days zero traffic), then un-deploy + move tree to `docs/archive/functions-api-legacy/`. |
| `deploy/firebase/functions/factory/` | Copied `weather_service` + anchors + RAG JSON | Same as row above. After un-deploy, delete the copy; Node + `factory/` are source of truth. |
| `deploy/gateway/` | Older Express proxy, `cors(*)`, demo Firebase key | **Quarantine.** Unused in current Hosting rewrite. Better code is `apps/krushiverse_chat_app`. See §13. |
| `deploy/gateway/node_modules/` | Accidental local install | **Delete.** Ensure gitignored. |
| `apps/krushiverse_chat_app/web/node_modules/` + app `node_modules/` | Local only | Already gitignored. Do not commit. |
| `apps/krushiverse_chat_app/web/index.source.html` + `web/src/chat-app.jsx` + `scripts/build_chat_ui.mjs` | CDN React + Babel-in-browser. Helmet still has `unsafe-eval` for this. Release uses **Vite**. | **Delete after one confirmed Vite Hosting deploy** (X5). |
| `apps/krushiverse_chat_app/web/dist/` | Intermediate; real outDir is `deploy/firebase/public-chat` | **gitignore.** |
| `core/frontend/App.jsx` | Orphan 1-file frontend | **Delete.** |
| `mini/` except `__init__.py` shim | Empty; docs still send people here | **Keep shim only** until last `from mini` is gone, then delete. |
| `apps/farmer_client_app/ui/streamlit/` | Operator UI, not prod | **Keep as operator.** Not a prod surface. |
| `apps/farmer_client_app/ui/web/` | Farmer dashboard — **not live** (`dashboard.aikrushimitra.in` planned) | **Keep.** Better than Streamlit. See §13. |
| `factory/chat_ui_v3.py` | Streamlit factory chat | **Keep for local model QA.** Not prod. |
| `apps/qa_eval_app/` | Local eval | **Keep. Never deploy.** |
| `apps/pipeline_monitor_app/` | Local factory monitor | **Keep. Never deploy.** |
| `factory/server.py` | Unhardened fork; CORS `*` | **Quarantine.** Prod infer is `server_hardened`. See §13. |
| `core/model.py` | Second MiniLMPro | **Quarantine.** Trainer/serve is `core/models/v3_18M_pro.py`. |
| RAG JSON × 5 | `factory/rag/db/`, `factory/data/rag/`, functions copies, docs/plans copy | **One copy:** `factory/rag/db/`. Delete the rest after grep for imports. |
| Root `PHASE_WISE_*.md`, `API_INTEGRATION_TEST_REPORT.md` | Noise in repo root | Archive under `docs/archive/`. Root should stay: README, ARCHITECTURE, this plan, CANONICAL via factory. |

### 12.3 Confusion to kill in week 1 (docs only, no code)

1. “Is the chat API a Function or Cloud Run?” → **Cloud Run `krushi-api-node`.** Function is leftover.
2. “Is the UI CDN Babel or Vite?” → **Vite `web/src/App.tsx` → `deploy/firebase/public-chat`.**
3. “Is neural in prod?” → **Infer service may exist; Hosting path prefers Node cards + Open-Meteo. Weights are not on Functions. `NEURAL_DEFAULT=1` can still wake `krushi-infer`.** Treat as cost risk (P4).
4. “Where is `app/` / `mini/models`?” → **`apps/farmer_client_app/` and `core/`.**

---

## 13. Unused (or not-on-prod) but **better** — keep and reuse

Do **not** delete these because they are “unused.” They are the better implementation. The plan is to **promote** them, not archive them.

| Better thing | Worse twin still in the way | Why keep | How to use it |
|---|---|---|---|
| `apps/krushiverse_chat_app` (Node P0–P4) | `deploy/gateway/index.js` (`cors *`, demo key); leftover Function `api` (no Auth) | Auth required, App Check hook, free-tier, injection filter, honest skill cards (`edge-agri-card`), Open-Meteo, tests | **Already prod.** Finish P2–P6. Delete twins after. |
| `factory/server_hardened.py` | `factory/server.py` | Secret boot guard, no wildcard CORS, production refuse-changeme | **This is the infer image.** Do not “clean up” by deleting it. Quarantine `server.py`. |
| `factory/weather_service.py` | `apps/farmer_client_app/live_feeds/weather_feed.py` | Real Open-Meteo + MH geocode | **Promote** into every weather path (H1). |
| Node `lib/p4_anchors.js` + `fastPathMeta` | Python `anchor_critical_agri_facts` (silent, `neural_used: true`) | Cards are **labeled** `neural: false` | Keep Node cards. Make Python match that contract (H2). Do not delete Python cards until meta is honest — they are the product for 20 queries. |
| `factory/eval_bulk30_neural.py` + `is_honest_model_eval` | `API_INTEGRATION_TEST_REPORT.md`, `eval_sft_report.json` 100%, Phase E after anchors | Only harness that admits 0% crop hit | **Promote to the promote-gate.** Fix `overall_pass` so it cannot ignore `content_pass`. |
| `factory/registry/` + `MODEL_REGISTRY.json` | `core/models/VERSION_REGISTRY.json`, scattered LATEST json | Single production pointer | Keep. Point it at a **portable artifact**, not a gitignored path. |
| `core/models/v3_18M_pro.py` | `core/model.py`, legacy MiniLM | What actually trains/serves | Keep. Quarantine the other class. |
| `apps/krushiverse_chat_app/web` Vite (`App.tsx`, WeatherCard, Auth) | `index.source.html` + `chat-app.jsx` CDN | Same-origin `/api`, no in-browser Babel | **Keep Vite.** Delete CDN after X5. |
| `apps/krushiverse_marketing` | Random HTML in `docs/` and `deploy/firebase/public` hand-edits | Real www site | **Keep.** Build → `deploy/firebase/public`. |
| `apps/farmer_client_app/ui/web` dashboard | Streamlit `ui/streamlit/dashboard.py` | Planned `dashboard.aikrushimitra.in` | **Keep.** Do not deploy until Hosting target exists. Streamlit stays operator-only. |
| `apps/farmer_client_app` FastAPI (planner, RAG, vision flags) | None as prod chat | Farmer proxy is **off** (`FARMER_PROXY_ENABLED=false`) — correct for cost | **Keep** as future dashboard + optional proxy. Do not wire it on by default. |
| `opendata_client.py` (`mode=fallback` + reason) | Template market ₹ in `core/inference/fallback.py` | Honest live-or-not | Keep client. Delete invented ₹ fallback. |
| `disease_classifier.py` honest `is_neural_cv: false` | README “Vision AI” | Code tells the truth | Keep classifier. Fix copy. |
| `scripts/release_chat_prod.ps1` | Ad-hoc gcloud one-liners in 4 docs | One command: tests + Vite + Cloud Run + Hosting | **Keep. Canonical ship path.** Add `test:p3`. |
| `apps/krushiverse_chat_app/test/test_p0…p4.mjs` | Root markdown “30/30 PASS” | Real unit tests | **Keep.** Make release fail on them (p3 is missing from the script today). |
| `factory/CANONICAL.md` | README directory tree | Describes the real 7-dir layout | **Keep. Link from root README.** |
| `docs/REFACTOR_PLAN.md` | PROJECT_OVERVIEW “flagship” fiction | Measured LOC, import cycles, firebase factory copy | **Keep. Execute A1–A3 from it.** |
| `docs/PRODUCT_SURFACES.md` | Three conflicting architecture intros | www vs chat vs planned dashboard | **Keep.** |
| `mini/__init__.py` shim | Remaining `from mini` imports | Prevents import breakage | **Keep until grep is clean**, then delete. |

**Do not “clean” by flattening these into the worse twin.** If disk pressure is the issue, archive the *worse* file.

---

## 14. Production review — `apps/krushiverse_chat_app`

This is the **only farmer-facing product** that is deployed.

### 14.1 What is live (repo evidence, 2026-08-13)

```
Browser  https://chat.aikrushimitra.in
   → Firebase Hosting site aikrushimitra-chat
        public = deploy/firebase/public-chat   (Vite build)
        /api/**  /health  /ready  → Cloud Run krushi-api-node (asia-south1)
   → Node gateway  apps/krushiverse_chat_app
        Auth (Firebase ID token required)
        App Check (code ready, default OFF)
        Rate limit + Firestore free tier (30/day)
        Fast paths: identity, greeting, Open-Meteo weather, scheme, market
        Phase F skill cards (labeled edge-agri-card)
        Farmer proxy OFF
        Last: POST {PYTHON_INFER_URL}/infer   (krushi-infer, NEURAL_DEFAULT=1)
```

| Artifact | Value |
|---|---|
| `RELEASE_LATEST.json` | version **2.0.0**, revision **`krushi-api-node-00004-5bb`**, `released_at_utc: 2026-08-13T10:30:00Z` |
| `.firebaserc` | `www` → `aikrushimitrav1`, `chat` → `aikrushimitra-chat` |
| `firebase.json` chat rewrites | `run.serviceId = krushi-api-node` |
| Marketing | `apps/krushiverse_marketing` → Hosting `www` → `aikrushimitra.in` |
| Function `api` | Still packaged in `firebase.json` `functions` — **not** on the chat rewrite |

Older docs (Aug 3) that say “Function is primary” are **wrong for this branch**. Follow `RELEASE.md`.

### 14.2 What is good (do not regress)

- Production refuses `changeme` secrets (`lib/p0_guards.js`).
- CORS allowlist (no `*`).
- `/api/chat` requires `Authorization: Bearer` (401 otherwise). UI throws if the token is missing (`web/src/lib/api.ts:72`).
- Weather is Open-Meteo on the Node path (not the fake farmer feed).
- Skill cards are **honest** (`neural: false`, `model_name: "edge-agri-card"`).
- Degenerate neural answers are rejected and replaced (`isDegenerateNeuralAnswer`).
- `force_infer` is admin-only.
- `FARMER_PROXY_ENABLED` default false (cost).
- Free-tier counter (Firestore + memory fallback).
- Injection blocklist on the Node path.
- Helmet + Hosting security headers + CSP on `index.html`.
- Unit tests p0–p4; release script runs p0, p1, p2, p4.
- Dockerfile: node:20-slim, `npm ci --omit=dev`, HEALTHCHECK, non-root user.
- Vite outDir is exactly the Hosting public folder.

### 14.3 Gaps / bugs on the live chat path

| ID | Severity | Finding | Fix |
|---|---|---|---|
| CH-1 | **High** | App Check is **off** unless `ENABLE_APP_CHECK`/`ENABLE_RECAPTCHA` is set. Startup only logs a warning (`index.js:1824`). Anyone with a stolen/forged flow still needs a Firebase user, but bots can mint anonymous users if Anonymous auth is on. | P2: enable App Check + reCAPTCHA Enterprise; fail closed in `NODE_ENV=production`. |
| CH-2 | **High** | `NEURAL_DEFAULT=1` in `release_chat_prod.ps1` means every agri miss after cards **wakes `krushi-infer`** (torch, 2 Gi, bill). Honest neural quality is ~0% crop hit. | P4: ship `NEURAL_DEFAULT=0` until `content_pass` is real. Cards + “ask a clearer crop question” is better than garbage tokens. |
| CH-3 | **High** | Dual backend still exists. Function `api` has **no Firebase Auth** (`PROD_CHAT_SECURITY` C1). If Hosting is ever pointed back, or the Function URL is public, the cheap/unauth path returns. | P3: un-deploy Function; remove `functions` block or pin it disabled. |
| CH-4 | **Med** | Helmet CSP still allows `'unsafe-eval'` + `cdn.tailwindcss.com` + `unpkg.com` “for Babel in-browser” (`index.js:142–148`). Vite UI does not need this. Hosting CSP on `index.html` is tighter. | P5: align Node Helmet with Hosting CSP. |
| CH-5 | **Med** | `express.json({ limit: "10mb" })` while UI caps 2000 chars. Cost/DoS on the gateway. | Drop to 32kb. |
| CH-6 | **Med** | Release script **skips `test:p3`** (free-tier). | Add it. |
| CH-7 | **Med** | Vite dev proxy default target is `https://aikrushimitrav1.web.app` (`vite.config.ts:10`) — that is the **www/Function-era host**, not `krushi-api-node`. Local review can hit the wrong API. | Default proxy to `http://127.0.0.1:3000` or `https://chat.aikrushimitra.in`. |
| CH-8 | **Med** | Python infer is called with `force_neural: true` (`index.js:1246`). Python **still** runs silent fact-card overwrite. Node already had a labeled card; infer may return a silent card tagged neural. | After H2, Node should trust infer meta; do not send `force_neural` unless admin. |
| CH-9 | **Low** | Two UI sources: Vite (`main.tsx` → `App.tsx`) vs CDN (`index.source.html` + `chat-app.jsx`). Easy to ship the wrong one if someone runs `npm run build:ui`. | X5: delete CDN path. |
| CH-10 | **Low** | `getRuntimeInfo().version` is the string `"hyper-premium-ultra-v1"`, not `package.json` `2.0.0`. | Wire `import.meta.env` from package version. |
| CH-11 | **Low** | Hindi is in the UI language switch; model/SFT Hindi is ~0. | Product copy: MR/EN first until C5. |
| CH-12 | **Info** | `PENDING_MODEL_PROD_DEPLOY` still the right doc for **weights**. Do not bake `.pt` into Functions or the Node image. | Phase-2 only. |

### 14.4 Chat UI notes (Vite)

- Real components: `WeatherCard`, `AuthModal`/`LoginPage`, `PremiumAnswer`, settings, session menu.
- Same-origin `/api` in prod (Hosting rewrite) — good.
- Timeout 25s UI vs 55s infer — UI may abort first; show a clearer “model busy” than a generic timeout.
- `isLocalReviewMode` can send `Bearer local-review` — must stay **local-host + flag** (already gated). Never enable in the Hosting build.

---

## 15. Firebase / Cloud Run plan for production chat

**Source of truth for how to ship:** `apps/krushiverse_chat_app/RELEASE.md` + `scripts/release_chat_prod.ps1`.  
**Source of truth for hosts:** `docs/PRODUCT_SURFACES.md` + `.firebaserc`.  
**This section** is the execution plan on top of that, including cleanup of the leftover Function and when (not) to turn neural on.

### 15.1 Target topology (keep)

```
aikrushimitra.in / www     Hosting target www
                           public = deploy/firebase/public
                           app    = apps/krushiverse_marketing

chat.aikrushimitra.in      Hosting target chat
                           public = deploy/firebase/public-chat
                           /api/** /health /ready → Cloud Run krushi-api-node
                           app    = apps/krushiverse_chat_app

krushi-api-node            Cloud Run, asia-south1
                           512Mi / 1 CPU / min=0 / max=10 / concurrency 80
                           NODE_ENV=production
                           secrets: INTERNAL_KEY, ADMIN_SECRET
                           FARMER_PROXY_ENABLED=false
                           NEURAL_DEFAULT=0          ← change from today’s 1
                           ENABLE_APP_CHECK=true     ← new

krushi-infer               Cloud Run, private
                           factory.server_hardened
                           min=0, no .pt in git
                           called only if NEURAL_DEFAULT=1 or admin force_infer
                           Phase-2 product, not the default chat path

Function api               UNDEPLOY after soak
```

**Do not:** min-instances ≥ 1, bake `.pt` into Functions or Node, deploy `qa_eval_app`, commit lake/jsonl/pt.

### 15.2 Ship checklist (every chat release)

```powershell
.\scripts\release_chat_prod.ps1
# optional: -Bump patch
```

Must do, in order:

1. `npm run test:p0` … `test:p4` (add p3).
2. `apps/krushiverse_chat_app/web` `npm run build` → `deploy/firebase/public-chat`.
3. `gcloud run deploy krushi-api-node --source apps/krushiverse_chat_app` with secrets from Secret Manager (never `.env` in the image).
4. `firebase deploy --only hosting:chat --project aikrushimitrav1`.
5. Write `RELEASE_LATEST.json` (script already does).
6. Smoke:
   - `GET https://chat.aikrushimitra.in/health` → Node version, not Function.
   - Unauth `POST /api/chat` → 401.
   - Logged-in weather query → Open-Meteo card, `neural: false`.
   - Logged-in cotton drip query → `edge-agri-card`, not infer.
   - Confirm response header / body `gateway_version` = package.json.

Marketing www is a **separate** deploy: `apps/krushiverse_marketing` build then `firebase deploy --only hosting:www`.

### 15.3 Week-1 prod chat tasks (Phase CH)

| # | Task | Risk if skipped |
|---|---|---|
| 1 | Curl prod `/health` and record whether rewrite is Node (expected) or Function (stale Hosting) | Shipping against the wrong backend |
| 2 | Set `ENABLE_APP_CHECK=true` + UI `VITE_ENABLE_APPCHECK` + reCAPTCHA site key; redeploy Node + Hosting | Bot cost on `/api/chat` |
| 3 | Redeploy Node with `NEURAL_DEFAULT=0` | Idle `krushi-infer` bill + bad answers |
| 4 | Confirm Function `api` URL: if still public, add Auth or delete | Dual-backend hole |
| 5 | After 7 days of logs showing Hosting → Node only, `firebase functions:delete api` and drop `firebase.json` functions **or** leave a stub 410 | Confusion + surprise bill |
| 6 | Delete CDN UI + Helmet unsafe-eval | XSS / wrong build |
| 7 | Body limit 32kb; proxy Vite to local 3000 | DoS / wrong-env testing |
| 8 | Rewrite `docs/README.md` + stamp COST_OPTIMIZED / PROD_CHAT_SECURITY as superseded | Next agent deploys Function again |

### 15.4 Phase-2 neural (do not do in week 1)

Only after §10 eval contract is green **and** an explicit “turn neural on” decision:

1. Upload `checkpoint_sft_final.pt` + gold tokenizer to GCS (lifecycle already sketched in `deploy/gcs-lifecycle-30d.json`).
2. Cloud Run `krushi-infer` from `factory.server_hardened`, download weights at start, `ENV=production`, internal ingress, `INTERNAL_KEY` required.
3. Point `PYTHON_INFER_URL` at it.
4. Canary: `NEURAL_DEFAULT=1` for 5% or admin-only `force_infer`.
5. Watch: p95, OOM, card-vs-neural ratio, `content_pass` on a 30-query canary.
6. Rollback = set `NEURAL_DEFAULT=0` (cards stay up). **Do not** roll Hosting back to Function `api`.

### 15.5 Cost guardrails (keep from the Aug-3 handoff)

These are still correct even though the API moved to Node:

- `min-instances=0` on Node and infer.
- No torch on the gateway image (Node is already torch-free).
- No `.pt` in Hosting or Functions packages (`firebase.json` already ignores `**/*.pt`).
- Skill cards and Open-Meteo take the majority of QPS.
- Free-tier 30/day/uid stays on.
- Budget alert (still pending in `PENDING_AND_NEXT_PLAN`) — do that when archiving that doc.

---

*End of Grok review. Next concrete steps: (1) Phase 0 H1–H8 honesty, (2) Phase C0 archive stale docs and delete only proven junk, (3) Phase CH confirm Node health on chat.aikrushimitra.in and turn App Check on. Do not delete unused-but-better code in §13.*
