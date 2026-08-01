# Product surfaces — AI Krushi Mitra / KrushiVerse

Top-tier style split: **marketing domain** vs **product apps** on subdomains.

| Host | App | Status | Source |
|------|-----|--------|--------|
| `aikrushimitra.in` / `www` | Product site (overview, blog, releases, about) | Live build path | `apps/krushiverse_marketing` → `deploy/firebase/public` |
| `chat.aikrushimitra.in` | AI Krushi Mitra chat | Live product | `apps/krushiverse_chat_app` → `deploy/firebase/public-chat` |
| `dashboard.aikrushimitra.in` | Farmer client dashboard | Planned | `apps/farmer_client_app/ui/web` (later) |

## Local review

```bash
# Marketing (main product story)
cd apps/krushiverse_marketing && npm install && npm run dev
# http://127.0.0.1:5175

# Chat product
cd apps/krushiverse_chat_app/web && npm run dev
# http://127.0.0.1:5174
```

CTAs on the marketing site open the chat URL (`VITE_CHAT_URL`, default local `5174`).

## Build

```bash
cd apps/krushiverse_marketing && npm run build   # → deploy/firebase/public
cd apps/krushiverse_chat_app/web && npm run build # → deploy/firebase/public-chat
```

## Firebase Hosting (multi-site)

`firebase.json` defines two targets: **`www`** (marketing) and **`chat`** (chat app + API rewrites).

### Recommended production setup

1. In Firebase Console → Hosting, create a **second site** (e.g. `aikrushimitra-chat`).
2. Apply targets:

```bash
firebase target:apply hosting www aikrushimitrav1
firebase target:apply hosting chat aikrushimitra-chat
```

3. Custom domains:
   - `aikrushimitra.in` + `www.aikrushimitra.in` → **www** site
   - `chat.aikrushimitra.in` → **chat** site
   - later `dashboard.aikrushimitra.in` → dashboard site

4. Deploy:

```bash
firebase deploy --only hosting:www,hosting:chat --project aikrushimitrav1
```

> Note: Until a separate chat Hosting site exists, both targets may point at the default site ID in `.firebaserc` for scaffolding only — **do not deploy both to the same site** or one will overwrite the other. Create the second site first.

## Gateway CORS

`apps/krushiverse_chat_app/index.js` allows:

- `https://aikrushimitra.in`, `www`, `chat.aikrushimitra.in`, `dashboard.aikrushimitra.in`
- local Vite ports `5174` (chat), `5175` (marketing)

## Auth / Firebase

Authorized domains (Firebase Console → Authentication → Settings) should include:

- `aikrushimitra.in`
- `www.aikrushimitra.in`
- `chat.aikrushimitra.in`
- `localhost`

## Product story (what each page is for)

- **Home** — hero, product surfaces, capabilities, latest release + blog teaser, primary CTA → chat
- **Product** — domain architecture, surface detail, capabilities
- **Blog** — product notes & engineering posts
- **Releases** — versioned changelog
- **About** — DipTech AI / company

Chat app remains a focused conversation product; it links back to the main product site for story, blog, and releases.
