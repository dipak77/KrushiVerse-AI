# Prod chat API + model path — security & cost review

**Date:** 2026-08-03  
**Surfaces:** `krushiverse_chat_app` UI · Firebase Hosting `chat` · Function `api` · Cloud Run `krushi-infer` / `krushi-api-node`

---

## Architecture (what is actually live)

```text
Browser (chat.aikrushimitra.in)
  → Firebase Hosting (static SPA)
  → rewrite /api/** → Cloud Function api (asia-south1)   ← PRIMARY chat API
       1 weather Open-Meteo
       2 identity / greeting
       3 Phase F product anchors
       4 scripted agri cards
       5 flagship JSON RAG
       6 neural proxy (optional, last) → krushi-infer /infer
       7 safe fallback menu

Cloud Run krushi-api-node  ← EXISTS, hardened (App Check, Auth, free tier)
  but Hosting does NOT rewrite to it today

Cloud Run krushi-infer     ← private-ish (unauth /infer → 403)
  2Gi / 1 CPU / concurrency 20 / max 3 / min 0 / timeout 300 / CPU throttling
```

**Important:** UI code under `apps/krushiverse_chat_app` can talk to Node gateway in some envs; **prod Hosting chat rewrites to Function `api` only** (`firebase.json`).

---

## What is already good (cost + safety)

| Item | Status |
|------|--------|
| Anchors / scripted / RAG before neural | Yes — most traffic never wakes torch |
| `NEURAL_DEFAULT=0` by default | Neural not every agri query |
| Degenerate neural quality gate | Rejects “suitable Major…” loops |
| No `TestClient(factory.server)` on edge | Removed (OOM risk) |
| `.pt` not in Functions package | firebase ignore `**/*.pt` |
| CORS allowlist (no `*`) | Product origins only |
| Per-instance rate limit | ~30 POST/min/IP (weak but present) |
| Debug endpoint | Needs `X-Admin-Secret` |
| krushi-infer unauth `/infer` | **403** from public internet |
| Cloud Run cost tune | 2Gi/1CPU/c20/max3/min0/throttle |
| Node gateway design | App Check + Firebase Auth + free tier + injection filter |

---

## Critical / high issues (remaining or fixed in this pass)

### CRITICAL

| ID | Issue | Risk | Status |
|----|--------|------|--------|
| C1 | **Function `/api/chat` has no Firebase Auth / App Check** | Anyone can POST (curl) → bill Function + Open-Meteo + optional neural | **Open** — Hosting uses Function, not Node |
| C2 | **Public unauthenticated chat** | Abuse / scraping / cost spike | **Open** (C1) |
| C3 | **Secrets in `deploy/firebase/functions/.env`** loaded at deploy | Key leak if repo/CI compromised; Firebase injects into runtime | **Mitigate:** Secret Manager only; rotate if shared |
| C4 | **Dual backends** Function vs Node | Node has auth; Function does not → weakest path is live path | **Open** until Hosting → Node rewrite |

### HIGH (cost)

| ID | Issue | Risk | Status |
|----|--------|------|--------|
| H1 | **`force_infer: true` was public** | Could force expensive `/infer` | **Fixed:** requires `X-Admin-Secret` |
| H2 | **torch in Function requirements** | Huge image, cold start, deploy storage | **Fixed:** slim requirements (no torch) |
| H3 | **No query max length on Function** | Huge body → CPU/mem | **Fixed:** truncate 500 chars |
| H4 | **In-memory rate limit** | Resets per instance; bypass with multi-IP / multi-instance | **Open** — use Cloud Armor / Node / Firestore |
| H5 | **Function concurrency 50 × max 3** | Burst cost on abuse | **Open** — consider concurrency 10–20 |
| H6 | **krushi-infer concurrency 20 + 2Gi + torch** | Parallel generates → OOM → retries → bill | **Watch** — lower concurrency if OOM logs |
| H7 | **Open-Meteo on every weather query** | External + Function time | Acceptable; cache already in weather service if used |
| H8 | **Soft RAG min_score 0.8** | More RAG hits (cheap) vs fallback | OK for cost |

### HIGH (quality / product)

