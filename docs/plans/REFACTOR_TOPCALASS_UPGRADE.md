# KrushiVerse-AI — Architecture Review & Module-Wise Refactor Plan (v3 18M Pro)

> Status: **Plan** · Branch: `feature/refactor-KrushiVerse-ai`
> Based on live code audit (2026-08) — `core/`, `factory/`, `apps/`, `deploy/`, `mini/`, `tests/`
> Aligns with the existing decision lock `docs/plans/MWF_DECISION_LOCK.md` and `core/LIBRARY.md`.

---

## 0. Executive Summary

**KrushiVerse-AI is a sophisticated, genuinely working agentic agriculture platform** (Marathi-first):
FastAPI neural inference (`core/inference/standalone_generator.py` → `MiniLMPro` 18M), a hardened
internal API (`factory/server_hardened.py`), a Node security gateway, Firebase Gen-2 edge chat,
a data lake, a KG-backed RAG engine, predictive models, and a training pipeline all exist and pass
real tests.

**The problem is not capability — it is accretion.** The repo carries ~707 tracked files with
**four parallel model definitions, three KG builders, ~four RAG engines, two FastAPI servers,
two Dockerfiles, a phantom `app.*` package, and a shadowed `core/orchestrator.py`**. Most of this
is *reachable but dead* or *duplicated with drift*. The intended design
(`core` = passive library, `factory` = only autonomous builder, `apps` = product, `deploy` = infra)
is already documented but the **code does not consistently follow it**.

This plan is a **module-wise separation + top-class architecture + next-level upgrade** that closes
the gap between intent and reality without destroying working capabilities.

---

## 2. How The App Actually Works Today (verified)

### Production serving topology (deployed)
```
Browser / mobile
   └─ Firebase Hosting (www, chat)                       [deploy/firebase/public*, firebase.json]
        ├─ chat → clearslash rewrite → Cloud Run  krushi-api-node (Node gateway)   [deploy/gateway/index.js]
        │        → POST /infer (X-Internal-Key) → Cloud Run krushi-infer (FastAPI)  [factory/server_hardened.py]
        │              → StandaloneModelGenerator ← factory.registry production SFT
        │              → product_router / weather_service / TTLCache
        └─ chat → Firebase Gen-2 python Function (edge, no torch)                  [deploy/firebase/functions/main.py]
                 → flags/RAG (flagship_rag) → optional neural proxied to krushi-infer
```

### Training topology (the "factory")
```
factory.planner (TASK_DAG) → factory.workers (training_worker, sft_worker, …)
   factory/pretrain_18M_pro.py + factory/sft_18M_pro.py  → factory/checkpoints/**
   → factory.registry.MODEL_REGISTRY.json (official pointer)
   → core/models/v3_18M_pro.py build_18M_pro_model (CANONICAL arch) + _arch_fingerprint
```

### The tools used (work)
- **Serving:** `factory/server_hardened.py` (deployed, hardened, internal-only, key-guarded).
- **Model:** `core/models/v3_18M_pro.py` `MiniLMPro` — 18M, GQA, RoPE, SwiGLU, weight-tied. **CANONICAL.**
- **Inference:** `core/inference/standalone_generator.py`.
- **Routing:** `core/inference/product_router.py` (+ `factory/weather_service.py`).
- **Registry:** `factory/registry/` → `resolve_checkpoint`, `MODEL_REGISTRY.json`.
- **Edge RAG:** `factory/rag/flagship_rag.py` (JSON inverted-index; no vector DB).
- **Training:** `factory/pretrain_18M_pro.py`, `factory/sft_18M_pro.py`.
- **Contracts:** `core/contracts.py`.

---

## 3. Critical Findings (what must eventually be cleaned up)

### P1 — Real production hazards
1. **Phantom `app.*` package.** No `app/` directory exists. `tests/conftest.py` patches
   `sys.modules['app'] → apps.farmer_client_app`. Yet ~50 files do `import app.…`
   (`core/inference/fallback.py`, `factory/server.py`, `core/lake/ingest.py`, legacy sprints).
   Any non-test runtime path that imports `app.*` **crashes.**
2. **Deployed server is non-RAG.** `server_hardened.py /infer` never calls FlagshipRAG,
   HybridSearch, or GraphRAG — it is neural-only + weather + scripted. The RAG the docs brag about
   only runs on the Firebase edge. **Two different answers for the same question** possible (edge
   RAG vs Cloud-Run neural). This is a consistency and a refactor-risk finding.
