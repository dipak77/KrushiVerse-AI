# Cost-optimized deploy handoff (for Gemini)

**Audience:** Gemini / deploy agent  
**Date:** 2026-08-03  
**Repo:** `C:\Users\haran\source\repos\KrushiVerse-AI`  
**Branch:** `arena/019f74ea-krushiverse-ai`  
**GCP / Firebase project:** `aikrushimitrav1`  
**Prod chat:** `https://chat.aikrushimitra.in`  
**Related:** `docs/PENDING_MODEL_PROD_DEPLOY.md` (full neural — **Phase 2 only**), `docs/plans/MWF_CLOUD_COST_OPTIMIZER.md`

---

## Priority (read first)

**PRIORITY = COST OPTIMIZATION, not full neural parity with local bulk eval.**

| Priority | Action |
|----------|--------|
| **P0 (do now)** | Keep Firebase Hosting + Function `api` (skill anchors already live). Cost-harden Functions. Fix light build script. Cleanup inventory. |
| **P1 (do if cheap)** | Push **code-only** git commits. Optional private GCS **backup** of `.pt` (storage only — do not serve yet). |
| **P2 (only if user says “Phase 2 neural”)** | Deploy `checkpoint_sft_final.pt` via Cloud Run `krushi-infer` — see `docs/PENDING_MODEL_PROD_DEPLOY.md`. |

### Explicit do-nots
1. **Do NOT** deploy `checkpoint_sft_final.pt` to Cloud Run / Functions unless user explicitly approves Phase 2.  
2. **Do NOT** deploy `apps/qa_eval_app` (local eval only).  
3. **Do NOT** commit `*.pt`, `data/lake/**`, `*.jsonl` training packs, or `apps/qa_eval_app/state/`.  
4. **Do NOT** set Cloud Run `min-instances ≥ 1` (idle bill).  
5. **Do NOT** bake model weights into Firebase Functions.  

---

## One-line summary for Gemini

```text
Prod chat already has Phase F skill anchors on Firebase (cheap path). Local SFT weights checkpoint_sft_final.pt are NOT in prod and should stay out of the hot path for cost. Cost-harden Firebase Functions (remove unused torch), fix build_firebase_light.ps1, run cost optimizer dry-run, push code-only. Full neural Cloud Run is Phase 2 only after explicit approval.
```

---

## Architecture: what is live vs pending

### Live today (Grok session — 2026-08-03)

```text
User → Firebase Hosting (chat UI: public-chat)
     → rewrite /api/** → Cloud Function api (asia-south1)
          1) live weather (Open-Meteo)
          2) identity / greeting edge cache
          3) Phase F skill anchors  ← product_anchors.py (NO torch)
          4) agri knowledge engine + flagship JSON RAG
          5) optional factory.server fallback (often unused / heavy)
```

| Item | Status |
|------|--------|
| Hosting target `chat` | Deployed (`aikrushimitra-chat` / chat.aikrushimitra.in) |
| Function `api` | Deployed; `X-Chat-Path: phase-f-skill-anchor` for gap skills |
| Function memory | **1 Gi**, cpu 1, **min_instances=0**, max_instances=3 |
| `checkpoint_sft_final.pt` in cloud | **Not serving** (correct for cost) |
| `qa_eval_app` | Not deployed |

### Pending full neural (expensive — Phase 2 only)

```text
Hosting → Node krushi-api-node → private Cloud Run krushi-infer
                                    + torch + 186MB .pt + 2–4 Gi RAM
```

Documented in: `docs/PENDING_MODEL_PROD_DEPLOY.md`  
**Do not execute unless user says Phase 2.**

---

## Why Firebase way is cheaper (and preferred now)

| | Firebase (current) | Cloud Run full neural (Gemini Phase 2) |
|--|--------------------|----------------------------------------|
| Bill model | Per Function invoke + Hosting bandwidth | vCPU/RAM-seconds on 2–4 Gi + cold starts |
| Cold start | Light if no torch | Heavy: download `.pt` + load torch |
| Phase F skills | Covered by **anchors** | Same skills + free-form generation |
| Matches local bulk `raw_neural` | No | Yes (if wired) |
| Cost at low free-tier traffic | **Best** | Often **waste** |

Project already chose this in `docs/plans/MWF_CLOUD_COST_OPTIMIZER.md`:

- Hosting = static only  
- Functions = no checkpoints  
- Cloud Run infer = optional, **min-instances=0**  
- Scripts: `scripts/build_firebase_light.ps1`, `scripts/cloud_cost_optimizer.ps1`

---

## Cost problems to fix (P0)

### 1) Functions `requirements.txt` still installs torch

**File:** `deploy/firebase/functions/requirements.txt`  

Currently includes:

```text
torch==2.2.0+cpu
sentencepiece==0.2.0
```

Live chat path for agri skills uses **product_anchors** (pure Python) + weather + RAG — **does not need torch**.  
Torch still:

