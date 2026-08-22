# KrushiVerse-AI — Phased Improvement Plan
**Branch:** `feature/refactor-KrushiVerse-ai`  **Date:** 2026-08-22  **Author:** Muse Spark (OpenCode)

> This plan is response to the 18-issue security/product review (plus 8 missed this pass). It prioritizes **farmer harm** first, then ships **Vision image analysis as prod-ready** without breaking the existing Marathi-first happy path.

---

## 0) Current Baseline (what already ships)

- **Gateway (`products/chat/index.js:1`)**: Node-first `krushi-api-node` — App Check → hybrid rate limit (LRU 50k + Firestore daily) → validation → injection blocklist → `queryCache` 500/5m → circuit breaker → proxy to Python `krushi-infer`.
- **Fast paths**: Marathi identity/greeting/weather/scheme + market + Phase F skill cards (`lib/p4_anchors.js:54`) + optional farmer proxy → `/infer`.
- **Response contract v2 (`lib/response_schema.js:360`)**: `kind`, `premium`, `modules` (`stage_gallery`, `weather`, `market`, `safety`), `localizedSuggestions`, `think` stripped at public boundary.
- **Web (`products/chat/web`)**: Vite+React, Firebase Auth (Google only), `Composer.tsx:394`, `api.ts:314`, `client_vision.ts:345` (mock), `PlantVisualGallery.tsx:374`, Tailwind `agri` palette, `forge` storage bucket `aikrushimitrav1.firebasestorage.app`.
- **Data**: `asset_manifest.json:48` WebP (illustrative placeholders, `is_verified:false`), `skills_db.json`, `crop_taxonomy.json` (22 crops with `hi` names).
- **Tests**: 90/90 green (`test_*`), `check-assets` OK, `tsc` clean, `py_compile` OK after last commit `1e07773c`.

**Dominant live-path risks (review):** Hindi weather/crop chips miss gates → `force_neural:true` → invented temps/chemistry; photo-gated chemistry has no upload; cache not keyed on `has_photo`; Pune default forecast; synth docs cited as ICAR.

---

## 1) Issue Inventory (mapped to files)

| # | Severity | File:Line | Title | Root Cause |
|---|----------|-----------|-------|------------|
| 1 | bug | `index.js:340`, `product_router.py:57` | Hindi weather never hits live weather | `WEATHER_EXPLICIT_RE` Marathi/English only; `मौसम/बारिश` → `general` + `force_neural:true` |
| 2 | bug | `p4_anchors.js:39`, `index.js:347` | Hindi crop chips skip safety gates | `mentions()`/`AGRI_KEYWORDS` Marathi/English only; taxonomy `hi` unused; `इल्ली` not gated |
| 3 | bug | `Composer.tsx:291`, `api.ts:115` | Camera hardcoded off; UI never sends `has_photo` | `false &&` camera, `api.ts` never binds upload to storage |
| 4 | bug | `index.js:870` | Client boolean unlocks chemistry | `has_photo` trusted from JSON; no hash/scan/AppCheck |
| 5 | bug | `p1_chat.js:72`, `index.js:316` | Cache not keyed on `has_photo` | `queryCache` global, key omits photo/crop/stage |
| 6 | bug | `index.js:573`, `WeatherCard.tsx:84` | Weather defaults to Pune | `extractCity` falls back to Pune with amber hint |
| 7 | bug | `p4_anchors.js:770` | “Name crop” when cotton already named | Catch-all `fallback` ignores `extractCropId` |
| 8 | bug | `agri_chat_service.py:74` | Ungrounded chemicals still returned | Clears citations only, not `answer_text` |
| 9 | bug | `hybrid_retriever.py:54` | Synth training cited as ICAR | Loads `synth_pro_30k.jsonl`, default `source="ICAR Whitelist"` |
| 10 | bug | `index.js:434` | Farmer proxy always `FARM_101` | Hardcoded demo farm |
| 11 | bug | `product_router.py:162` | Thanks/identity wins over agri | Python classifies before agri; Node stricter |
| 12 | suggest | `p0_guards.js:88` | Sanitizer is footer-only | Only appends PPE footer when pattern matches |
| 13 | suggest | `response_schema.js:360`, `p1_chat.js:123`, `settings.ts:27` | Hindi collapses to Marathi | Templates Marathi; token `includes` hits `का` in `कापूस` |
| 14 | suggest | `LoginPage.tsx:47`, `api.ts:15` | Google-only, no mic, 65s blocking | Low-literacy/low-connectivity mismatch |
| 15 | suggest | `p4_anchors.js:158`, `response_schema.js:289` | Fertilizer emits bags/ml without stage/soil/area | Doses in `direct_answer` before `input_requirements` |
| 16 | suggest | `crop_context_extractor.js:73`, `index.js:752` | Follow-up `हे/किती` mis-rewrites | Treats pronoun alone as crop follow-up |
| 17 | suggest | `intent_router.js:56` | `routeIntent` test-only | Not wired to `/api/chat`; divergence risk |
| 18 | nit | `web/.env.*:1`, `config.ts:34` | Secret scan note | Vite env clean — keep `apiKey` out of git |
| — | perf | `vite.config.ts:36`, `Composer.tsx:103`, `index.html:5` | Bundle no split, 2× memory, viewport `maximum-scale=1` | Single chunk >800 KB, base64 + blobURL, WCAG fail |
| — | sec | `firestore.rules:1`, `storage.rules` ∅ | Rules lack field/size validation, no Storage rules | Arbitrary `messages` |
| — | api | `index.js:193`, `main.py:220` | CORS missing `X-Client-Lang/Version` | Preflight fails on strict browsers |
| — | db | `index.js:221`, `main.py:112` | Rate limit mismatch, not distributed | Node 10/60 vs Python 30/60 |

