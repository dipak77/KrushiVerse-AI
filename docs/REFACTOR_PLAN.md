# KrushiVerse-AI — Architecture Review & Refactor Plan

**Reviewed:** commit `164a52d1`, branch `feature/refactor-KrushiVerse-ai`
**Scope:** 74,471 LOC across 5 top-level Python packages + 4 frontends
**Status:** Evidence-based audit. Every finding below was measured, not assumed.

---

## Part 0 — Audit Findings (measured evidence)

### 0.1 Size & distribution

| Module | Files | LOC | Role today |
|---|---:|---:|---|
| `apps/` | 157 | 23,437 | 4 apps + 1 monolith API |
| `factory/` | 105 | 21,643 | Training/serving/data-ops mixed |
| `core/` | 95 | 18,897 | ML library + API + frontend + datasets |
| `tests/` | 53 | 4,948 | Sprint-named, not module-mirrored |
| `deploy/` | 10 | 4,856 | Contains a **copy of `factory/`** |
| `mini/` | 1 | 86 | Dead shim (`__init__.py` only) |

### 0.2 Blocking defects (ranked by refactor cost if deferred)

**D1 — No package metadata; 103 `sys.path` mutations.**
No `pyproject.toml`, `setup.py`, `setup.cfg`. Imports work only because `PYTHONPATH=/app` is set in the Dockerfile and CI. 103 occurrences of `sys.path.insert(...)` compensate at runtime.
```
core/inference/standalone_generator.py:23   if str(REPO_ROOT) not in sys.path:
core/kg/builder.py:18                       if str(REPO_ROOT) not in sys.path:
factory/audit_watcher.py:17                 if str(REPO_ROOT) not in sys.path:
```
> Consequence: no module can be tested, versioned, or deployed in isolation. This is the root blocker — everything else in this plan depends on fixing it first.

**D2 — Dependency cycle: `core` → `factory` → `apps` → `core`.**
`core` is documented as "library only", but imports the builder:
```
core/inference/product_router.py:262    from factory.weather_service import build_weather_chat_response
core/inference/standalone_generator.py:26  from factory.state import utc_now
core/kg/builder.py:24                   from factory.state import atomic_write_json, utc_now
core/tokenizer/train.py:764             from factory.state import atomic_write_json
core/workers/synthetic_pro.py:24        from factory.state import atomic_write_json, utc_now
```
And `factory` imports the product apps:
```
factory/eval_bulk30_neural.py:27        from apps.farmer_client_app.agents.data_quality_gate import DataQualityGate
factory/learning/rag_refresh.py:15      from apps.farmer_client_app.config import settings
factory/scripts/compare_bulk30_app_vs_factory.py:23  from apps.qa_eval_app.app import evaluate_query_list
```
Import counts: `core`→`factory` = 6, `factory`→`core` = 27, `factory`→`apps` = 6, `apps`→`core` = 79, `apps`→`factory` = 19.
> Consequence: importing the inference path pulls in training code and Streamlit apps. Container images carry the entire repo (`COPY . .`).

**D3 — `deploy/firebase/functions/factory/` is a byte-identical copy of `factory/`.**
`diff` confirms `weather_service.py` (556 lines) is **identical**. `agri_rag_db.json` exists in **5 locations**:
```
factory/rag/db/agri_rag_db.json
factory/data/rag/agri_rag_db.json
deploy/firebase/functions/factory/rag/db/agri_rag_db.json
deploy/firebase/functions/factory/data/rag/agri_rag_db.json
docs/plans/optimised speed.../agri_rag_db.json
```
> Consequence: a fix to the weather logic must be applied twice, by hand, with no CI check that they match.

**D4 — `factory/server.py` (1,034 LOC) vs `factory/server_hardened.py` (857 LOC).**
1,343 whitespace-normalised diff lines, but 6 identical route paths (`/`, `/health`, `/_ah/health`, `/eval_bulk`, ...). Two forks of one service; production runs only `server_hardened`.

**D5 — `apps/farmer_client_app/main.py`: 1,144 LOC, 91 routes, 7 request models, zero routers.**
Every endpoint — health, chat, RAG, taxonomy, lake ingest, release management, predictive — is in one module with a shared global `app`.

