# Pending: Deploy Phase F SFT model to production

**Audience:** Gemini / deploy agent  
**Date:** 2026-08-03  
**Repo:** `C:\Users\haran\source\repos\KrushiVerse-AI`  
**Branch:** `arena/019f74ea-krushiverse-ai`  
**GCP / Firebase project:** `aikrushimitrav1`  
**Prod chat:** `https://chat.aikrushimitra.in` (Hosting target `chat` → site `aikrushimitra-chat`)

---

## One-line summary

**Code + skill anchors are live on Firebase chat; git may be ahead of origin (unpushed); the improved SFT weights `checkpoint_sft_final.pt` are local-only and NOT running in prod neural path yet. Next: upload weights to GCS, deploy Cloud Run `krushi-infer` that loads them, point the chat API gateway at that service (not only Function anchors), verify neural latency/checkpoint meta, never commit `.pt` or deploy `qa_eval_app`.**

---

## Context (read first)

### What improved locally
- Phase F gap-fill SFT → weights file:
  - **`factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`** (~186 MB)
  - Also: `checkpoint_sft_main.pt` (registry alt)
- Shared inference code: `core/inference/standalone_generator.py` (neural load + product fact anchors)
- Local honest eval: `apps/qa_eval_app` with `--engine raw_neural` (local only — **do not deploy qa_eval_app**)

### Critical fact
**The new SFT model file is NOT live in prod yet.**  
Firebase Functions **ignore `*.pt`**. What is live today is **skill anchors** (code cards in Functions), not torch weights.

---

## Already done (do not redo)

### A) Deployed to Firebase (live)
| Item | Status |
|------|--------|
| Hosting target **`chat`** | Deployed → `https://aikrushimitra-chat.web.app` / `https://chat.aikrushimitra.in` |
| Cloud Function **`api`** (asia-south1) | Deployed with Phase F **product skill anchors** |
| Path header for gap skills | `X-Chat-Path: phase-f-skill-anchor` |
| Health | `GET /health` → `{"status":"ok"}` |

Verified live examples (anchors, **not** neural weights):
- `उन्हाळ्यात कापसाला ठिबक किती तास?` → drip 2–3 hours card  
- वांगी / FAW / SRI skills match

Key files already on Firebase Functions:
- `deploy/firebase/functions/main.py` — order: weather → identity/greeting → **phase-f skill anchors** → RAG → optional factory.server
- `deploy/firebase/functions/factory/product_anchors.py` — Phase F skill cards (no torch)

### B) Git status (as of handoff)
- Latest relevant commit: **`e7957c1f`** — `feat(prod): ship Phase F skill anchors to Firebase chat`
- Branch was **ahead of origin** (commits committed locally; **push may still be needed** — run `git status -sb`)
- Includes code/scripts/tokenizer metadata; **no `.pt`**, no data lake, no qa_eval `state/`

### C) Checkpoint cleanup (local disk only)
**Kept:**
- `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`
- `factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_main.pt`
- `factory/checkpoints/v3_18M_pro/checkpoint_latest.pt`

**Deleted:** intermediate `checkpoint_sft_step_*.pt` and redundant base `checkpoint_main.pt`

### D) Intentionally NOT deployed
- `apps/qa_eval_app` (local eval only)
- Training data / `data/lake/**` / `*.jsonl` gold packs
- Model weights in git (gitignored: `*.pt`, `/factory/checkpoints/`)

---

## Still pending (model side — your job)

### Goal
Deploy **`checkpoint_sft_final.pt`** so prod neural path loads the improved SFT model via:

```text
StandaloneModelGenerator → factory.registry production SFT
→ factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt
```

Prod stack for **real neural** (not only anchors):

```text
Chat UI (Firebase Hosting)
  → API (today: Firebase Function `api` OR Node `krushi-api-node`)
    → Python infer service with torch + checkpoint  (MISSING in cloud today)
```

### Why pending
1. `.dockerignore` / `.gcloudignore` exclude `*.pt` and `factory/checkpoints/**`
2. Firebase Functions package size + ignore rules cannot ship 186 MB weights cleanly
3. Cloud Run **`krushi-infer`** was **not** redeployed with the new weights in the previous session (`gcloud` missing there)

### Recommended architecture
| Layer | What to deploy |
|-------|----------------|
| **Weights** | Upload `checkpoint_sft_final.pt` (+ matching tokenizer if needed) to **GCS** |
| **Infer service** | Cloud Run **`krushi-infer`** from `factory.server_hardened` with image that downloads weights at start **or** multi-stage copy from GCS |
| **Gateway** | Ensure `PYTHON_INFER_URL` points at that Cloud Run service (Node `krushi-api-node` or Hosting rewrite) |
| **Code already in repo** | `core/inference/standalone_generator.py` + registry pointer — must be in the infer image |
| **Do not** | Put `.pt` in git; do not deploy `qa_eval_app` |

---

## Step-by-step deploy instructions

### 0) Prerequisites
```powershell
cd C:\Users\haran\source\repos\KrushiVerse-AI

gcloud --version
gcloud auth login
gcloud config set project aikrushimitrav1
firebase --version
# On Windows PowerShell execution-policy issues, use:
#   cmd /c "firebase ..."
#   cmd /c "npm ..."
```