---

## 2) Phased Plan (farmer-harm first)

### Phase 0 — Baseline Integrity ✅ Done (`1e07773c`)
- Restore real visuals as illustrative placeholders (48 WebP), `check-assets` truth gate, tests 90/90, deploy sync.
- **Exit criteria:** `npm test` green, `check-assets` OK, no orphan `svg`.

### Phase 1 — Vision Foundation: Upload + Server-Verified `has_photo` (no breakage)
**Goal:** Camera works, upload is verified, chemistry gate can’t be spoofed, cache safe.
- **Backend (`index.js`)**
  - Add `POST /api/vision/upload` (multipart `multer` 15 MB) **and** keep `image_base64` path; validate magic bytes (JPEG/PNG/WebP), strip `data:image/...;base64,` prefix, size/type, App Check optional, Firebase ID token required, per-uid rate limit 20/min.
  - Store to Firebase Storage `vision/<uid>/<hash>.webp` (uid-scoped, `contentType:image/*`, metadata `uid, sha256, createdAt`), generate `imageHash` + `imageUrl` (signed 1h or `storage://` ref).
  - **Never trust client booleans** (`index.js:870`): set `hasPhoto=!!imageHash`, `hasPhotoVerified=visionResult.passedScan`. Ignore `req.body.has_photo*`.
  - Fix `chatCacheKey` (`p1_chat.js:72`): include `has_photo`, `imageHash`, `cropId`; or **skip caching** for `kind=agri_advisory` with `hasPhoto` variance; scope cache per-uid or `uid+query`.
  - Add `multer` + `express.json` coexistence; return `413` with Marathi message on `>15 MB`; propagate `X-Request-ID`.
- **Frontend (`web`)**
  - `Composer.tsx`: remove `false &&` camera, enable `capture="environment"` + `accept="image/*,image/heic,image/heif"`; fix `maximum-scale=1` → `viewport-fit=cover`; touch targets `h-11 w-11` (44 px), textarea `text-[16px]` (no iOS zoom), define `.safe-bottom` (`env(safe-area-inset-bottom)`), revoke `URL.createObjectURL` on remove/unmount, compress via canvas (max 1280 px, `toBlob` 0.8, ~300 KB), limit 1–3 images, progress + `AbortController`.
  - `api.ts`: `compressImage(file)` helper; strip prefix; send `image_base64` (or `FormData` when `File`); include `X-Firebase-AppCheck` if present; map `429/413` to Marathi errors; surface gateway `504` body (don’t discard).
  - `client_vision.ts`: **deprecate mock** — only used as offline fallback when `fetch` fails and no `imageHash`; never emit `field_photo/0.94`.