3. **Dual FastAPI servers:** `factory/server.py` (CORS=*, Swagger on, unguarded `/eval_bulk`,
   broken `app.` import) is gitignored but still referenced by `run.sh` and `apps/farmer_client_app/main.py:1031`.
   `factory/server_hardened.py` is the deployed one. The legacy server is a **footgun**.
4. **Two near-identical Dockerfiles** (root + `deploy/docker/Dockerfile`, byte-identical); two
   near-identical `.dockerignore`/`.gcloudignore`. Single source wins.
5. **`mini/` is a sys-metapath shim** redirecting `mini.* → core.*`. It allows aging/tests to
   import old paths, but keeps legacy imports valid forever. Must be progressively retired.

### 3.2 — Data & pipeline integrity
6. **Tokenizer drift:** `config/registry/manifest` all declare gold tokenizer `v3-8k-gold` = vocab
   **8192**, but `tok_8k_unigram.vocab` has only **3506** pieces. Embed dim 8192 → ~4686 unused rows.
   Pretrain (`corpus.py::_resolve_sp_model`) fails to resolve gold SP and **silently falls back to a
   word-frequency tokenizer**; SFT/inference use the real SP gold model. **Pretrain vs SFT use
   different tokenizers today.**
7. **Checkpoint/tokenizer paths hardcoded in ~8 files** (`factory/checkpoints/v3_18M_pro{,_sft}`,
   `core/tokenizer/v3-8k-gold/tok_8k_unigram.model`) across `sft_18M_pro.py`, `pretrain`*, `manifest.py`,
   `registry`, `standalone_generator`, plus a dangling `mini/tokenizer/...` and `artifacts/tok_8k_unigram.model`.
8. **Same 18M hyperpars defined in ≥5 places** (`v3_18M_pro.py`, `core/model.py`,
   `core/models/model.py` re-export, `config.py`, `factory/{pretrain,sft}`). `config.json` params
   don't sum to `approx_params` (16.27M actually vs 18.12M declared — the model is **not** 18.12M).

### 3.3 — Layering violation / circular deps
9. Five `core.*` files import `factory.*` (core is supposed to be the passive bottom layer):
   - `core/kg/builder.py:24` → `factory.state`
   - `core/inference/standalone_generator.py:26,32` → `factory.state`, `factory.registry`
   - `core/inference/product_router.py:262` → `factory.weather_service`
   - `core/tokenizer/train.py:764` → `factory.state`
   - `core/workers/synthetic_pro.py:24` → `factory.state`
   Works today (function-scoped imports) but is the **#1 blocker for making `core` a clean library**.

### 3.4 — Parallel / dead code
10. **Duplicate arch:** `core/model.py` (`MiniLMPro`/`ProConfig`) vs `core/models/v3_18M_pro.py`.
    `core/model.py` reachable only via orphaned `core/workers/training.py` + shadowed `core/orchestrator.py`.
11. `core/orchestrator.py` (file) is **shadowed** by `core/orchestrator/` (package) — dead file.
12. **3 KG builders:** `core/kg/builder.py`, `core/lake/kg_build.py`, `core/workers/kg_build.py`.
13. **RAG data duplicated 4×** (`agri_rag_db.json`, `flagship_rag_db_3500.json`, …):
    `factory/rag/db/`, `factory/data/rag/`, `deploy/firebase/functions/factory/{rag/db,data/rag}/`.
    `flagship_rag.py` duplicated into Firebase functions package.
14. **`app.*` originated worker split:** reports say workers live in `mini/workers`, `factory/workers`,
    `app/workers` — a maintenance headache (MWF_WORKER_CONSOLIDATION.md already flags it).

---

## 4. Target — Top-Class Architecture

### 4.1 Directory contract (revise `MWF_LAYOUT.md`, then make code match)

```
KrushiVerse-AI/
├── apps/                         # PRODUCT ONLY (each app = own FastAPI/port; no ML internals)
│   ├── farmer_client_api/        # (renamed from farmer_client_app) FastAPI: chat, agents, RAG, UI
│   ├── krushiverse_chat_app/     # Node public gateway (only public edge)
│   ├── qa_eval_app/
│   └── pipeline_monitor_app/
├── core/                         # SHARED LIBRARY (bottom layer, imports NOTHING from factory/apps)
│   ├── models/                   # MiniLMPro (CANONICAL only) + MIN into contracts.py
│   ├── tokenizer/                # Tokenizer abstraction + runners
│   ├── contracts.py              # Pydantic schemas
│   ├── lake/  inference/  eval/  taxonomy/  paths.py
│   └── LIBRARY.md
├── factory/                      # ONLY autonomous training/ops (imports core, never apps)
│   ├── planner.py  workers/  learning/  registry/  checkpoints/
│   ├── server_hardened.py  (the ONE FastAPI infer server)
│   ├── rag/                      # flagship_rag single copy
│   └── CANONICAL.md
├── deploy/                       # infra: gateway/, docker/Dockerfile, firebase/
├── configs/                      # one canonical config + schema
├── artifacts/ data/ docs/ scripts/ tests/
└── mini/                         # DEPRECATED shim → core (remove over time)
```