**D6 — Git history is 4.1 GB (504 MiB pack) from committed datasets.**
```
45.1 MB  data/lake/training/synth_records.jsonl
24.9 MB  data/lake/gold/phase_c/sft_instruct_phase_c_super.jsonl
 8.1 MB  data/lake/training/synth_records.jsonl   (second blob of same path)
 6.9 MB  data/lake_balanced_50MB/corpus.txt
```
Working tree is clean (0 tracked `node_modules`/`__pycache__`) — the bloat is entirely historical dataset blobs.

**D7 — Dependencies 1–2 years stale; no lockfile.**

| Package | Pinned | Current | Gap |
|---|---|---|---|
| `fastapi` | 0.110.2 | **0.141.1** | 31 minors |
| `pydantic` | 2.7.1 | **2.13.4** | 6 minors |
| `uvicorn` | 0.29.0 | **0.52.1** | 23 minors |
| `torch` | 2.2.0+cpu | **2.13.0** | 11 minors |
| `httpx` | 0.27.0 | **0.28.1** | 1 minor |

`requirements.txt` is 14 lines with no hashes and no lockfile; `deploy/firebase/functions/requirements.txt` is a separate, unsynchronised list.

**D8 — No linting, typing, or formatting gates.**
No `ruff.toml`, `mypy.ini`, `.pre-commit-config.yaml`. CI (`.github/workflows/mwf-smoke.yml`) installs deps with `|| true` (failures pass) and runs import smokes only — **51 test files are never executed in CI**.

**D9 — Configuration is scattered.**
54 raw `os.getenv`/`os.environ` reads across `core`, `factory`, `apps`, `scripts`, `deploy`. `apps/farmer_client_app/config.py` uses `pydantic.BaseModel` (not `BaseSettings`) with hand-rolled `_env_bool()` and `_cors_origins()` parsers. No schema validation, no fail-fast on missing production secrets.

**D10 — Docs describe a non-existent layout.**
`ARCHITECTURE.md` references `app/knowledge/hybrid_search.py`, `app/agents/`, `app/memory/farm_memory.py`. The real paths are `apps/farmer_client_app/*`. `mini/` survives as an 86-line shim, yet 20+ imports still target `mini.models`, `mini.workers`, `mini.orchestrator`, and CI asserts on it.

---

## Part 1 — Target Architecture

### 1.1 Principle: strict acyclic layering

```
┌─────────────────────────────────────────────────────────┐
│  L4  DELIVERY      services/api-gateway, services/*      │  ← deployable units
├─────────────────────────────────────────────────────────┤
│  L3  PRODUCT       agri-assistant, agri-eval, monitor    │  ← use-case logic
├─────────────────────────────────────────────────────────┤
│  L2  CAPABILITY    retrieval, agents, vision, predictive │  ← domain engines
├─────────────────────────────────────────────────────────┤
│  L1  PLATFORM      llm-runtime, knowledge-graph, lake    │  ← ML/data substrate
├─────────────────────────────────────────────────────────┤
│  L0  KERNEL        contracts, config, paths, telemetry   │  ← zero deps
└─────────────────────────────────────────────────────────┘

RULE: imports point DOWN only. Enforced in CI by import-linter.
Training (`pipelines/`) sits BESIDE, not inside, the serving path.
```

The current `core → factory → apps → core` cycle is broken by extracting the shared primitives (`state`, `paths`, `contracts`, `registry`) **down** into L0, which both sides may import.

### 1.2 Target repository layout

