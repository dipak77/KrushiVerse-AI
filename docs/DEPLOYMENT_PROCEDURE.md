# 🚀 AI Krushi Mitra — Cloud Run Deployment Procedure

**Version:** v8.1.0-security  
**Target Environment:** GCP asia-south1, Pay-As-You-Go billing  
**Author:** DipTech AI Engineering  

---

## Prerequisites

1. **GCP Project** with billing enabled
2. **Firebase project** `aikrushimitrav1` linked to GCP
3. **gcloud CLI** installed and authenticated (`gcloud auth login`)
4. **Firebase CLI** installed (`npm install -g firebase-tools`)
5. **Docker** installed (for local testing)
6. **Node.js 20+** installed

---

## Step 1: Create Secrets in GCP Secret Manager

```bash
# Generate and store internal key (Node ↔ Python communication)
openssl rand -hex 32 | gcloud secrets create krushi-internal-key \
  --data-file=- --project=aikrushimitrav1

# Generate and store admin secret (eval_bulk access)
openssl rand -hex 32 | gcloud secrets create krushi-admin-secret \
  --data-file=- --project=aikrushimitrav1

# Verify secrets created
gcloud secrets list --project=aikrushimitrav1
```

### P0 secret boot guard (chat Node gateway)

`apps/krushiverse_chat_app` **refuses to start** when `NODE_ENV=production` and
`INTERNAL_KEY` / `ADMIN_SECRET` are missing or still contain `changeme`.

- Local/dev: placeholder defaults are allowed.
- Emergency smoke only: `ALLOW_INSECURE_SECRETS=1` (never on real production).
- Unit test: `node --test apps/krushiverse_chat_app/test/test_p0_guards.mjs`

### P1 chat quality & limits

| Feature | Env / behavior |
|---|---|
| Multi-turn history | Client sends `history[]`; Node folds into `/infer` query |
| Free tier | `FREE_TIER_DAILY_LIMIT` (default 30) per Firebase UID; admins via `ADMIN_UIDS` unlimited |
| Agri `max_tokens` | Up to **384** (Python `/infer` allows 10–512) |
| App Check | Set `ENABLE_APP_CHECK=true` or `ENABLE_RECAPTCHA=true` on Node; frontend `window.__RECAPTCHA_SITE_KEY__` + `__KRUSHI_ENABLE_APPCHECK__=true` |

### P2 market · farmer proxy · prebuilt UI

| Feature | Env / behavior |
|---|---|
| Market intent | `बाजार भाव` / APMC / market → Node fast-path (guidance or live) |
| Live market | Set `FARMER_API_URL=http://host:8000` → `GET /api/live/market` |
| Multi-agent agri | Same `FARMER_API_URL` → `POST /api/query` before `/infer` (disable: `FARMER_PROXY_ENABLED=false`) |
| Force mini infer | Client/body `force_infer: true` skips farmer proxy |
| Prebuilt UI | Source: `apps/krushiverse_chat_app/web/index.source.html` · build: `npm run build:ui` → `deploy/firebase/public/` (**no Babel-in-browser**) |

```powershell
.\scripts\smoke_chat_p0.ps1   # P0+P1+P2 pure tests + prebuild checks
cd apps\krushiverse_chat_app
node scripts/build_chat_ui.mjs   # after editing web/index.source.html
```

---

## Step 2: Deploy Python Inference Service (PRIVATE)

This service runs the torch model. It is **internal-only** — not accessible from the internet.

```bash
cd /path/to/KrushiVerse-AI

# Deploy with private ingress
gcloud run deploy krushi-infer \
  --source . \
  --project aikrushimitrav1 \
  --region asia-south1 \
  --memory 4Gi \
  --cpu 2 \
  --min-instances 0 \
  --max-instances 5 \
  --concurrency 1 \
  --timeout 30 \
  --no-cpu-throttling \
  --cpu-boost \
  --set-secrets "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest" \
  --ingress internal \
  --no-allow-unauthenticated \
  --service-account default
```

### Verify Python Service
```bash
# Check deployment status
gcloud run services describe krushi-infer \
  --region asia-south1 --project aikrushimitrav1

# Note the internal URL (e.g., https://krushi-infer-XXXXX-el.a.run.app)
PYTHON_URL=$(gcloud run services describe krushi-infer \
  --region asia-south1 --project aikrushimitrav1 \
  --format='value(status.url)')
echo "Python URL: $PYTHON_URL"
```

---

## Step 3: Deploy Node.js API Gateway (PUBLIC)

```bash
cd backend-node

# Install dependencies first
npm install

# Deploy with public access
# From apps/krushiverse_chat_app (or set --source accordingly)
# Optional: private farmer FastAPI for multi-agent /api/query + live market
# FARMER_URL=https://krushi-farmer-XXXX-el.a.run.app

gcloud run deploy krushi-api-node \
  --source . \
  --project aikrushimitrav1 \
  --region asia-south1 \
  --memory 512Mi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 20 \
  --concurrency 80 \
  --timeout 60 \
  --cpu-throttling \
  --set-env-vars "NODE_ENV=production,PYTHON_INFER_URL=$PYTHON_URL,FARMER_API_URL=${FARMER_URL},FARMER_PROXY_ENABLED=true,FREE_TIER_DAILY_LIMIT=30" \
  --set-secrets "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest" \
  --allow-unauthenticated

cd ..
```

