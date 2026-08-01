# AI Krushi Mitra — chat UI (Vite + real Firebase)

## Firebase project

## Product surfaces

| Host | Role |
|------|------|
| `aikrushimitra.in` | Marketing / product / blog / releases (`apps/krushiverse_marketing`) |
| `chat.aikrushimitra.in` | **This chat app** |
| `dashboard.aikrushimitra.in` | Farmer dashboard (later) |

See `docs/PRODUCT_SURFACES.md`.

Build output: `deploy/firebase/public-chat` (Firebase Hosting target **`chat`**).

**`aikrushimitrav1`** — web app config (from Firebase console):

```js
const firebaseConfig = {
  apiKey: "AIzaSyBAZwxUXakoa8agkZgUOoQCtpXBKKtCQVI",
  authDomain: "aikrushimitrav1.firebaseapp.com",
  databaseURL: "https://aikrushimitrav1-default-rtdb.asia-southeast1.firebasedatabase.app",
  projectId: "aikrushimitrav1",
  storageBucket: "aikrushimitrav1.firebasestorage.app",
  messagingSenderId: "947961081206",
  appId: "1:947961081206:web:22d19e36b55363740e1e57",
  measurementId: "G-BLFJKVCQ3Z",
};
```

Env files: `.env`, `.env.development`, `.env.production` (see `.env.example`).

## Local (real Google + real model via prod gateway)

```bash
cd apps/krushiverse_chat_app/web
npm install
npm run dev
# http://127.0.0.1:5174
```

- Vite proxies `/api` + `/health` → `VITE_API_PROXY_TARGET` (default **https://aikrushimitrav1.web.app**)
- Sign in with Google; chat uses production Node gateway → real model path
- Firebase Console → Authentication → Settings → Authorized domains: add `localhost`

### Local Node gateway instead of prod

```bash
# terminal A — needs GOOGLE_APPLICATION_CREDENTIALS for Firebase Admin
cd apps/krushiverse_chat_app
set FARMER_API_URL=http://127.0.0.1:8000
set PYTHON_INFER_URL=http://127.0.0.1:8080
node index.js

# terminal B
# in web/.env.local:
# VITE_API_PROXY_TARGET=http://127.0.0.1:3000
npm run dev
```

### Mock-only UI (no Firebase)

```
VITE_LOCAL_REVIEW=true
```

## Production build + Hosting

```bash
cd apps/krushiverse_chat_app/web
npm run build
# → deploy/firebase/public

# from repo root
firebase deploy --only hosting --project aikrushimitrav1
```

Hosting rewrites (`firebase.json`):

- `/api/**`, `/health`, `/ready` → Cloud Run **`krushi-api-node`** (asia-south1)
- `**` → SPA `index.html`

`VITE_API_BASE=` empty → same-origin API (recommended).