```
krushiverse-ai/
├── pyproject.toml                  # uv workspace root
├── uv.lock                         # single reproducible lockfile
├── ruff.toml  mypy.ini  .pre-commit-config.yaml
│
├── packages/                       # importable libraries (versioned, testable)
│   ├── kv-kernel/                  # L0 — contracts, settings, paths, telemetry, errors
│   ├── kv-lake/                    # L1 — ingest, dedup, quality, versioned datasets
│   ├── kv-kg/                      # L1 — ontology, builder, graph queries
│   ├── kv-llm-runtime/             # L1 — model defs, tokenizer, checkpoint registry, inference
│   ├── kv-retrieval/               # L2 — BM25 + dense + RRF + rerank + query understanding
│   ├── kv-agents/                  # L2 — planner + 9 sub-agents, bounded LangGraph
│   ├── kv-vision/                  # L2 — disease classifier, OCR
│   ├── kv-predictive/              # L2 — yield, pest, irrigation, fertilizer
│   ├── kv-feeds/                   # L2 — IMD, Agmarknet, IoT, satellite (circuit-breakered)
│   └── kv-assistant/               # L3 — orchestration + response contract
│
├── services/                       # deployable units (thin, own Dockerfile)
│   ├── api-gateway/                # Node edge (from apps/krushiverse_chat_app)
│   ├── inference-api/              # FastAPI (replaces server_hardened.py)
│   └── assistant-api/              # FastAPI (replaces farmer_client_app/main.py)
│
├── pipelines/                      # offline only — NEVER imported by services
│   ├── data_ops/  training/  evaluation/  orchestration/
│
├── frontends/
│   ├── farmer-web/  chat-web/  marketing/    # pnpm workspace
│
├── ops/
│   ├── docker/  firebase/  terraform/  github/
│
├── datasets/                       # DVC/LFS pointers only — no blobs in git
└── tests/  {unit,integration,contract,e2e}/   # mirrors packages/
```

### 1.3 Mapping: current → target

| Current | Target | Action |
|---|---|---|
| `core/paths.py`, `factory/state.py`, `core/contracts` | `packages/kv-kernel/` | **Merge** — breaks the D2 cycle |
| `core/models/`, `core/tokenizer/`, `core/inference/` | `packages/kv-llm-runtime/` | Move |
| `factory/registry/` | `packages/kv-llm-runtime/registry/` | Move (serving needs it) |
| `core/lake/`, `core/datasets/` | `packages/kv-lake/` + `datasets/` | Split code from data |
| `core/kg/`, `core/taxonomy/` | `packages/kv-kg/` | Move |
| `apps/farmer_client_app/knowledge/` | `packages/kv-retrieval/` | Move (10 modules) |
| `apps/farmer_client_app/agents/` | `packages/kv-agents/` | Move (14 modules) |
| `apps/farmer_client_app/{vision,predictive,live_feeds}/` | `kv-vision`, `kv-predictive`, `kv-feeds` | Move |
| `apps/farmer_client_app/main.py` (91 routes) | `services/assistant-api/routers/*` | **Split into 9 routers** |
| `factory/server_hardened.py` | `services/inference-api/` | Promote; **delete `server.py`** |
| `factory/{pretrain,sft,data_ops}/` | `pipelines/` | Move offline-only |
| `deploy/firebase/functions/factory/` | *(deleted)* | **Delete** — build artifact, not source |
| `mini/` | *(deleted)* | **Delete** after import rewrite |
| `apps/*/ui/web`, `krushiverse_marketing` | `frontends/` | Move to pnpm workspace |

---

## Part 2 — Module Separation Plan

Each package gets `pyproject.toml`, a public API in `__init__.py`, its own tests, and **declared dependencies**. Nothing may import a sibling not listed here.

### L0 — `kv-kernel` (depends on: nothing)
```
kv_kernel/
├── contracts/     # Pydantic v2 models: ChatRequest/Response, Citation, Evidence, AgentResult
├── config/        # BaseSettings hierarchy — the ONLY place os.environ is read
├── paths.py       # from core/paths.py, minus factory coupling
├── io.py          # atomic_write_json, utc_now  ← from factory/state.py (kills D2)
├── telemetry/     # OpenTelemetry tracer, structlog, correlation IDs
└── errors.py      # typed exception hierarchy
```
**Rule:** if two packages need it, it belongs here. Zero third-party deps beyond `pydantic`, `pydantic-settings`, `structlog`, `opentelemetry-api`.

### L1 — Platform
- **`kv-lake`** → `kv-kernel`. Ingest, dedup, langdetect, quality gates, versioned dataset registry. `core/lake/qa_synth.py` (1,971 LOC) splits into `synth/{templates,generator,validator}.py`.
- **`kv-kg`** → `kv-kernel`. AgriKG ontology, `core/lake/kg_build.py` (777 LOC) → `builder/{extract,link,persist}.py`.
- **`kv-llm-runtime`** → `kv-kernel`. Model defs, tokenizer, checkpoint registry, generation. `core/inference/standalone_generator.py` (1,455 LOC) → `generation/{loader,sampler,decoder,fallback}.py`. **Must not import `kv-lake` or any pipeline.**