- **DB/Sec**
  - `storage.rules`: `allow write: if request.auth!=null && request.resource.size < 15*1024*1024 && request.resource.contentType.matches('image/.*') && request.auth.uid==resource.metadata.uid`; `allow read: if request.auth.uid==resource.metadata.uid || isAdmin`.
  - `firestore.rules`: validate `messages: size<=60`, `content.size<=4000`, `keys.hasOnly([...])`, `sessionId.matches(/^sess_[a-z0-9]{8,}$/)`; add TTL index for `rate_limits.expiresAt`.
- **Tests (non-breaking)**
  - `test_vision_upload.mjs`: magic-byte, size, prefix strip, App Check missing, per-uid limit.
  - `test_p1_chat` extended: cache key varies on `has_photo`/`imageHash`; disease cards not cached.
  - `composer` render test: camera visible on 375 px, 44 px targets, revoke called.
- **Exit criteria:** `POST /api/vision/upload` returns `imageHash`; `POST /api/chat` with client `has_photo:true` but no upload still returns `needs_photo` (gated); cache not poisoned; `check-assets`/`tsc` green.

### Phase 2 — Vision Intelligence: Diagnosis + Gated Chemistry (prod-ready vision)
**Goal:** Photo → grounded diagnosis → gated chemistry, `stage_gallery` truthful, no invented temps.
- **Backend**
  - `lib/vision_engine.js` (new real engine, replaces `client_vision` confidence): heuristic crop detection from `crop_taxonomy.json` + provider hook (`PYTHON_VISION_URL` env) for TF/ONNX; if model unavailable → return `confidence:0.55, needs_more_photos:true` (never 0.94 mock). Evidence always `illustration` until `is_verified:true` + ICAR source_url.
  - `p4_anchors.js`: route disease cards through `visionResult`; `hasPhotoVerified` gates `chemical` sections; when `!hasPhoto` return `needs_photo` module with 3-photo guide + district officer escalation, never full dose. Localize `needs_photo` to `hi` (Hindi template).
  - `p0_guards.js`: `sanitizeNeuralChemicalOutput` → **gate, not footer**: if `!hasPhotoVerified` and neural text contains `\b\d+(\.\d+)?\s*(ml|ग्रॅम|g|किलो)\b` + known active → strip dose block or replace with `needs_photo` card. Require `active ∈ verified_table` with `PHI/REI`.
  - `agri_chat_service.py:74`: on `ungrounded_chemical:*` **replace answer** with IPM/`needs_photo` (don’t just clear citations); `hybrid_retriever.py:54`: **never load** `synth_pro_30k.jsonl`; require `source_url.startsWith('https://')` + ICAR/SAU domain before `grounding_passed=true`.
  - `proxyFarmerQuery:434` → `farm_id=uid ? farm_${sha256(uid).slice(0,10)} : undefined` (already patched; verify empty defaults).
- **Frontend**
  - `PlantVisualGallery.tsx`: only render `stage_gallery` stages with `image` present (`response_schema.js:148` already patched); add “Upload 3 photos (whole plant, affected leaf close-up, underside)” CTA when `kind=needs_photo`; `fetchpriority=high` for first image, `width/height` from manifest, `touch-action:pan-y` fix slider scroll conflict.
  - `PremiumAnswer.tsx`: render `needs_photo` + `safety` modules; show `confidence` as `LOW|MEDIUM|HIGH` with Marathi/Hindi labels, never `field_photo` for illustrative.
- **Tests**
  - `test_vision_engine.mjs`: real engine returns `is_neural_cv` only when provider ok; confidence `<0.75` without photo; `needs_photo` card has escalation.
  - `test_p4_anchors`: Hindi `कपास में गुलाबी इल्ली` → `needs_photo` (not neural); English/Marathi parity.
  - `test_farmer` (new): `ungrounded_chemical` replaces answer; synth not in retriever.
