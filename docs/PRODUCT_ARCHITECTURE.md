# Product architecture — how to split KrushiVerse (and how not to)

**Audience:** owner / future engineers  
**Date:** 2026-08-13  
**Status:** Lane folders are in place (`products/`, `factory/eval`, `internal/`, `serve/`). Old Python imports still work via `apps.*` shims.  
**Live today:** `chat.aikrushimitra.in` = `products/chat` + Hosting `chat` + Cloud Run `krushi-api-node`. Model weights are **not** on Firebase Functions. HTTP URLs did not change.

This is the senior-architect answer to: *“Should I split client apps and server apps into separate directories? How should public vs internal vs model pipeline be organized?”*

---

## 1. Decision in one page

**Do not split the repo into `client/` vs `server/`.**

That split is for companies with a frontend team and a backend team shipping many products. You have **one public product** (chat), **one future product** (farmer dashboard), **one model factory**, and **internal tools**. The boundary that matters is **who is allowed to deploy**, not whether a file is HTML or Python.

**Do this instead: three lanes + a thin serve kernel, one git repo.**

| Lane | Question it answers | May deploy? |
|---|---|---|
| **`products/`** | What does a farmer or visitor open? | **Yes** — only listed surfaces |
| **`factory/`** | How do we build and judge the model? | **Never** |
| **`internal/`** | How do we operate the factory locally? | **Never** |
| **`serve/`** | What is the smallest runtime that can load `checkpoint_sft_final.pt`? | **Yes** — Cloud Run infer only |

Chat UI and chat Node gateway stay **together** under `products/chat/`. That pair is one product, one release (`scripts/release_chat_prod.ps1`). Splitting them into `client/chat` and `server/gateway` is how you get the Function-vs-Node confusion you already have.

---

## 2. Why “client vs server folders” is the wrong cut

| If you do this | What breaks |
|---|---|
| `clients/chat-web` + `servers/gateway` + `servers/farmer-api` | Chat release has to know three trees. You already ship UI + gateway as one. |
| `clients/` includes farmer React + Streamlit + marketing | Farmer looks “public” when it must stay **future / parked**. |
| `servers/` includes factory + lake + qa_eval + FastAPI | Next deploy will `COPY . .` the lake into Cloud Run again. |
| Separate git repos now | Checkpoint, tokenizer, router, and chat cards will drift. You are one team. |

The current pain is not “UI mixed with API.” It is:

1. **Everything can be imported by everything** (`core` → `factory` → `apps` → `core`).
2. **Deploy copies** (`deploy/firebase/functions/factory/`) instead of a slim serve package.
3. **Internal tools sit next to the live product** with no “do not deploy” fence.
4. Docs still describe `app/` and `mini/` as if they were the product.

A lane split fixes those. A client/server split does not.

---

## 3. Product map (what exists vs what ships)

```
Farmers / visitors
        │
        ▼
┌───────────────────────────────────────────┐
│  PUBLIC  (only this lane deploys)         │
│                                           │
│  aikrushimitra.in     marketing site      │
│  chat.aikrushimitra.in                    │
│       Vite UI  +  Node gateway            │
│            │                              │
│            ├─ Open-Meteo, skill cards     │
│            └─ optional krushi-infer       │
│                 (checkpoint only)         │
└───────────────────────────────────────────┘
        │
        │  later, after chat + model are stable
        ▼
┌───────────────────────────────────────────┐
│  FUTURE PUBLIC                            │
│  dashboard.aikrushimitra.in               │
│  (today: apps/farmer_client_app)          │
│  parked — not in release_chat_prod.ps1    │
└───────────────────────────────────────────┘

You / DipTech (never on Firebase Hosting)
        │
        ▼
┌───────────────────────────────────────────┐
│  FACTORY     data lake → quality → tok    │
│              → pretrain → SFT → eval      │
│              → promote checkpoint         │
│  INTERNAL    qa_eval, pipeline monitor,   │
│              factory Streamlit            │
└───────────────────────────────────────────┘
```

**Deploy allowlist (hard rule):**

| Artifact | Destination | In allowlist? |
|---|---|---|
| `products/chat` UI | Hosting `chat` → `public-chat` | Yes |
| `products/chat` Node | Cloud Run `krushi-api-node` | Yes |
| `products/marketing` | Hosting `www` | Yes |
| `checkpoint_sft_final.pt` + tokenizer | **GCS**, pulled by `krushi-infer` | Yes (weights, not git) |
| Slim `serve/infer` image | Cloud Run `krushi-infer` | Yes, Phase 2 only |
| Farmer app | — | **No** until chat + model are stable |
| Factory, lake, qa_eval, pipeline monitor | laptop / optional private VM | **No** |
| Firebase Function `api` | — | **Sunset** (legacy) |

