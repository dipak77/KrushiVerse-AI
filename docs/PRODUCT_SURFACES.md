# Product surfaces — AI Krushi Mitra / KrushiVerse

**Layout / deploy lanes:** see [`PRODUCT_ARCHITECTURE.md`](PRODUCT_ARCHITECTURE.md) (public vs factory vs internal vs serve). Do **not** split the repo into `client/` vs `server/`.

Top-tier style split: **marketing domain** vs **product apps** on subdomains.

| Host | App | Status | Source |
|------|-----|--------|--------|
| `aikrushimitra.in` / `www` | Product site (overview, blog, releases, about) | Live build path | `products/marketing` → `deploy/firebase/public` |
| `chat.aikrushimitra.in` | AI Krushi Mitra chat | Live product | `products/chat` → `deploy/firebase/public-chat` |
| `dashboard.aikrushimitra.in` | Farmer client dashboard | Parked (future) | `products/farmer/ui/web` |

## Local review

```bash
# Marketing (main product story)
cd products/marketing && npm install && npm run dev
# http://127.0.0.1:5175

# Chat product
cd products/chat/web && npm run dev
# http://127.0.0.1:5174
```

CTAs on the marketing site open the chat URL (`VITE_CHAT_URL`, default local `5174`).

## Build

```bash
cd products/marketing && npm run build   # → deploy/firebase/public
cd products/chat/web && npm run build # → deploy/firebase/public-chat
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

`products/chat/index.js` allows:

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