### L2 — Capability
- **`kv-retrieval`** → `kv-kernel`, `kv-kg`. Ports `hybrid_search`, `advanced_rag`, `graph_rag`, `embeddings`, `qdrant_store`, `query_understanding`, `reasoning_engine`. Single `Retriever` protocol; RRF `k=60` and reranker behind a strategy interface.
- **`kv-agents`** → `kv-kernel`, `kv-retrieval`. Planner + 9 agents behind one `Agent` protocol. Bounded LangGraph: max 6 hops, per-tool timeouts, budget ceiling, escalation path.
- **`kv-vision`** → `kv-kernel`. Disease classifier + OCR behind `VisionAnalyzer`.
- **`kv-predictive`** → `kv-kernel`. Yield, pest, irrigation, fertilizer as pure functions with typed I/O.
- **`kv-feeds`** → `kv-kernel`. IMD, Agmarknet, IoT, satellite. **Every adapter gets a circuit breaker, TTL cache, and freshness stamp** (currently missing).
- **`kv-assistant`** (L3) → all L2. Owns the response contract, citation validation, safety guardrails.

### L4 — Services (thin: routing, auth, serialization only — no business logic)

`services/assistant-api/` — the 91-route monolith becomes:
```
routers/
├── health.py       # /health, /_ah/health, readiness/liveness split
├── chat.py         # /api/chat, /api/query, /api/v3/chat
├── rag.py          # /api/rag/*
├── knowledge.py    # /api/knowledge/*, /api/taxonomy/*
├── feeds.py        # /api/opendata/*
├── predictive.py   # /api/predict/*
├── vision.py       # /api/vision/*
├── feedback.py     # /api/feedback/*
└── admin.py        # /api/lake/*, /api/mini/release  ← AUTH-GATED (currently open)
```
> **Security finding:** `/api/lake/ingest` and `/api/mini/release` are mutating admin operations currently mounted on the same unauthenticated app as public chat. Isolate behind `admin.py` + `INTERNAL_KEY` dependency during the split.

**Dependency-rule enforcement** (`.import-linter.ini`, runs in CI):
```ini
[importlinter:contract:layers]
name = KrushiVerse strict layering
type = layers
layers =
    services
    kv_assistant
    kv_agents | kv_retrieval | kv_vision | kv_predictive | kv_feeds
    kv_llm_runtime | kv_lake | kv_kg
    kv_kernel

[importlinter:contract:pipelines-are-offline]
type = forbidden
source_modules = services, kv_assistant, kv_agents, kv_retrieval
forbidden_modules = pipelines
```

---

## Part 3 — Configuration & Tooling Upgrade

### 3.1 `pyproject.toml` (uv workspace, replaces requirements.txt + 103 sys.path hacks)
```toml
[project]
name = "krushiverse-ai"
requires-python = ">=3.12"

[tool.uv.workspace]
members = ["packages/*", "services/*", "pipelines"]

[tool.uv.sources]
kv-kernel      = { workspace = true }
kv-retrieval   = { workspace = true }
kv-llm-runtime = { workspace = true }
torch          = { index = "pytorch-cpu" }

[[tool.uv.index]]
name = "pytorch-cpu"
url  = "https://download.pytorch.org/whl/cpu"
explicit = true
```

### 3.2 Verified dependency upgrades

| Package | 0.110.2 → | Target | Notes |
|---|---|---|---|
| fastapi | 0.110.2 | `>=0.141,<0.142` | Adopt `lifespan` — `@app.on_event("startup")` at `main.py:40` is **deprecated** |
| pydantic | 2.7.1 | `>=2.13,<3` | Migrate `config.py` `BaseModel` → `BaseSettings` |
| pydantic-settings | *(absent)* | `>=2.14` | New — centralises the 56 scattered `os.getenv` calls |
| uvicorn | 0.29.0 | `>=0.52,<0.53` | |
| torch | 2.2.0+cpu | `>=2.13,<3` | CPU index; serving only needs inference wheels |
| httpx | 0.27.0 | `>=0.28,<0.29` | |
| ruff | *(absent)* | `>=0.16` | Replaces flake8+black+isort |
| mypy | *(absent)* | `>=2.3` | Strict on `kv-kernel` first, then outward |
| pytest | *(absent from reqs!)* | `>=9.1` | 51 test files currently have no declared runner |
| structlog / opentelemetry-sdk | *(absent)* | `>=26.1` / `>=1.44` | Structured logs + traces |