Firebase Hosting does **not** get the `.pt` file. Functions do **not** get torch. That stays the cost rule.

---

## 4. Target tree

Keep the current git root. Rename in phases (§6). Names below are the **target**; today they still live under `apps/` and `factory/`.

```
KrushiVerse-AI/
│
├── products/                         # PUBLIC + FUTURE public
│   ├── chat/                         # LIVE product (today: apps/krushiverse_chat_app)
│   │   ├── web/                      # Vite UI → Hosting
│   │   ├── index.js                  # Node gateway → Cloud Run
│   │   ├── lib/                      # p0–p4 (auth, cards, free tier)
│   │   ├── Dockerfile
│   │   └── RELEASE.md
│   ├── marketing/                    # LIVE www (today: apps/krushiverse_marketing)
│   └── farmer/                       # FUTURE — parked (today: apps/farmer_client_app)
│       ├── api/                      # FastAPI (later dashboard backend)
│       └── web/                      # later Hosting target dashboard
│
├── factory/                          # MODEL PIPELINE — never in a public image
│   ├── data/                         # lake, gold, ingest, whitelist (move data/ here)
│   ├── train/                        # pretrain_18M_pro, sft_18M_pro
│   ├── eval/                         # move apps/qa_eval_app + factory/eval_* here
│   ├── data_ops/                     # quality gates, enhance, expand
│   ├── registry/                     # production pointer
│   └── checkpoints/                  # local .pt only (gitignored)
│
├── serve/                            # SMALLEST runtime that may go to Cloud Run
│   ├── infer/                        # server_hardened + generator + router + weather
│   ├── model/                        # MiniLMPro class + tokenizer files
│   └── cards/                        # optional: shared skill-card JSON (Node + Python)
│
├── internal/                         # LOCAL ONLY
│   ├── pipeline_monitor/             # today: apps/pipeline_monitor_app
│   └── factory_ui/                   # factory/chat_ui_v3.py, Streamlit dashboards
│
├── packages/                         # optional later; start without this
│   └── shared/                       # utc_now, settings — only if cycles remain
│
├── ops/                              # how we ship (not product logic)
│   ├── firebase.json                 # hosting www + chat only; no functions long-term
│   ├── firebase/public               # marketing build output
│   ├── firebase/public-chat          # chat UI build output
│   ├── scripts/release_chat_prod.ps1
│   └── docker/                       # infer image only
│
├── configs/                          # model + quality configs
├── docs/                             # PRODUCT_SURFACES, this file, RELEASE via products/chat
└── tests/                            # per-lane later
```

### What each top folder is *for*

**`products/chat`** — the company. UI and gateway share version `2.0.0`, tests, and one release command. Do not extract “just the React app” into a clients folder.

**`products/farmer`** — a **parked product**, not an internal tool and not production. Keep the code (the dashboard UI is better than Streamlit). Remove it from any mental model of “what we ship this month.” No Hosting target until you flip a written go-live.

**`factory/`** — the only place training, lake, and eval live. If a file is needed to *train* or *score* the model, it belongs here. If a file is needed to *answer a farmer*, it does not.

**`serve/`** — the only Python that Cloud Run infer may import. Allowed: model class, tokenizer, product router, weather client, honest generator, registry client that downloads GCS weights. Forbidden: lake, Streamlit, qa_eval, farmer agents, `data_ops`.

**`internal/`** — laptops. Pipeline monitor and factory chat UI. `firebase deploy` must not be able to see these.

**`ops/`** — Hosting public dirs and release scripts. No business logic.

---

## 5. How the model reaches prod (without dragging the factory)

```
factory (laptop / GPU box)
   lake → quality → tokenizer → pretrain → SFT
   → honest eval (--no-anchors content_pass)
   → factory.registry promote 3.x.x
   → upload  checkpoint_sft_final.pt
              tok_8k_unigram.model
              config.json
              eval_card.json
        to  gs://…/kv-agri-18m/<semver>/

Cloud Run krushi-infer  (serve/infer image)
   boot: download those four files if missing
   load MiniLMPro
   /infer behind INTERNAL_KEY
   min-instances = 0

Cloud Run krushi-api-node  (products/chat)
   skill cards + Open-Meteo first
   NEURAL_DEFAULT=0 until eval is honest
   then optional POST infer
```

