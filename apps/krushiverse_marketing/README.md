# AI Krushi Mitra — Marketing site

**Main domain product site** for [aikrushimitra.in](https://aikrushimitra.in).

| Host | Role |
|------|------|
| `aikrushimitra.in` | This app — product overview, blog, releases, about |
| `chat.aikrushimitra.in` | Chat product (`apps/krushiverse_chat_app`) |
| `dashboard.aikrushimitra.in` | Farmer client (later) |

## Dev

```bash
cd apps/krushiverse_marketing
npm install
npm run dev
# → http://127.0.0.1:5175
```

Chat UI (separate terminal):

```bash
cd apps/krushiverse_chat_app/web
npm run dev
# → http://127.0.0.1:5174
```

“Try Chat” CTAs open `VITE_CHAT_URL` (local default `http://127.0.0.1:5174`).

## Build

```bash
npm run build
# → deploy/firebase/public  (main Hosting site)
```

Chat build target: `deploy/firebase/public-chat` (see chat `vite.config.ts`).

## Firebase multi-site (production)

1. Create Hosting sites: default (or `www`) + `chat` (+ later `dashboard`).
2. Map custom domains:
   - `aikrushimitra.in` / `www` → marketing site
   - `chat.aikrushimitra.in` → chat site
3. Apply targets (example):

```bash
firebase target:apply hosting www aikrushimitrav1
firebase target:apply hosting chat YOUR_CHAT_SITE_ID
firebase deploy --only hosting:www,hosting:chat
```

See root `firebase.json` multi-hosting config and `docs/PRODUCT_SURFACES.md`.
