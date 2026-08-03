# AI Krushi Mitra — Chat release (single place)

**Public gateway:** Cloud Run `krushi-api-node`  
**Private model:** Cloud Run `krushi-infer`  
**UI Hosting:** Firebase target `chat` → `chat.aikrushimitra.in`  
**Version source of truth:** `apps/krushiverse_chat_app/package.json` → `version`

## Architecture (v2.0+)

```text
Browser → Hosting (public-chat)
       → /api/**  rewrite → krushi-api-node
            Auth + App Check (if enabled) + rate limit + free tier
            fast-path: identity / greeting / weather / market
            Phase F skill anchors (cheap)
            optional farmer (FARMER_PROXY_ENABLED=true only)
            last: krushi-infer /infer
```

Firebase Function `api` is **not** used for chat Hosting rewrites (kept only as legacy Gen2 service until deleted).

## One-command release

From repo root (PowerShell):

```powershell
.\scripts\release_chat_prod.ps1
# optional: -SkipUi -SkipTests -SkipDeploy -Bump patch|minor|major
```

What it does:

1. Optional semver bump in `package.json`  
2. Unit tests (`p0`–`p4`)  
3. Vite build UI → `deploy/firebase/public-chat`  
4. Deploy Cloud Run `krushi-api-node` (source)  
5. Deploy Firebase Hosting target `chat`  
6. Writes `apps/krushiverse_chat_app/RELEASE_LATEST.json` with version + timestamps  

## Manual steps

```powershell
cd apps\krushiverse_chat_app
npm test
npm run build:ui:vite

# Gateway
gcloud run deploy krushi-api-node --source . --region asia-south1 --project aikrushimitrav1 `
  --memory 512Mi --cpu 1 --min-instances 0 --max-instances 10 --concurrency 80 `
  --cpu-throttling `
  --set-env-vars "NODE_ENV=production,PYTHON_INFER_URL=https://krushi-infer-jh3wto2jya-el.a.run.app,FARMER_PROXY_ENABLED=false,NEURAL_DEFAULT=1,FREE_TIER_DAILY_LIMIT=30" `
  --set-secrets "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest" `
  --allow-unauthenticated

# Hosting (rewrites → node)
cd ..\..
firebase deploy --only hosting:chat --project aikrushimitrav1
```

## Env flags

| Variable | Default | Meaning |
|----------|---------|---------|
| `NEURAL_DEFAULT` | `1` | After anchors, call infer for remaining agri |
| `FARMER_PROXY_ENABLED` | `false` | Multi-agent farmer path (cost) |
| `ENABLE_APP_CHECK` | off unless set | Require App Check header |
| `FREE_TIER_DAILY_LIMIT` | `30` | Chats/day per UID |

## Version tracking

- Gateway version: `package.json` + `/health` JSON `version`  
- Each chat response may include `gateway_version`  
- Release stamp: `RELEASE_LATEST.json` after `release_chat_prod.ps1`  