Chat Hosting never contains weights. The Node image never contains torch. The infer image never contains the lake.

---

## 6. Migration (do not big-bang)

Moving 70k LOC in one PR will break `chat.aikrushimitra.in`. Use fences first, folders second.

### Phase M0 — fences (this week, no renames)

1. Add `ops/DEPLOY_ALLOWLIST.md` (copy the table in §3).
2. `scripts/release_chat_prod.ps1` is the **only** public ship path. Document that farmer / eval / factory are not in it.
3. `.dockerignore` / `.gcloudignore` for infer: exclude `data/`, `factory/data_ops`, `apps/qa_eval_app`, `apps/pipeline_monitor_app`, `apps/farmer_client_app`, `*.jsonl`, lake.
4. Stop deploying Function `api` (already planned). Do not add new copies under `deploy/firebase/functions/`.
5. Put `FUTURE — not deployed` at the top of `apps/farmer_client_app/README` (create a 10-line README if missing).

**Exit:** a new engineer can tell what ships by reading one page. Prod chat still works.

### Phase M1 — extract `serve/` (before any `apps/` rename)

This is the high-value move. Cloud Run infer today risks importing factory + apps.

1. New package `serve/infer` that imports **only**:
   - `core/models/v3_18M_pro.py` (or move that file under `serve/model`)
   - tokenizer
   - `product_router` + `weather_service` (move weather out of `factory/` into `serve/`)
   - `standalone_generator` with honest `source=` meta
   - `factory.server_hardened` (move or wrap)
2. Infer Docker build context = `serve/` + those files. Not repo root.
3. Node `PYTHON_INFER_URL` unchanged.

**Exit:** `krushi-infer` image has no lake, no Streamlit, no qa_eval.

### Phase M2 — park farmer + gather internal

1. `apps/qa_eval_app` → `factory/eval/app` (or `internal/qa_eval` if you want eval UI separate from eval scripts; prefer **factory/eval** so scoring stays with training).
2. `apps/pipeline_monitor_app` → `internal/pipeline_monitor`.
3. `factory/chat_ui_v3.py` + farmer Streamlit → `internal/factory_ui`.
4. Leave `apps/farmer_client_app` where it is **or** move to `products/farmer` with a `STATUS=parked` file. Do not wire `FARMER_PROXY_ENABLED`.

**Exit:** `apps/` only contains chat, marketing, and (optionally) parked farmer.

### Phase M3 — rename public products

1. `apps/krushiverse_chat_app` → `products/chat`  
   Update `release_chat_prod.ps1`, Dockerfile context, Hosting outDir, CORS comments.
2. `apps/krushiverse_marketing` → `products/marketing`  
   Update vite `outDir` → `ops/firebase/public`.
3. Smoke: `release_chat_prod.ps1 -SkipDeploy` then a real Hosting+Node deploy.

**Exit:** live chat URL unchanged. One product path.

### Phase M4 — factory data home

1. Treat `data/` as `factory/data` (junction or move). Training scripts already know multiple paths; pick one.
2. Delete `apps/data`, `apps/docs`, `apps/factory` leftovers.
3. One RAG JSON home: `factory/rag/db` or `serve/` if infer needs a tiny card set — not both.

**Exit:** no training file outside `factory/` + `configs/`.

### Phase M5 — farmer product (only after chat + model are stable)

Written go-live criteria (all required):

- Chat App Check on; Function `api` gone.
- Honest `content_pass` on held-out set without silent cards.
- `NEURAL_DEFAULT` decision documented.
- Farmer weather uses `serve` Open-Meteo, not `weather_feed.py`.
- Then: Hosting target `dashboard`, CORS already allows `dashboard.aikrushimitra.in`.

Until then farmer is **source you keep, not a surface you run**.

---

## 7. Alternatives considered