- **Exit criteria:** `कापूस बोंड अळी` w/ photo → diagnosis + gated chemistry + `stage_gallery` (healthy only until verified); w/o photo → `needs_photo` + IPM without ml dose; no `force_neural` dose; tests green; Vision prod-ready per acceptance below.

### Phase 3 — Hindi & Routing Reliability
**Goal:** Hindi chips hit live paths; routing single source of truth; crop follow-up correct.
- `index.js:340` `WEATHER_EXPLICIT_RE` ← add `मौसम/बारिश/पूर्वानुमान/गर्मी/ठंड/बरसात/वर्षा/बादल` (already patched in plan) + fail-closed: unmatched weather-like never `force_neural:true`.
- `AGRI_KEYWORDS`/`AGRI_DOSE_KEYWORDS` ← drive from `crop_taxonomy.json` `hi`/`mr`/`en` + Hindi pest terms (`इल्ली/सफेद मक्खी/छिड़काव/दवा/खाद`). `mentions()` → word-boundary `RegExp(\b${esc}\b, 'iu')` not `includes` (fixes `का` ⊂ `कापूस`).
- `p4_anchors.js:770` catch-all: if `extractCropId` has crop → route to crop IPM/`needs_photo`, don’t ask “name crop”.
- `product_router.py:162` unify with Node: `thanks/identity` only when whole utterance matches or no agri/weather token; extract shared `shared/intent_rules.json`.
- `crop_context_extractor.js:73`: require `pronoun+absenceOfNewIntent` (weather/scheme/new crop) before prepending crop; ignore bare `हे/किती` < 80 chars.
- `intent_router.js:56`: delete or wire `routeIntent` into `/api/chat` so tests gate prod path.
- `response_schema.js`: add `hi` suggestion set, `weather/scheme` Hindi templates, `detectLanguage` token-boundary fix.
- **Tests:** `test_strict_routing` Hindi chips → `weather_weekly`/`agri_advisory` with 0.90+; `test_p1_chat` language detect `का≠कापूस`; `test_gateway` import real `index.js` classifier.
- **Exit criteria:** `मौसम/कपास/इल्ली` → live weather/IPM gate; `धन्यवाद, कापूस ...` → agri; no crop rewrite on `हे योजनेसाठी`.

### Phase 4 — Weather, Safety & Farmer Harm Reduction
- `index.js:573` + `buildWeatherResponse:628`: if `askCity` → return `status:"needs_context"` **no numeric forecast**; remove Pune default; label GPS as `तुमचे स्थान` with accuracy, not nearest city.
- `p4_anchors.js:158` + `response_schema.js:289`: fertilizer/irrigation cards → ranges + `input_requirements` (variety, DAS, soil test, area) before calculated dose; chemical sections append **crop-specific PHI/REI table** (maintained `data/phi_rei.json`).
- Rate limit unify: single Firestore source; Python edge reads same `rate_limits` collection; surface `Retry-After`.
- CORS: add `X-Client-Lang`, `X-Client-Version`, `X-Requested-With` to `allowedHeaders` (Node+Python); fix `www` `connect-src` to allow `open-meteo`; remove `legacy` wildcard `deploy/gateway`.
- **Tests:** `test_weather_needs_context` Pune not served; `test_p0_guards` Hindi dose stripped.

### Phase 5 — UX/API, Mobile, Performance (non-blocking but prod polish)
- **Mobile/Accessibility:** `index.html` viewport `maximum-scale=1` → `viewport-fit=cover, interactiveWidget=resizes-content`; `dvh/svh`; `prefers-reduced-motion`; `.safe-bottom`; 44 px targets; `inputMode`/`enterKeyHint`; `pointer-coarse`.
- **Performance:** `vite.config.ts` `manualChunks: {firebase, vision}`, `vite-plugin-compression`, `visualizer`; lazy `LoginPage/PlantVisualGallery/WeatherCard` via `React.lazy`; `preload` LCP fonts `display=swap`; `srcset`/`sizes`, `fetchpriority`, `decoding=async`; fix Composer 2× memory (drop base64 keep blob+compressed).
- **API/DB:** `firestore.rules` field validation; `storage.rules` size/type; Firestore TTL on `rate_limits`; `__/firebase/init.js` caching; `/api/sessions` pagination (60 already) + `updatedAt` index.
- **Polish:** phone OTP (`firebase/auth` phone), mic (`webkitSpeechRecognition` → Composer), stream `ThinkingBar` via SSE (keep 65 s timeout but show chunks), surface Marathi `504` JSON.
- **Tests:** Lighthouse CI ≥90, Playwright 375 px smoke, bundle <700 KB gz.

