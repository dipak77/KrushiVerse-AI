# AI Krushi Mitra — chat UI source

**Source of truth:** `index.source.html` (React via CDN + JSX in a `text/babel` block for editing).

**Production build** (P2): compiles JSX with esbuild → no Babel runtime in the browser.

```bash
# from apps/krushiverse_chat_app
node scripts/build_chat_ui.mjs
# or
npm run build:ui
```

Outputs:

- `deploy/firebase/public/index.html` — shell without Babel
- `deploy/firebase/public/chat-app.js` — minified precompiled app

Edit `index.source.html`, then rebuild before deploy.