### 4.2 Dependency rules (enforced, then CI-gated)
```
Apps ──┬──> factory ──> core
       └──> core
factory ──> core            # factory NEVER imports apps, core never imports factory
core      ─▶ nothing from factory/apps
deploy    ─▶ runtime import of factory.server_hardened:app, argparse core only
tests     ──> per-layer; the `app` phantom alias is REMOVED (import real paths)
```
Enforcement: a `scripts/check_deps.py` (or ruff/isort section) fails on
`core.*.<anything>.import factory` and on any `import app` / `import mini` outside tests.

### 4.3 Target data/config topology
- **One source of truth hyperparms:** `configs/config_v3_18M_pro.json` → loaded by a single
  `core/models/config.py:load_config()` (no per-file literals).
- **One registry:** `factory/registry/MODEL_REGISTRY.json` via `resolve_checkpoint()` only —
  all ckpt/tokenizer/config paths come from it, never hardcoded.
- **One tokenizer contract:** `resolved_tokenizer()` returns `(sp model, vocab, pad/bos/eos ids)`.
  Fix the 3506-vs-8192 gap and the pretrain/SFT tokenizer mismatch.
- **One RAG instance** (see §6): flagship gap/degradation at edge stays RAG-agnostic.

---

## 5. Refactor Plan — Module-Wise, Ordered (Fix-Loud → Consolidate → Lock-Layer)

Each step is a committable unit on the current feature branch. Preserve tests green after each.

### Phase R1 — Kill the footguns (no behavior change)
1. Delete the shadowed duplicate `core/orchestrator.py` (file) — package `core/orchestrator/` wins.
2. Delete `core/workers/{training.py, quant.py}` (they rely on `core/model.py` dup arch); route
   `factory/workers/*` as the only trainer adapters.
3. Remove/scrub `factory/workers/training.py`'s `core.model` import → point to `core.models.v3_18M_pro`.
   **Commit**: `R1 — remove dead core.orchestrator file + orphan v3 workers (fix).`

### Phase R2 — Single Docker build
- Keep **one** `Dockerfile` at repo root; delete the duplicated `deploy/docker/Dockerfile` (byte-identical).
  Provide config for the docker build context via `configs/` + `.dockerignore` only.
- Single `.dockerignore`; single `.gcloudignore`.
- Fix `factory/server.py`?? — **do NOT fix it, retire it.** Point `factory.server_hardened:app`
  as the only entrypoint; remove `apps/farmer_client_app/main.py:1031` legacy server import and
  `run.sh`’s `app.main:app`. (`MWF_DECISION_LOCK.md` already mandates one server.)
- **Commit: “R2: single docker entrypoint + retire factory/server.py orphan (improvement).”**

### Phase R3 — Kill the `app` phantom + `mini` shim
1. In every real module, replace `from app.*` → `from apps.farmer_client_app.*` (and
   `factory.eval_app` → `apps.qa_eval_app`). Trie fire in `core/inference/{fallback,rag_wrap,agents_wrap}`,
   `core/lake/ingest.py`, `factory/qa_expert_tester.py`, `factory/data_ops/audit.py`, `factory/data_ops/enhance.py`.
2. Update `tests/conftest.py` to remove the `sys.modules['app']` patch; update v1_ client tests to
   import the real `apps/farmer_client_app` path (mechanical, scriptable).
3. Replace `import mini.*` → `import core.*` in legacy_sprints (tests only) and purge the `mini/` shim.
   **Commit per-top-level file. Gate: `pytest tests/module1_factory && tests/app1_client` green without conftest alias.**

### Phase R4 — Layering: stop `core` from importing `factory` (biggest structural win)
- Extract shared helpers to **`core/`** and make allowed imports explicit:
  - `factory.state.{atomic_write_json, utc_now}` → new `core/utils/io.py` (or `core/state.py`); update importers.
  - `core/kg/builder.py`, `core/tokenizer/train.py`, `core/workers/synthetic_pro.py` import the new `core` util.
  - `factory.registry.resolve_checkpoint` → `core/registry.py` (pure; reads yml file) importing
    `core` only; `factory/registry` becomes a thin adapter / re-export.
  - `core/inference/product_router` weather call → `factory.weather_service` stays (factory fine),
    but move the pure `_scan/canCenter/theta` helpers into core to keep only function-scoped.