---

## 3) Vision — Prod-Ready Acceptance Criteria

- **Upload:** `POST /api/vision/upload` (multipart) accepts `image/*` ≤15 MB, magic-byte verified, strips prefix, returns `{imageHash, imageUrl, width, height, mime}` in <2s p95; `POST /api/chat` with `image_base64` also accepted (compressed client) but server strips prefix+validates. No `has_photo` boolean trusted.
- **Verification:** Storage path `vision/<uid>/<hash>.webp` uid-scoped; App Check verified when present; rate limited 20/min/uid; `hasPhotoVerified` true only after Storage write + optional scan; audit doc `vision_uploads/{hash}` with `uid, sha256, createdAt`.
- **Diagnosis:** `vision_engine` returns `{cropId, condition, confidence, is_neural_cv}`; when model absent confidence ≤0.60 + `needs_more_photos:true`; never fabricates `0.94 field_photo`. Hindi crop names detected (`कपास`).
- **Gating:** `!hasPhotoVerified` → no `ml/ग्रॅम/15L` dose; answer is `needs_photo` (3-photo guide + officer escalation). With `hasPhotoVerified` → chemical with PHI/REI from `phi_rei.json`. `sanitizeNeuralChemicalOutput` strips Hindi doses too.
- **Caching:** Cache key includes `uid?` + `query+history+lang+city+hasPhoto+imageHash+cropId`; disease cards not cached or per-uid.
- **UX:** Camera button visible on <640 px, 44 px targets, compressed preview (~300 KB), revoke on remove, 1–3 photos, progress bar, Marathi/Hindi errors for 413/429/504, gallery slider `touch-action:pan-y`, `width/height` no CLS, `field_photo` never for illustrative.
- **Security:** `storage.rules` enforced; `firestore.rules` validate; `.env` secrets via Secret Manager, not repo; CORS allows `X-Client-Lang`.
- **Tests:** `test_vision_upload.mjs` + `test_vision_engine.mjs` + `test_p4_anchors` Hindi parity all green; no regression: `test_assets_truth`, `test_gateway` classifier, `test_response_schema` still pass.

---

## 4) Risks & Mitigations

- **Storage cost / abuse:** per-uid 20/min, 15 MB cap, lifecycle 30 d in `deploy/gcs-lifecycle-30d.json`; hash dedupe.
- **Model not ready:** heuristic + taxonomy fallback with `needs_photo` keeps prod safe; no invented doses.
- **HEIC on iPhone:** `accept` includes `image/heic`; server converts via `sharp` to webp (fallback: reject with Hindi guidance to retake as JPEG).
- **Cache poisoning:** skip cache for vision-gated answers until verified.
- **Mobile low-end:** canvas compress off main thread via `createImageBitmap` + `requestIdleCallback` where available.

---

## 5) Implementation Order (farmer-harm first, each phase test-gated)

**This PR:** Phase 1 + 2 (Vision foundation + intelligence) — prod-ready Vision, gated chemistry, cache fix, Hindi lexicon minimal for Vision crops.
**Follow-up PR:** Phase 3 (full Hindi routing) + Phase 4 (weather/PHI) + Phase 5 (mobile/perf) — no Vision regression.

---

## 6) Verification Checklist (per phase)

- `npm --prefix products/chat test` 90+ → 95+ with vision (no regression)
- `node products/chat/scripts/check-assets.js` OK
- `npx --prefix products/chat/web tsc --noEmit -p products/chat/web` clean
- `python -m py_compile deploy/firebase/functions/main.py` clean
- Manual: 375 px camera → upload → `needs_photo` → with photo → diagnosis + gated chemistry (Hindi/Marathi)