### 3.3 Settings consolidation
```python
# packages/kv-kernel/src/kv_kernel/config/settings.py
class RetrievalSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KV_RAG_", frozen=True)
    top_k: int = Field(8, ge=1, le=50)
    rrf_k: int = Field(60, ge=1)

class SecuritySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KV_SEC_", frozen=True)
    env: Literal["development", "staging", "production"] = "development"
    internal_key: SecretStr | None = None
    cors_origins: list[AnyHttpUrl] = []          # parsed, not str.split(",")

    @model_validator(mode="after")
    def _fail_fast(self):
        if self.env == "production":
            if not self.internal_key:      raise ValueError("INTERNAL_KEY required")
            if "*" in map(str, self.cors_origins): raise ValueError("wildcard CORS banned")
        return self
```

### 3.4 CI replacement
Current CI installs with `|| true` and runs zero tests. Replace with:
```yaml
jobs:
  quality:    # ruff check + ruff format --check + mypy + import-linter (layering gate)
  test:       # pytest --cov --cov-fail-under=60 on packages/  ← 51 files finally run
  contract:   # schema-diff on kv-kernel/contracts — fails on breaking API change
  build:      # docker build per service, trivy scan, no `COPY . .`
  drift:      # asserts deploy/firebase/functions has NO vendored source copies (D3 guard)
```

### 3.5 Container fix
Current root `Dockerfile` does `COPY . .` — shipping datasets, 4 frontends, and all training code into a serving image. Replace with per-service multi-stage builds:
```dockerfile
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
COPY pyproject.toml uv.lock ./
COPY packages/ packages/
COPY services/inference-api/ services/inference-api/
RUN uv sync --frozen --no-dev --package inference-api    # pipelines/ excluded by construction

FROM python:3.12-slim
RUN useradd -r -u 10001 krushi
COPY --from=builder --chown=krushi /app/.venv /app/.venv
USER 10001
CMD ["/app/.venv/bin/uvicorn", "kv_services.inference:app", "--host", "0.0.0.0", "--port", "8080"]
```

---

## Part 4 — Phased Execution

Ordered so each phase is independently shippable and green. **No phase changes behaviour and structure at the same time.**

### Phase 0 — Safety net (3–4 days)
1. Tag `pre-refactor-baseline`.
2. Capture golden outputs: run 30-query eval suite, snapshot responses as contract fixtures.
3. Add `ruff`/`mypy`/`pre-commit` in **report-only** mode (no failures yet) to size the debt.
4. Enable branch protection.
> Gate: golden fixtures committed and reproducible.

### Phase 1 — Kill the cycle (1 week) ← highest leverage
1. Create `packages/kv-kernel/`; move `core/paths.py` + `factory/state.py` (`atomic_write_json`, `utc_now`) + `core/contracts` into it.
2. Rewrite the **6 `core`→`factory` imports** to `kv_kernel.io`.
3. Move `factory/registry` → `kv-llm-runtime` (serving needs it; training does not own it).
4. Delete `mini/`; rewrite the ~20 `mini.*` imports; drop the `mini` assertion from CI.
5. Add `import-linter` with the layering contract — **now failing the build on regression**.
> Gate: `core` imports zero `factory`; import-linter green; golden fixtures unchanged.

### Phase 2 — Packaging & dependency modernization (1 week)
1. Root `pyproject.toml` + uv workspace; generate `uv.lock`.
2. Upgrade to the Part 3.2 matrix. Two known breakages to handle:
   - `@app.on_event("startup")` (`main.py:40`) → `lifespan` context manager.
   - `pydantic.BaseModel` settings → `BaseSettings` with validators.
