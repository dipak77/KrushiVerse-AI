# AI Krushi Mitra — chat UI (P3 Vite / Grok shell)

## Source of truth (P3+)

```text
web/
  src/           React + TypeScript (Grok-style UI)
  index.html
  package.json
```

Legacy: `index.source.html` + esbuild (`npm run build:ui` from parent) kept for rollback.

## Dev

```bash
cd apps/krushiverse_chat_app/web
npm install
npm run dev
# http://127.0.0.1:5174  (proxies /api → :3000)
```

Run Node gateway on :3000 with Firebase credentials for full chat.

## Production build → Firebase Hosting

```bash
cd apps/krushiverse_chat_app/web
npm install
npm run build
# writes deploy/firebase/public/index.html + assets/
```

Env (optional `.env`):

```
VITE_FIREBASE_API_KEY=...
VITE_FIREBASE_APP_ID=...
VITE_RECAPTCHA_SITE_KEY=...
VITE_ENABLE_APPCHECK=true
VITE_API_BASE=
```