Confirm weight exists:
```powershell
Get-Item factory\checkpoints\v3_18M_pro_sft\checkpoint_sft_final.pt
# Expect ~186 MB, dated after Phase F SFT
```

### 1) Push code to GitHub (optional but recommended first)
Weights must **never** be committed. Code-only push:

```powershell
git status -sb
# confirm: no .pt staged
git push -u origin arena/019f74ea-krushiverse-ai
```

If push is rejected, rebase/fix conflicts first; still **never** add `*.pt` or `data/**`.

### 2) Upload model weights to GCS (required)
```powershell
# Create bucket if missing (adjust name if taken)
gsutil mb -l asia-south1 gs://aikrushimitrav1-krushi-models 2>$null

gsutil cp factory\checkpoints\v3_18M_pro_sft\checkpoint_sft_final.pt `
  gs://aikrushimitrav1-krushi-models/v3_18M_pro_sft/checkpoint_sft_final.pt

gsutil cp factory\checkpoints\v3_18M_pro_sft\checkpoint_sft_main.pt `
  gs://aikrushimitrav1-krushi-models/v3_18M_pro_sft/checkpoint_sft_main.pt

gsutil cp factory\checkpoints\v3_18M_pro\checkpoint_latest.pt `
  gs://aikrushimitrav1-krushi-models/v3_18M_pro/checkpoint_latest.pt

# Tokenizer (small) if serve path needs it on disk
gsutil -m cp -r core\tokenizer\v3-8k-pro `
  gs://aikrushimitrav1-krushi-models/tokenizer/v3-8k-pro/
# Gold SentencePiece if present:
# gsutil cp core\tokenizer\v3-8k-gold\tok_8k_unigram.model gs://aikrushimitrav1-krushi-models/tokenizer/
```

Grant the Cloud Run service account **Storage Object Viewer** on that bucket.

### 3) Make infer image load weights at startup
Firebase/Cloud Run build currently **excludes** `*.pt`. You must either:

**Option A (preferred):** entrypoint script downloads from GCS before uvicorn:

```bash
#!/bin/sh
set -e
mkdir -p /app/factory/checkpoints/v3_18M_pro_sft
gsutil cp gs://aikrushimitrav1-krushi-models/v3_18M_pro_sft/checkpoint_sft_final.pt \
  /app/factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt
# optional: main + tokenizer
exec uvicorn factory.server_hardened:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1
```

**Option B:** temporary allowlist only the final file in build context (image +~186 MB). Prefer A.

Registry already points production SFT at:
`factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt`  
(`factory.registry` → `resolve_checkpoint(version="production", stage="sft")`)

`factory/server_hardened.py` loads:

```python
StandaloneModelGenerator(ckpt_path=resolved.get("checkpoint"))
```

### 4) Deploy Cloud Run `krushi-infer` (private)
See also `docs/DEPLOYMENT_PROCEDURE.md` (Step 2):

```bash
gcloud run deploy krushi-infer \
  --source . \
  --project aikrushimitrav1 \
  --region asia-south1 \
  --memory 4Gi \
  --cpu 2 \
  --min-instances 0 \
  --max-instances 5 \
  --concurrency 1 \
  --timeout 60 \
  --no-cpu-throttling \
  --cpu-boost \
  --set-secrets "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest" \
  --set-env-vars "ENV=production,MINI_MODEL_VERSION=production,MINI_MODEL_STAGE=sft,GCS_MODEL_URI=gs://aikrushimitrav1-krushi-models/v3_18M_pro_sft/checkpoint_sft_final.pt" \
  --ingress internal \
  --no-allow-unauthenticated
```

**Must include in image:**
- `core/inference/standalone_generator.py` (latest generate + anchors)
- `factory/server_hardened.py`
- `factory/registry/`
- tokenizer files (not ignored)
- startup download of **`checkpoint_sft_final.pt`**

**Must NOT include:**
- `apps/qa_eval_app`
- full `data/` lake
- intermediate step checkpoints

Capture URL:

```bash
PYTHON_URL=$(gcloud run services describe krushi-infer \
  --region asia-south1 --project aikrushimitrav1 \
  --format='value(status.url)')
echo $PYTHON_URL
```

### 5) Point gateway at new infer
If using Node gateway (`apps/krushiverse_chat_app` → Cloud Run `krushi-api-node`):

```bash
gcloud run deploy krushi-api-node \
  --source apps/krushiverse_chat_app \
  --project aikrushimitrav1 \
  --region asia-south1 \
  --set-env-vars "NODE_ENV=production,PYTHON_INFER_URL=$PYTHON_URL,FARMER_PROXY_ENABLED=false,FREE_TIER_DAILY_LIMIT=30" \
  --set-secrets "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest" \
  --allow-unauthenticated
```

**Important for true neural parity with bulk eval:**
- Set **`FARMER_PROXY_ENABLED=false`** during validation (farmer multi-agent can bypass pure mini path)
- Or send `force_infer: true` from client for tests

