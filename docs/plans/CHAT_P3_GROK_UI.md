# Chat App Phase P3 — Grok-style UI + production hardening

**Status:** COMPLETE  
**Depends on:** Chat P0–P2 (auth honesty, history, free-tier, market, farmer proxy, prebuild)

## Goals

1. **Grok-type chat UI** — clean dark shell, overview landing, session rail, centered thread, composer.
2. **Full Vite + TypeScript rewrite** — no React CDN, no Babel runtime.
3. **Firestore free-tier** — durable daily chat counters (not only in-memory LRU).
4. **Deploy wiring** — `FARMER_API_URL` documented and set on Cloud Run Node gateway.

## Architecture

```text
apps/krushiverse_chat_app/web/   ← Vite/TS source of truth
        │  npm run build
        ▼
deploy/firebase/public/          ← index.html + assets (Hosting)
        │  /api/** rewrite
        ▼
Node gateway (krushiverse_chat_app)
  free-tier → Firestore rate_limits/free_*
  agri → FARMER_API_URL/api/query (optional)
  else → PYTHON_INFER_URL/infer
```

## UI layout (Grok-like)

| Region | Role |
|---|---|
| Left rail | New chat, history search, sessions |
| Main | Overview (empty) or message thread |
| Bottom | Composer (Enter send, Shift+Enter newline) |
| Overview | Product intro + capability chips → seed query |

## Out of scope (later)

- True SSE streaming tokens  
- Full vision/voice STT  
- i18n framework beyond mr/en strings  