- Result: `core/*` fully import-closable. **Commit: “core: make library self-contained — no factory/apps imports (refactor).” + gate**.
- Add `scripts/check_layers.py` to CI to prevent regression.

### Phase R5 — Consolidate models & config into one truth
1. Delete `core/model.py` (dup arch). Ensure `core/models/model.py` re-export is removed;
   every `MiniLMPro` reference (factory, server, tests) uses `core.models.v3_18M_pro`.
2. Single hyperparam loader: `core/models/config.py::load_config()` reading only `configs/config_v3_18M_pro.json`.
   Every module calls it; **no** `vocab=8192`, `block=1024`, `n_layer=12` literals in trainer/inference code.
3. Fix the numeric gap: config `approx_params` vs real redundedly; set it via `Model`.use/add_note.
4. Repair tokenizer: `core/tokenizer/resolved_tokenizer()` returns gold SP + the *real* vocab length;
   train SFT against that. Resolve `corpus._resolve_v_model` — make `prepare_pretrain_data` accept
   the real SP **or** the word tokenizer explicitly (no silent fallback). Re-tokenize corpus so trainings
   steps use an identical codepoint.
   **Commit: “models: single arch def + config-driven hyperpars + tokenizer harmonization (fix).”**
   Gate: `tests/module1_factory/test_phase4_tokenizer_corpus.py`, `test_phase6_pretrain.py` (subset-only — 
   full run >5 min).

### Phase R6 — Consolidate the RAG + consistency layer
1. **One canonical RAG:** choose **`factory/rag/flagship_rag.py`** as the production engine
   (deployed edge already uses it, no vector DB = cheap). All server/app consumers forward — RAG.
2. Dedup data: `factory/rag/db/*.json` is the source; `factory/data/rag/` + both
   `deploy/firebase/…/factory/…` copies become a **build output** (synced by one script) or removed.
   The `flagship_rag.py` copy in functions should import from a shipped-but-frozen package.
3. Add a **consistency test**: given 30 golden queries, edge-flagship answer vs
   server-neural answer must both satisfy a minimum faithfulness/coverage gate (so we
   defeat the “two answers” risk).
   **Commit**: `R6 — single RAG engine + dedup + consistency gate (refactor).`

### Phase R7 — Cleanup + governance guards
- Remove `deploy/firebase/functions/venv/` (Windows site-packages) from git (`.dockerignore` already drops it; add to `.gitignore`).
- Add `core/release/harness` gate calling Phase 1–6 fixtures. 
- Add a `scripts/refactor_check.sh` running: `check_deps.py`, import-smoke all entrypoints,
  `pytest tests/module1_factory` + `tests/app1_client`.
- Document the single-tokenizer/single-arch/single-server invariants in `CANONICAL.md`.

---

## 6. Next-Level Upgrade Plan (after consolidation, ≥ post-R4)

These are foundation upgrades that build on the stable core.

### 6.1 Model & training (18M → scale, on the same family)
- **Data-first (highest leverage):** the v2 postmortem (`ROOT_CAUSE.md`) proved $15M overfits on
  ~1.2M tokens. Grow the lake: 10–100M **real** Marathi agri tokens while consolidating; a 50M →
  100M → 300M sequence within family `kv-agri-18m` (see `core/release/scale_roadmap`).
- **Real gradient checkpointing** — currently a no-op flag (`layer._use_checkpoint=1` not honoured).
  Wire `torch.utils.checkpoint` in `v3_18M_pro.TransformerBlock.forward` (P0 from earlier audit).
- **LoRA/QLoRA path** (peft) is scaffolded — turn into eval'd-ordered fine-tun timeline.
- **Vocab from 8192 → the true gold size** and improve out-of-vocab coverage; add `unk` handling so
  `pad=0,bos=2,eos=3` are stable. Then consider 16k Marathi+hi+en vocab.

### 6.2 Serving & edge
- **Versioned, reproducible predict:** wrap checkpoint load in a Safetensors-plus-manifest output;
  keep the fail-loud strict loading (already added in commit 164a52d1).
- **Async + batching:** token-budgeted generation with streaming SSE from the Node gateway;
  preserve the TTLCache in `server_hardened`.