**Critical wiring note (current prod):**  
Hosting rewrites `/api/**` to Firebase Function **`api`**, which prioritizes:

1. weather  
2. identity / greeting  
3. **phase-f skill anchors**  
4. RAG / optional factory.server  

Even after `krushi-infer` is up, **Function `api` will not use the new weights** unless you:

1. **Preferred:** Hosting `/api/**` → `krushi-api-node` → `krushi-infer` `/infer` with new weights, **or**  
2. Update `deploy/firebase/functions/main.py` so agri (after weather/identity) **proxies** to `PYTHON_INFER_URL` with `X-Internal-Key`, and use anchors only as **fallback** if infer fails  

Without this wiring, weights can sit on Cloud Run and chat still never loads them.

### 6) Firebase Hosting (chat UI only)
Only rebuild/redeploy if UI changed (already deployed for current shell):

```powershell
cd apps\krushiverse_chat_app\web
cmd /c "npm run build"
cd ..\..\..
cmd /c "firebase deploy --only hosting:chat --project aikrushimitrav1 --non-interactive"
```

Do **not** redeploy Functions for weights-only if gateway already hits Cloud Run.

### 7) Verification checklist (must all pass)

1. Infer cold start logs: loaded `checkpoint_sft_final.pt` without error  
2. Chat API returns **neural** metadata, not only anchors:
   - `latency_ms` roughly **1000–5000+** (not ~15 ms anchor)
   - `neural_used` / mode indicates neural
   - model/checkpoint meta references Mini v3 SFT / `checkpoint_sft_final`
   - not only `X-Chat-Path: phase-f-skill-anchor` (unless intentional fallback)
3. Smoke Phase F queries (drip, वांगी, Sigatoka, FAW, SRI, tur, biofert)  
4. Local parity (GPU machine):

```powershell
$env:PYTHONPATH='.'
python -m apps.qa_eval_app.app --suite stemmer30 --engine raw_neural
# loads local checkpoint_sft_final.pt — do not deploy this app
```

### 8) Rollback
- Cloud Run: route traffic to previous revision  
- Or revert gateway `PYTHON_INFER_URL`  
- Firebase Function anchors remain as safety net for gap skills  

---

## What is / is not deployed vs pushed

| Item | GitHub | Prod Firebase | Cloud neural weights |
|------|--------|---------------|----------------------|
| Skill anchors + Functions `main.py` / `product_anchors.py` | Committed (push if still ahead) | **Deployed** | N/A |
| Chat hosting | Committed | **Deployed** | N/A |
| `standalone_generator.py` | Committed | Only if Function fallback imports monorepo (usually **not**) | **Must be in `krushi-infer` image** |
| **`checkpoint_sft_final.pt`** | **Never (gitignored)** | **Not on Functions** | **PENDING → GCS + krushi-infer** |
| `qa_eval_app` | Partial code only | **Do not deploy** | N/A |
| Training lake / `*.jsonl` | **Do not commit** | N/A | N/A |

---

## Success criteria (definition of done)

1. GCS has `checkpoint_sft_final.pt` (~186 MB, Phase F).  
2. `krushi-infer` cold-start loads that file without error.  
3. Prod chat agri path hits `/infer` and returns **neural** latency + checkpoint meta.  
4. Sample stemmer/gap queries still correct (anchors OK as fallback only).  
5. No `.pt` or lake data committed to GitHub.  
6. `qa_eval_app` remains local-only.

---

## Files to touch for model deploy

| File / area | Action |
|-------------|--------|
| GCS bucket | Upload weights |
| Startup / Dockerfile / entrypoint for `krushi-infer` | Download `.pt` before serve |
| `.gcloudignore` / `.dockerignore` | Keep ignoring bulk `.pt`; only allowlist if baking one file |
| `factory/server_hardened.py` | Usually no change |
| Gateway env `PYTHON_INFER_URL` | Point to new service |
| `deploy/firebase/functions/main.py` **or** Hosting rewrites | Wire agri traffic to infer (**critical**) |
| `apps/qa_eval_app/**` | Leave alone for prod |

---

## Related docs

- `docs/DEPLOYMENT_PROCEDURE.md` — Cloud Run + secrets procedure  
- `docs/PRODUCT_SURFACES.md` — chat vs marketing hosting targets  
- `apps/docs/PHASE_F_BULK30_GAP_SUPER_QUALITY_PLAN.md` — gap/skill plan  
- `firebase.json` — Hosting rewrites currently → Function `api`  
- `factory/registry/` — production SFT pointer  

---

## Prompt you can paste to Gemini

```text
Read docs/PENDING_MODEL_PROD_DEPLOY.md in KrushiVerse-AI and execute the pending model production deploy:
1) Do not redeploy qa_eval_app.
2) Never commit .pt or data lake files.
3) Upload checkpoint_sft_final.pt to GCS.
4) Deploy krushi-infer so it loads that checkpoint.
5) Wire chat API (Node gateway or Function proxy) so agri traffic hits neural /infer, not only skill anchors.
6) Verify neural latency + checkpoint meta on prod chat.
7) Push code-only commits if still unpushed.
Report what you did and any blockers.
```