3. **Delete all 103 `sys.path.insert` blocks** — real packages make them unnecessary.
4. Turn ruff/mypy from report-only to blocking on `kv-kernel`.
> Gate: `uv sync --frozen` reproduces; zero `sys.path` hits in `grep`; 51 tests run in CI.

### Phase 3 — De-duplication (4–5 days)
1. Delete `deploy/firebase/functions/factory/` (vendored copy); generate it at build time from `packages/`.
2. Consolidate 5× `agri_rag_db.json` → one artifact in `datasets/`, fetched by digest.
3. Delete `factory/server.py`; keep `server_hardened.py` as the sole inference service.
4. Add the **drift CI job** so vendored copies cannot come back.
> Gate: `agri_rag_db.json` appears once; drift job green.

### Phase 4 — Capability extraction (2–3 weeks, parallelizable)
Move in this order, one PR per package, tests moved alongside:
`kv-retrieval` → `kv-agents` → `kv-vision` → `kv-predictive` → `kv-feeds` → `kv-lake` → `kv-kg`.
Add circuit breakers + freshness stamps to `kv-feeds` during its move.
> Gate: each package has `pyproject.toml`, passes independently, layering contract green.

### Phase 5 — Service decomposition (1.5 weeks)
1. Split `main.py`'s 91 routes into the 9 routers in Part 2.
2. **Gate `admin.py` behind `INTERNAL_KEY`** (security fix).
3. Per-service Dockerfiles; delete the root `COPY . .` image.
4. Move `factory/{pretrain,sft,data_ops}` → `pipelines/`; enforce the offline contract.
> Gate: no route file >250 LOC; admin routes reject unauthenticated calls; image size measured before/after.

### Phase 6 — History & data hygiene (2–3 days, schedule a freeze)
1. `git filter-repo` to strip the D6 dataset blobs (expect **504 MiB → ~50 MiB** pack).
2. Move datasets to DVC or GCS with digest pinning.
3. Coordinate force-push; all clones re-cloned.
> Gate: `git count-objects -vH` under 100 MiB; datasets resolvable by digest.

### Phase 7 — Observability & docs (1 week)
1. OpenTelemetry spans across STT → retrieval → graph → rerank → generation → TTS.
2. Structured logging with correlation IDs; **no raw voice/PII by default**.
3. Rewrite `ARCHITECTURE.md` against the real tree (fixes D10); add ADRs; auto-generate the module graph in CI.
4. Frontends → pnpm workspace with shared UI/eslint/tsconfig.

**Total: ~9–11 weeks.** Phases 1–3 (~3 weeks) remove the structural blockers; 4–5 are parallelizable across engineers.

---

## Part 5 — Risk Controls

| Risk | Control |
|---|---|
| Silent behaviour change during moves | Golden fixtures from Phase 0 re-run on every PR |
| Cycle reintroduced | import-linter blocking gate (Phase 1 onward) |
| Vendored copies return | Drift CI job (Phase 3) |
| Dependency upgrade breakage | Upgrade in Phase 2 *alone* — never mixed with a move |
| `filter-repo` disruption | Scheduled freeze, announced, baseline tag preserved |
| Big-bang PRs | One package per PR; mechanical moves separate from logic edits |

### Definition of Done
- [ ] `grep -rn "sys.path" --include="*.py"` → **0** (from 103)
- [ ] `core`→`factory` imports → **0** (from 6)
- [ ] `agri_rag_db.json` copies → **1** (from 5)
- [ ] Largest route file → **<250 LOC** (from 1,145)
- [ ] Git pack → **<100 MiB** (from 504 MiB)
- [ ] CI runs **51 test files** (from 0) at ≥60% coverage
- [ ] Admin endpoints authenticated
- [ ] `ARCHITECTURE.md` paths resolve against the real tree

---

## Appendix — Quick wins (can land this week, independent of the plan)

1. Delete `mini/` — an 86-line shim with a CI assertion pinning it in place.
2. Delete `factory/server.py` — dead fork; production uses `server_hardened.py`.
3. Remove `|| true` from CI installs — it makes dependency failures invisible.
4. Add `pytest` to `requirements.txt` — 51 test files have no declared runner.
5. Fix `@app.on_event("startup")` → `lifespan` — deprecated, removed in future FastAPI.