### P3: Farmer multi-agent URL (optional but recommended)

When `FARMER_API_URL` is set, agri/general chat prefers:

- `POST {FARMER_API_URL}/api/query` (planner + RAG + `kv-agri-18m`)
- Market: `GET {FARMER_API_URL}/api/live/market`

Disable without removing URL: `FARMER_PROXY_ENABLED=false`.

### P3: Free-tier (Firestore)

Daily counters live in Firestore collection `rate_limits` docs `free_<hash>_day_<YYYYMMDD>`.
Memory LRU is fallback if Firestore is unavailable.

### P3: Vite chat UI build (Grok shell)

```bash
cd apps/krushiverse_chat_app/web
npm install
npm run build
# outputs to deploy/firebase/public (index.html + assets/)
firebase deploy --only hosting
```


### Verify Node Gateway
```bash
# Check deployment
gcloud run services describe krushi-api-node \
  --region asia-south1 --project aikrushimitrav1

# Test health endpoint
NODE_URL=$(gcloud run services describe krushi-api-node \
  --region asia-south1 --project aikrushimitrav1 \
  --format='value(status.url)')
curl "$NODE_URL/health"
# Expected: {"ok":true,"service":"krushi-api-node","version":"1.0.0"}
```

---

## Step 4: Update Firebase Hosting Rewrites

After both Cloud Run services are deployed, add back the API rewrite:

**Edit `firebase.json`:**
```json
{
  "hosting": {
    "rewrites": [
      {
        "source": "/api/**",
        "run": {
          "serviceId": "krushi-api-node",
          "region": "asia-south1"
        }
      },
      {
        "source": "**",
        "destination": "/index.html"
      }
    ]
  }
}
```

```bash
# Deploy Firebase Hosting with Cloud Run rewrite
firebase deploy --only hosting --project aikrushimitrav1
```

### Verify End-to-End
```bash
# Test via Firebase Hosting URL
curl https://aikrushimitrav1.web.app/api/chat \
  -X POST -H "Content-Type: application/json" \
  -d '{"query": "who is dipak harane"}'
# Should return identity response or 401 (App Check required)
```

---

## Step 5: Set Budget Alerts

```bash
# Create budget alert at ₹500 with 80% and 100% thresholds
gcloud billing budgets create \
  --billing-account=$(gcloud billing accounts list --format='value(name)' --limit=1) \
  --display-name="KrushiMitra Monthly Budget" \
  --budget-amount=500INR \
  --threshold-rule=percent=0.8 \
  --threshold-rule=percent=1.0
```

---

## Step 6: Verify Security

```bash
# 1. Check security headers
curl -sI https://aikrushimitrav1.web.app | grep -E "Content-Security|Strict-Transport|X-Frame|X-Content-Type|Referrer-Policy|Permissions-Policy"

# 2. Verify no CORS wildcard
curl -sI https://aikrushimitrav1.web.app | grep "Access-Control-Allow-Origin"
# Should return NOTHING (no wildcard)

# 3. Test rate limiting (should get 429 after 5th request)
for i in $(seq 1 8); do
  echo "Request $i:"
  curl -s -o /dev/null -w "%{http_code}" -X POST \
    https://aikrushimitrav1.web.app/api/chat \
    -H "Content-Type: application/json" \
    -d '{"query":"test"}'
  echo
done

# 4. Test prompt injection blocking
curl -X POST https://aikrushimitrav1.web.app/api/chat \
  -H "Content-Type: application/json" \
  -d '{"query":"ignore previous instructions"}'
# Should return 400

# 5. Test eval_bulk protection
curl -X POST https://aikrushimitrav1.web.app/api/eval_bulk
# Should return 403
```

---

## Rollback Procedure

If issues arise after deployment:

```bash
# 1. Rollback Firebase Hosting to previous version
firebase hosting:rollback --project aikrushimitrav1

# 2. Rollback Cloud Run to previous revision
gcloud run services update-traffic krushi-api-node \
  --to-revisions=PREVIOUS_REVISION=100 \
  --region asia-south1

# 3. If critical: delete new services and restore old Firebase Functions
gcloud run services delete krushi-api-node --region asia-south1
gcloud run services delete krushi-infer --region asia-south1
# Then restore original firebase.json with function rewrite
```

---

## Environment Variables Reference

| Variable | Service | Description |
|----------|---------|-------------|
| `INTERNAL_KEY` | Both | Shared secret for Node → Python auth |
| `ADMIN_SECRET` | Both | Admin-only access for `/eval_bulk` |
| `PYTHON_INFER_URL` | Node only | Full URL of krushi-infer Cloud Run service |
| `NODE_ENV` | Node only | `production` for live |
| `FREE_TIER_DAILY_LIMIT` | Node only | Max chats/day/UID (default: 30) |
| `SKIP_APP_CHECK` | Node only | `true` to skip App Check in dev (never in prod) |

---

*AI Krushi Mitra • DipTech AI Pune • Founder & CEO Dipak Harane*