- Bloats Function build / Artifact Registry storage  
- Worsens cold start  
- Costs money on every redeploy  

**Action:**

1. Confirm `main.py` does not import torch / StandaloneModelGenerator on the hot path (anchors → RAG first).  
2. Remove `torch` and `sentencepiece` (and unused fastapi/uvicorn stack if nothing imports them).  
3. Keep minimal deps, e.g.:
   - `firebase-functions`, `firebase-admin`
   - `httpx` (weather)
   - `rank-bm25` if flagship_rag needs it  
   - numpy only if required by RAG  
4. Redeploy Functions and smoke-test chat.  

**Target requirements shape (example — adjust after import audit):**

```text
firebase-functions==0.4.2
firebase-admin==6.5.0
httpx==0.27.0
rank-bm25==0.2.2
numpy==1.26.4
```

Do **not** re-add torch “for later.” Neural = separate Cloud Run (Phase 2).

### 2) `build_firebase_light.ps1` is incomplete

**File:** `scripts/build_firebase_light.ps1`  

**Bug:** Only copies `main.py` + `requirements.txt`.  
**Missing for prod:**

- `deploy/firebase/functions/factory/product_anchors.py`  
- `deploy/firebase/functions/factory/weather_service.py`  
- `deploy/firebase/functions/factory/rag/`  
- `deploy/firebase/functions/factory/__init__.py`  

If someone deploys via light artifact only, **Phase F anchors break**.

**Action:** Update script to copy entire needed tree:

```text
deploy/firebase/functions/
  main.py
  requirements.txt
  factory/
    __init__.py
    product_anchors.py
    weather_service.py
    rag/
      __init__.py
      flagship_rag.py
      (any JSON assets rag needs under factory/rag or factory/data if used)
```

Also support **chat** hosting public dir:

```text
deploy/firebase/public-chat  → hosting target chat
```

(not only legacy `deploy/firebase/public` / www).

After fix, document:

```powershell
.\scripts\build_firebase_light.ps1
# then from repo or artifact:
cmd /c "firebase deploy --only hosting:chat,functions:api --project aikrushimitrav1 --non-interactive"
```

### 3) Cost hygiene inventory

```powershell
cd C:\Users\haran\source\repos\KrushiVerse-AI
.\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -Region asia-south1
# Review output; do not mass-delete without confirmation

# If Cloud Run services exist and have many revisions:
# .\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -KeepRevisions 3 -Execute
```

Check:

- [ ] No Cloud Run min-instances > 0  
- [ ] ≤ 3 revisions per service if CR exists  
- [ ] Artifact Registry / GCR not piled with old images  
- [ ] Functions memory still 1 Gi (not 4 Gi)  
- [ ] Budget alert exists (optional; see DEPLOYMENT_PROCEDURE Step 5)

---

## What to deploy (P0 steps — execute in order)

### Step 0 — Prerequisites

```powershell
cd C:\Users\haran\source\repos\KrushiVerse-AI
# Use cmd wrapper if PowerShell blocks npm/firebase scripts:
cmd /c "firebase --version"
cmd /c "firebase projects:list"
```

### Step 1 — Audit Function imports (no torch on hot path)

```powershell
# Search for torch / StandaloneModelGenerator under functions package
# Should not be required after anchors + weather + rag
```

Edit `deploy/firebase/functions/requirements.txt` → remove unused heavy deps (especially **torch**).

### Step 2 — Fix light build script

Update `scripts/build_firebase_light.ps1` as above; dry-run build and verify package lists `product_anchors.py`.

### Step 3 — Redeploy Firebase (cheap path only)

```powershell
# Preferred: full functions tree already under deploy/firebase/functions
cmd /c "firebase deploy --only hosting:chat,functions:api --project aikrushimitrav1 --non-interactive"
```

**Do not** deploy:

- `qa_eval_app`  
- monorepo root as Functions source  
- any `*.pt`  

### Step 4 — Verify (must pass)

```powershell
# Health
curl https://chat.aikrushimitra.in/health
# expect {"status":"ok"}

# Skill anchors still work (Phase F)
# POST https://chat.aikrushimitra.in/api/chat
# body: {"query":"उन्हाळ्यात कापसाला ठिबक किती तास?"}
# expect: X-Chat-Path: phase-f-skill-anchor (or equivalent mode)
# expect answer contains 2-3 तास / ठिबक
```

Also smoke: वांगी pest, केळी सिगाटोका, मका लष्करी अळी, SRI.

### Step 5 — Git (code only)

```powershell
git status -sb
# Stage only: requirements, build script, functions code, docs
# Never stage: factory/checkpoints/**, *.pt, data/**, state/

git add deploy/firebase/functions/requirements.txt
git add scripts/build_firebase_light.ps1
git add deploy/firebase/functions/   # if other cost fixes
git add docs/COST_OPTIMIZED_DEPLOY_HANDOFF.md

git commit -m "chore(cost): slim Firebase functions deps and fix light build"

# If branch ahead of origin and user wants remote:
git push -u origin arena/019f74ea-krushiverse-ai
```