| Option | Verdict |
|---|---|
| `client/` + `server/` at repo root | Rejected. Splits the live chat product; hides the deploy fence. |
| Three git repos (chat / factory / infer) | Too early. Tokenizer + cards + router would fork. Revisit when a second team exists. |
| Keep current `apps/` + only add allowlist | Acceptable **M0**. Not enough long-term — factory still leaks into images. |
| Deploy farmer “because the code exists” | Rejected. Unstable weather/vision/RAG would become the public OS. Chat first. |
| Bake `.pt` into Firebase Functions | Rejected. Cost, size, cold start. GCS + `krushi-infer` only. |
| Monorepo workspaces (`pnpm`/`uv` workspaces) now | Optional after M3. Do not block the lane split on tooling. |

---

## 8. Key decisions

1. **Split by deploy audience (public / factory / internal / serve), not by client vs server.** Rationale: one product pair ships together; factory must never ship.
2. **Stay in one git repository.** Rationale: single owner, shared checkpoint + tokenizer + cards.
3. **Chat UI + Node gateway remain one folder.** Rationale: one version, one release script, one Hosting rewrite.
4. **Farmer app is a parked product, not deleted and not deployed.** Rationale: dashboard code is worth keeping; it is not stable enough for farmers.
5. **QA eval and lake are factory, not apps.** Rationale: they exist to build/score the model. Hosting must not see them.
6. **`serve/` is the only Python Cloud Run may import.** Rationale: breaks the `core`→`factory`→`apps` cycle at the image boundary even before all imports are clean.
7. **Checkpoint goes to GCS, never to Hosting or Functions.** Rationale: already the cost-safe prod rule.
8. **Rename in M3 only after M0–M1.** Rationale: prod chat is live; a cosmetic tree move is not worth an outage.

---

## 9. What you should do this week (no folder drama)

1. Treat this file + `docs/PRODUCT_SURFACES.md` + `products/chat` `RELEASE.md` as the map.
2. Execute **M0** (allowlist, dockerignore, farmer “parked” banner).
3. Start **M1** (`serve/infer` slim image) when you next touch `krushi-infer`.
4. Do **not** create `client/` or `server/` directories.
5. Do **not** deploy farmer or qa_eval.

When chat + honest model are stable, open a dedicated “Farmer dashboard go-live” note and run M5. Until then the architecture is: **one public conversation product, one factory, one future dashboard sitting still.**

---

## 10. Mapping from today’s paths

| Today | Target lane |
|---|---|
| `apps/krushiverse_chat_app` | `products/chat` |
| `apps/krushiverse_marketing` | `products/marketing` |
| `apps/farmer_client_app` | `products/farmer` (parked) |
| `apps/qa_eval_app` | `factory/eval` |
| `apps/pipeline_monitor_app` | `internal/pipeline_monitor` |
| `factory/pretrain_*.py`, `sft_*.py`, `data_ops/` | `factory/train` + `factory/data_ops` |
| `data/`, `data/lake/` | `factory/data` |
| `factory/server_hardened.py`, `core/inference/`, `factory/weather_service.py` | `serve/infer` |
| `core/models/v3_18M_pro.py`, `core/tokenizer/` | `serve/model` |
| `factory/chat_ui_v3.py`, Streamlit dashboards | `internal/factory_ui` |
| `deploy/firebase/**`, `scripts/release_chat_prod.ps1` | `ops/` |
| `deploy/firebase/functions/` | sunset (legacy) |
| `mini/` | delete after last shim import |
| `apps/docs`, `apps/data`, `apps/factory` | delete leftovers |

---

## 11. PR plan (when you start moving)

| PR | Title | Depends on | Scope |
|---|---|---|---|
| PR1 | docs: product lanes + deploy allowlist | — | This file, PRODUCT_SURFACES banner, farmer parked README |
| PR2 | chore: infer/Hosting dockerignore allowlist | PR1 | `.dockerignore`, `.gcloudignore`, release script comment |
| PR3 | feat: slim `serve/infer` package | PR2 | Move hardened server + router + weather; infer Dockerfile context |
| PR4 | chore: move qa_eval + pipeline monitor to factory/internal | PR1 | Paths + docs only; no prod deploy |
| PR5 | refactor: `apps/krushiverse_chat_app` → `products/chat` | PR3 | Release script, vite outDir, Hosting smoke |
| PR6 | refactor: marketing → `products/marketing` | PR5 | www Hosting |
| PR7 | chore: lake under `factory/data`, delete leftover `apps/*` junk | PR4 | Training path updates |
| PR8 | feat: farmer Hosting (later) | Chat + model stable | New target `dashboard` |

Each PR must leave `chat.aikrushimitra.in` green. If a rename PR cannot be smoked with `release_chat_prod.ps1`, it is too big.