| ID | Issue | Risk | Status |
|----|--------|------|--------|
| Q1 | Prod neural weights ≠ Phase F local quality | Garbage if neural used | Neural last + gate; edge cards cover gaps |
| Q2 | UI labels “Mini v3” on non-neural paths | Trust | Partially fixed (`edge-agri-card`) |
| Q3 | RAG may return generic/wrong crop facts | Farmer safety | Monitor; prefer anchors for critical doses |

### MEDIUM (security)

| ID | Issue | Risk | Status |
|----|--------|------|--------|
| M1 | Rate limit by `X-Forwarded-For` first hop | Spoofable depending on platform | Prefer platform-authenticated IP |
| M2 | No injection blocklist on Function (Node has 26 patterns) | Prompt abuse | Add minimal blocklist or route via Node |
| M3 | CORS defaults missing Origin to chat host | OK for same-origin rewrite | OK |
| M4 | `ADMIN_SECRET` in Function env | High privilege | Secret Manager + rotation |
| M5 | Health endpoints public | Info only | OK |

---

## Bill / cost attack surface (current)

```text
Attacker without auth (today on Function):
  POST /api/chat  × N
    → Function bill (1 GiB-s)
    → if weather: Open-Meteo
    → if agri: anchors/RAG (cheap)
    → neural only if NEURAL_DEFAULT=1 OR admin force_infer
    → rate limit 30/min/IP per instance (weak)

krushi-infer:
  Not publicly callable without IAM/auth (403 observed)
  Cost only when Function proxy succeeds with key + force/default
```

**Highest bill risk remaining:** unauthenticated Function spam (C1) and turning on `NEURAL_DEFAULT=1` globally.

**Lowest bill path (current default):** anchors + RAG + weather, min instances 0.

---

## Chat UI (`apps/krushiverse_chat_app/web`)

| Item | Notes |
|------|--------|
| Auth modal / Google login | Present in UI |
| API client | `POST /api/chat` same-origin; timeout 25s |
| force_infer from client | Not required for normal UX |
| App Check flag | Configurable; must be on in prod console |

When Hosting hits **Function**, UI Auth does **not** protect the backend unless Function verifies ID token (it currently does not).

When traffic goes to **Node** (`verifyAppCheck` + `verifyFirebaseAuth`), free tier + injection + rate limits apply.

---

## Recommended next actions (priority)

### P0 — cost + security (do soon)

1. **Rewrite Hosting `/api/**` → Cloud Run `krushi-api-node`** (or verify ID token + App Check inside Function).  
2. **Rotate** `INTERNAL_KEY` / `ADMIN_SECRET` if ever committed/shared; move to Secret Manager.  
3. Keep **`NEURAL_DEFAULT=0`** until Phase F weights proven on `krushi-infer`.  
4. Redeploy Function with slim requirements + force_infer admin gate (this doc’s code fixes).

### P1 — cost hardening

5. Function: lower `concurrency` 50 → 15, keep `max_instances=3`.  
6. Infer: if OOM, either memory 4Gi **or** concurrency 4–8 (not both high).  
7. Budget alert ₹500 (DEPLOYMENT_PROCEDURE).  
8. `cloud_cost_optimizer.ps1` monthly — prune images/revisions.

### P2 — product quality

9. Deploy Phase F `checkpoint_sft_final.pt` to infer only when quality smoke passes.  
10. Expand anchors for remaining weak free-form agri (not full neural for everything).

---

## Request path cheatsheet (prod)

| Query type | Expected path | Approx cost |
|------------|---------------|-------------|
| नमस्कार | `identity` / greeting | Tiny Function |
| ऊस पाणी चिकण | `phase-f-skill-anchor` | Tiny Function |
| Weather | `open-meteo-live` | Function + external API |
| Scheme/agri miss anchors | `flagship-rag-*` | Function CPU |
| force_infer + admin | `neural-krushi-infer` | Function + CR 2Gi |
| Random spam | rate limit / RAG / fallback | Function only (if no neural) |

---

## Files touched for this review pass

- `deploy/firebase/functions/main.py` — query cap, admin-only force_infer, path notes  
- `deploy/firebase/functions/requirements.txt` — drop torch/fastapi stack  
- `docs/PROD_CHAT_SECURITY_COST_REVIEW.md` — this file  