### Step 6 — Report back to user

Include:

1. What changed (deps removed, script fixed)  
2. Deploy success URLs  
3. Smoke test results (path headers)  
4. Cost optimizer dry-run highlights  
5. Confirm: **neural weights still not in prod** (by design)  
6. Phase 2 still gated on approval  

---

## Optional P1 — GCS backup of weights (storage only)

Cheap insurance; **does not** serve model:

```powershell
gsutil mb -l asia-south1 gs://aikrushimitrav1-krushi-models 2>$null
gsutil cp factory\checkpoints\v3_18M_pro_sft\checkpoint_sft_final.pt `
  gs://aikrushimitrav1-krushi-models/v3_18M_pro_sft/checkpoint_sft_final.pt
```

Do **not** wire Cloud Run download yet unless Phase 2.

---

## Phase 2 neural (blocked until user says go)

Only then follow `docs/PENDING_MODEL_PROD_DEPLOY.md`:

1. GCS weights (if not already)  
2. `krushi-infer` **min-instances=0**, prefer **2 Gi** first (not 4 Gi)  
3. Wire **hard queries only** (or force_infer) — keep anchors for known skills  
4. No farmer proxy until needed  
5. Verify latency **1–5 s** + neural meta (not 15 ms anchor-only for forced neural tests)

**Cost rule for Phase 2:** anchors remain default; neural is exception path.

---

## Local weights (do not deploy; keep for eval)

| File | Role |
|------|------|
| `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt` | Phase F SFT — local / future Phase 2 |
| `checkpoint_sft_main.pt` | Registry alt |
| `v3_18M_pro/checkpoint_latest.pt` | Base |

Local eval only:

```powershell
$env:PYTHONPATH='.'
python -m apps.qa_eval_app.app --suite stemmer30 --engine raw_neural
```

---

## Decision matrix (what user should choose)

| Goal | Deploy |
|------|--------|
| Cheapest prod + Phase F skills live | **Firebase only** (this doc) |
| Free-form neural like local bulk | Phase 2 Cloud Run + wire gateway |
| Train / measure model quality | Local qa_eval_app only |
| Cut cloud bill after deploys | `cloud_cost_optimizer.ps1` |

---

## Prompt to paste into Gemini

```text
Read and execute docs/COST_OPTIMIZED_DEPLOY_HANDOFF.md in KrushiVerse-AI.

PRIORITY = COST OPTIMIZATION:

1) Do NOT deploy checkpoint_sft_final.pt to Cloud Run or Firebase Functions.
2) Do NOT deploy apps/qa_eval_app.
3) Never commit .pt or data lake files.
4) Slim deploy/firebase/functions/requirements.txt — remove unused torch (and other unused heavy deps) after import audit.
5) Fix scripts/build_firebase_light.ps1 to include factory/product_anchors.py, weather_service, rag (full edge tree), and chat public-chat if needed.
6) Redeploy only: firebase hosting:chat + functions:api (project aikrushimitrav1).
7) Verify /health and Phase F skill queries still return phase-f-skill-anchor (or equivalent).
8) Run scripts/cloud_cost_optimizer.ps1 dry-run; report findings; only delete old revisions if safe and I approved Execute.
9) Commit and push code-only changes if clean.
10) Report cost impact. Phase 2 neural remains blocked unless I explicitly say "Phase 2 neural".

Also skim docs/plans/MWF_CLOUD_COST_OPTIMIZER.md and docs/PENDING_MODEL_PROD_DEPLOY.md (Phase 2 only — do not run full model deploy).
```

---

## Success criteria (this handoff)

- [ ] Functions deps no longer pull torch unless proven required  
- [ ] `build_firebase_light.ps1` packages anchors + weather + rag  
- [ ] `firebase deploy --only hosting:chat,functions:api` succeeds  
- [ ] Prod skill smoke tests pass  
- [ ] No `.pt` in git or Functions package  
- [ ] Cost optimizer dry-run reviewed  
- [ ] User informed that **model weights are intentionally not in the hot path** for cost  

---

## Related files

| File | Role |
|------|------|
| `docs/COST_OPTIMIZED_DEPLOY_HANDOFF.md` | **This file** — execute first |
| `docs/PENDING_MODEL_PROD_DEPLOY.md` | Full neural deploy (Phase 2) |
| `docs/plans/MWF_CLOUD_COST_OPTIMIZER.md` | Cost rules + cleanup |
| `docs/DEPLOYMENT_PROCEDURE.md` | Full dual Cloud Run procedure |
| `scripts/build_firebase_light.ps1` | Light Firebase artifact (needs fix) |
| `scripts/cloud_cost_optimizer.ps1` | Inventory / revision cleanup |
| `deploy/firebase/functions/main.py` | Edge API order (anchors) |
| `deploy/firebase/functions/factory/product_anchors.py` | Phase F skills |
| `firebase.json` | Hosting rewrites → Function `api` |