- **Hybrid first-class RAG at serve:** after Phase 6, add vector indexing behind `flagship_rag`
  (BGE-M3 dense + BM25, RRF) in a separate `core/rag/vector.py`; load it lazily behind a feature flag.
- **Model server** (not app server): run vLLM/TorchServe for the 18M — lightweight enough for
  FastAPI to call out over HTTP. This is the "server vs model-service" pattern upgrade.

### 6.3 MLOps / Autonomy
- **`factory/registry` becoming a real versioned catalog** with a `(model, data, config, tokenizer)`
  tag tuple, promotion gating, canary eval rollout (`factory/workers/deploy_worker.py` already exists).
- **Continuous eval/safety gate** (like `ContinuousSftWorker` worker) already exists → wire into a
  nightly run with the golden `.json` sets; gate production promotion.
- **Observability:** OpenTelemetry traces across gateway→server→model→RAG; structured logs keyed by
  `request_id`; latency/cost/feedback dashboards (Node gateway already has LRU + rate limit —
  expose metrics).

### 6.4 Deployment
- **GitHub Actions CI/CD** (repo has `.github/`): auto-format (ruff/black), lint, `check_deps.py`,
  layer tests; build + push images; cloud run + functions deploy on tags.
- **Remove the committed Firebase `functions/venv/`**; use `cloudbuild.yaml` build steps, never a
  committed `venv`.
- **Cost-lock:** adopt `deploy/gcs-lifecycle-30d.json`; add immutable-tag buckets for releases.

---

## 7. Suggested Execution Order + Commit Stick

| Step | Area | Type | Scope | Suggested commits |
|---|---|---|---|---|
| R1 | dead code | fix | delete orphan file + workers |`R1: remove dead core.orchestrator + orphans` |
| R2 | infra | fix | single Docker + retire legacy server |`R2: single docker entrypoint` |
| R3 | imports | fix | `app.*`→`apps.*`; drop mini shim; remove conftest alias |multiple commits per top-level |
| R4 | layering | refactor | core self-contained (no factory imports) |`core: self-contained library` |
| R5 | models | fix | single arch/config + tokenizer harmonize |`models: single arch + config` |
| R6 | rag | refactor | single engine + dedup + consistency |`R6: single RAG engine` |
| R7 | governance | new | dep-guard + refactor-check + banner |`ci: add layer-guard` |

Suggested real **phase order** (deploy-keeper-friendly):
1. R2 (`single docker`) — non-risk deploy win.
2. R4 layers — the sink that unlocks everything (safe, green each).
3. R6 RAG + consistency test (fix the two-answers bug).
4. R3 app-phantom (largest edit; do after R4 so `core` can’t pull apps).
5. R5 arch/tokenizer (validated later, can be slower).
6. Then the 6.x upgrades.

---

## 8. Risks & Guardrails

- **Token mirroring:** R3 touches ~60 files; do mechanically with an automated script + overminimize.
- **Pretrain/SFT mismatch:** after R5 *must* retrain a small val run to prove `-> single tokenizer`
  (FIX_VALIDATION.md pattern) — do not blind-promote.
- **No overt full-suite regression:** some tests (`test_phase6_pretrain`,`test_phase7_sft`) require
  GPU/VRAM and take >5 min; run the relevant subset, not the whole `tests/` (already the case).
- Keep a **`RUNBOOK`**: every commit must list the per-step test command.

---

## 9. What To Do Right Now (incremental, on this branch)

Given the last committed work (#2A fail-loud checkpoint), the next concrete, low-risk moves:

1. Apply **Phase R2** (single docker + retire legacy `factory/server.py`) — an immediate hardening
   win, tiny diff.
2. Apply **Phase R1** dead-code cleanup (orphan `core/orchestrator.py`, orphan v3 workers).
3. Then **Phase R4** — build `core/state.py`, `core/registry.py`, detach `core` from `factory`.
4. Keep hanging a `test_consistency` for RAG answers.

Nice rewards: each is a committed increment on `feature/refactor-KrushiVerse-ai`.

---

### Appendix A — Layer-purity check to enforce
```
forbidden:
  core -> factory
  core -> apps
  factory -> apps
allowed:
  apps -> factory -> core
  factory -> core
  core -> python stdlib/vendors
```
### Appendix B — Test-cmd quick list
- Layer imp: `scripts/check_deps.py`
- Core smoke: `python -m compileall -q core` + `pytest tests/core`
- Factory: `pytest tests/module1_factory -q -x` (exclude GPU)
- Apps: `pytest tests/app1_client -q`
- Post-run: revert test-generated json artifacts (known behavior).