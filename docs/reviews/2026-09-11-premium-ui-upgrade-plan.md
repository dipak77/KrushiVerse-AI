# KrushiVerse UI review and upgrade plan

Date: September 11, 2026. Reviewed checkout: `ed41a446`.

## Recommended direction

Keep the dark agricultural identity and lime accent, but make the experience calmer, easier to read, and more credible. The strongest upgrade is a consistent product system: one clear action per screen, readable Hindi/Marathi/English, explicit conversation context, and source information users can inspect. More animation or additional “Pro/Ultra” badges will not solve the current problems.

The proposed direction is **quiet dark surfaces, restrained lime actions, and a light paper surface for the marketing product example**. This is a working design recommendation, not a recorded user preference.

- [Interactive design direction: marketing home, chat, priorities](ui-2026-09-11/design-direction.html)
- [Local screenshots and inspection measurements](ui-2026-09-11/audit.json)
- [Reproducible capture script](capture_ui_review_2026_09_11.cjs)

This delivery is a review, visual concept, and implementation plan. It does not change or deploy application UI.

The concept passed nine view/width checks (Home, Chat, Priorities at 320px, 390px, and 1440px), district-selection interaction, and keyboard tab switching, with no recorded page errors. [Verification results](ui-2026-09-11/concept-checks.json). This verifies the prototype, not production accessibility compliance.

## What was reviewed

| Surface | Coverage | Verification |
|---|---|---|
| Marketing | Home, Product, Blog index, Blog article, Releases, About; shared navigation, footer, language switch, QR | All six page types rendered locally at 1440px; home also at 390px in English, Hindi, Marathi; source review |
| Chat | Overview, conversation, clarification presentation, composer, history/sidebar, settings | Local desktop and mobile captures; Hindi settings captured; seeded clarification response is a fixture |
| Other chat states | Login/auth, user/session menus, error/retry, offline, weather, sources, image results, execution details | Source inspection; not all states exercised in a browser |
| Dashboard | Overview, Assistant, Live Feeds, Vision, Soil, Graph, Predictive, RAG Explorer, Taxonomy, Data Factory | Source review only; startup failed because this app has no installed Vite dependency |

The screenshots use blocked external requests and local API fixtures. Web fonts consequently use their fallback fonts. Measurements describe this local rendering, not production performance, actual forecast quality, or provider availability. Fourteen snapshots completed without a recorded page JavaScript exception. Sampled document widths matched the 390px/1440px viewports; that does not certify internal clipping, zoom, or all breakpoints.

Existing graph/language regression suites were also rerun: **38 passed, 3 warnings** across `test_agri_graph_contract.py`, `test_language_contract.py`, and `test_language_plumbing.py`. These are not proof that the reported live Hindi → Solapur conversation is fixed. The latest orchestration changes already exist in `ed41a446`; they were not reimplemented during this UI review.

## Prioritized findings

### P1 — The marketing UI presents static values as current or measured evidence

`products/marketing/src/components/Nav.tsx:30` labels the ticker “Live APMC”, while its prices come from the static array in `src/data/content.ts:328`. The home uses fixed vision confidence and treatment examples (`src/pages/Home.tsx:29`), fixed savings assumptions, and farmer-count claims. The footer displays “4.9/5”, “12k+ farmers”, and “Govt Recognized” (`src/components/Footer.tsx:27`). Product benchmarks are literal numbers including 100% compliance and 20ms P95 (`src/pages/Product.tsx:320`). The reviewed components attach no methodology, evaluation run, accreditation record, or freshness timestamp to these claims.

**Upgrade:** remove unsupported claims from the public presentation until evidence is available. Label examples beside the example, not only in a distant disclaimer. A real price card needs market, crop/grade, unit, observation date, provider, freshness, and unavailable/stale behavior. Separate illustrative savings calculations from measured outcomes. Replace fixed treatment examples with a harmless clarification walkthrough unless reviewed, dated agronomic source material is supplied. “Reference found” must not imply that every claim was verified.

### P1 — Clarification is rendered as an ordinary answer

`PremiumAnswer.tsx:123` enables recommendations based on latest message and available suggestions, without a `needs_context`/`INTERRUPTED` guard. `App.tsx:917` supplies the normal composer without using its available placeholder override. `App.tsx:519` does preserve the current session and passes `resume` when the previous outcome is `INTERRUPTED`; preserve that integration.

A seeded canonical interrupted response produced generic follow-up suggestions below a request for the district. Those suggestions compete with the input the graph actually needs. The screenshot is a presentation fixture, not a reproduction of the backend district loop.

**Upgrade:** introduce `ClarificationCard`. Show the missing field, why it is needed, and appropriate choices. For this incident, use “आपका जिला कौन सा है?” and a district input; suppress unrelated recommendations until the answer completes. The next reply must use the existing conversation/session and server interruption state. Prefer one normalized frontend status derived from `status` and `outcome`; avoid scattering string checks across components.

### P1 — Language selection does not govern the whole interface

The Hindi capture visibly retains Marathi sidebar labels and English settings. `Sidebar.tsx` has no language prop; `settings.ts:89` stores English navigation labels; `SettingsModal.tsx:49` hard-codes English controls. `LoginPage.tsx:30` mixes Marathi and English and omits Hindi from its language description. `App.tsx:173` sets document language to Marathi when preference is Auto. Dashboard language state supports only `mr | en` (`products/farmer/ui/web/src/App.tsx:35`).

**Upgrade:** shared translation keys for every visible control, notification, validation error, menu, placeholder, accessibility name, and empty state. Maintain separate **interface locale** and **reply preference** (`auto | mr | hi | en`). In Auto, a terse district reply inherits the conversation language; explicit language changes take precedence. Set language on each answer container from its response language; don't label a Hindi answer Marathi for assistive technology. Pass locale deliberately between marketing and chat, since localStorage is not shared across subdomains.

### P1 — Dashboard mobile navigation hides four sections

The desktop rail exposes all ten tabs; mobile uses `TABS.slice(0, 6)` (`products/farmer/ui/web/src/App.tsx:162`). Predictive, RAG Explorer, Taxonomy, and Data Factory have no corresponding mobile tab there. Most dashboard content also exposes infrastructure labels such as API routes and `FARM_101`.

**Upgrade:** keep four or five primary mobile destinations and an accessible “More” menu for the rest. Make the selected farm explicit. Separate farmer workflows from an authorized technical workspace; hiding navigation is not authorization. Preserve direct navigation/back behavior for every section.

### P2 — Motion competes with reading and ignores reduced motion on marketing

The home measured about 70 running animations with `reducedMotion: 'reduce'`. `products/marketing/src/index.css` defines infinite marquee, shimmer, floating, laser, orb, and pulse effects without a reduced-motion override. Chat already has such an override at `src/index.css:429`, which should be retained and checked for remaining inline motion.

**Upgrade:** one restrained entrance effect when useful; no continuous decorative animation while reading. A moving ticker must offer pause/stop or be replaced by a static data block. Reduced motion disables decorative movement in all apps, including JavaScript timers that rotate visible copy. Reserve animation for a meaningful interaction or actual pending state.

### P2 — Small text and dense controls weaken usability

Marketing has numerous 9–12px labels; `PremiumAnswer.tsx:206` uses a 10px header with muted model text. The desktop home is roughly 6,568px tall and the mobile home exceeds 10,000px in all sampled languages. This alone is not a defect, but much of the length repeats trust badges, product specifications, and calls to action. The Hindi settings screenshot has tiny supporting text inside a large empty panel.

**Upgrade:** reduce redundant sections, enlarge reading text, establish a clear type scale, and use fewer containers. Put model/version information in an optional details panel. Replace the large empty settings canvas with a compact form. Measure contrast on composited surfaces rather than assuming a Tailwind color class passes. The capture script's small-control counts are heuristic observations, not WCAG failure counts.

### P2 — Shared identity has drifted into three component systems

Marketing/chat duplicate seven web-font family requests and numerous surface treatments; dashboard uses gold tokens and separate UI primitives. Copy is split between dictionaries and inline ternaries. Preserve existing useful primitives: `useA11yDialog`, safe source URL handling, per-response language labels, generic waiting state, retry preservation, and session isolation.

**Upgrade:** share semantic CSS variables, icon conventions, a typography scale, translation resources, and accessible primitives. Keep product-specific layouts separate. Migrate incrementally across the existing Tailwind 3 marketing/chat apps and Tailwind 4 dashboard; do not combine a framework rewrite with the visual rollout.

### P2 — Supporting pages need navigation and content finishing

The marketing router falls back to Home for unknown paths (`App.tsx:23`); unknown blog slugs fall back to the index (`Blog.tsx:64`). Navigation often uses buttons and `pushState`; page changes do not manage heading focus. Every sampled route has the same document title. Footer includes fixed release/post counts and a clickable “Coming soon” dashboard link.

**Upgrade:** real route anchors, a deliberate not-found screen, route-specific metadata, page-heading focus after client navigation, and accurate content-derived counts. Add clear privacy, terms, support, and product-availability destinations backed by actual content. Do not create legal promises from placeholder copy.

## Visual system specification

| Token/behavior | Proposed specification |
|---|---|
| Canvas / raised surfaces | `#0B100D` / `#141C16` / `#1C2820`; opaque readable layers |
| Text / secondary | `#F3F5EE` / `#B2BEB3`; validate final combinations |
| Primary action | Muted lime `#D6EE8B` with dark text `#14271C` |
| Secondary surfaces | Paper `#F1F2E8` for marketing examples; optional complete field/daylight theme later |
| Borders / status | `#324238` for separation; distinct semantic warning/error/info tokens, always with words or icons |
| Typography | One Latin UI family plus one Devanagari family; test glyph coverage and actual font weights before choosing; system fallback preserved |
| Type scale | Body 16–18px; supporting copy 14px; metadata 12–13px; chat answer 17px with roughly 1.75 line height; responsive marketing heading 40–64px |
| Script treatment | No tight Latin tracking or 1.0 line height on Devanagari; avoid clipping matras; test long Hindi/Marathi labels |
| Spacing / shape | 4, 8, 12, 16, 24, 32, 48, 64px; 8px control radius, 16px card radius, 20px modal radius |
| Layout | Marketing max width 1200px; chat reading column 720–800px; desktop history rail 240–264px; mobile side gutters 16–20px |
| Controls | Aim for 44×44px touch targets; clear hover, focus, pressed, selected, disabled, pending, error states |
| Icons / branding | Consistent SVG icon family; emoji reserved for optional content, not the only way to identify an action |
| Elevation | Use borders for ordinary content; shadow for overlays; keep broad blur/glow out of the reading area |
| Motion | 120–180ms interaction feedback; avoid animated placeholders; no invented tool progress |

These are design targets, not claims that the existing app meets them. The HTML concept demonstrates the hierarchy and interaction direction; it does not implement a production component library.

## Page-by-page upgrade scope

| Page/state | Proposed structure and behavior | Completion check |
|---|---|---|
| Marketing Home | Slim header → farmer benefit headline → main chat CTA → labeled product example → three use cases → source/limitation explanation → optional substantiated testimonial → concise footer | Main action is visible at 390×844; examples never appear live; no redundant badge rows |
| Product | Capabilities first: ask, attach, inspect sources, continue; coverage/limitations next; technical architecture in expandable section | Each capability has a real entry point and honest availability; benchmarks link to methodology or disappear |
| Blog index | Editorial list with readable excerpts, date, category, search, translated labels | Search empty state, keyboard filters, meaningful link destinations |
| Blog article | Breadcrumb, title, author/date, comfortable reading column, references, related article | Semantic headings; no unsupported fixed read time; explicit content language; unknown slug shows not-found |
| Releases | Dated chronology with user impact, fixes, known limitations and deployment/version scope | Published changes match actual releases; no hard-coded count |
| About | Team/company facts, mission, support, verified identity and contact details | No invented accreditation; clear route back to product/chat |
| Header/footer/QR | One main CTA, accessible menu, visible language, support/legal links; QR secondary on desktop, direct open on phone | Menu closes and restores focus; language handoff works across origins |
| Chat overview | Compact greeting, prominent composer, four high-value starters and “More examples” | Users can type immediately; context-free starters avoid assumed crop/district and fixed subsidy promises |
| Chat answer | Direct response → necessary caution → optional structured modules → sources → at most three relevant follow-ups | No duplicated body/title, unexpected crop label, or decorative model badge dominance |
| Clarification | Missing field card; district/crop input; editable current context; language retained | Exact Hindi question → Solapur → same topic; no repeat district request or arbitrary crop |
| Composer | Stable placeholder, attach/camera, supported voice state, send/pending/cancel behavior | Draft/photo retained on recoverable failure; IME Enter does not send mid-composition; mobile keyboard leaves input reachable |
| Waiting/execution | Localized generic waiting until real stage events exist; optional observed execution details | No timer-generated “search completed”; unavailable stage information is omitted |
| Sources | Short inline reference markers plus expandable source list/drawer | Claim link reaches matching source; expose publisher, URL, retrieval time and evidence type when available |
| Search images | Lazy-loaded grid with stable aspect ratio, source-page link, title/alt, provenance and rights field when known | Broken/unsafe URLs handled; image result never labeled a diagnosis or a licensed asset by default |
| Uploaded-photo analysis | User attachment first, actual analysis status, evidence/limitations, separate reference images | User photo is never confused with search results; failure is not presented as a successful diagnosis |
| Weather/markets/schemes | Data-first cards with location, units, observation/forecast time, source, stale/unavailable state | Null means unavailable, not zero; forecast period and units visible; official scheme link distinct from advice |
| History/session menus | Readable title list, date grouping, search, keyboard actions, clear destructive action | Switching/new session cannot attach old pending context; rename/duplicate/delete remain usable on phone |
| Login/auth | Simple product identity, translated explanation, available sign-in method, recovery | No false connected/live badge; back-to-site route; clear account/session scope |
| Settings/account/data | Compact grouped form; interface locale separate from reply preference; readable quota/sync and storage labels | All six settings sections localized; controls describe actual behavior; delete confirmation and focus restoration |
| Empty/error/offline/limit/not-found | Reusable status component with one useful action | Retain draft, identify issue, allow appropriate retry; avoid internal error/endpoint jargon |
| Dashboard Overview | Selected farm, priority items, current source freshness, recent activity | Useful farm summary precedes architecture diagrams |
| Dashboard Assistant | Reuse chat contract and core response/composer primitives | Same language, source, context, retry semantics as chat product |
| Live Feeds | Weather, market and sensor groups with independent freshness/availability | Placeholders cannot look current; unavailable values remain visibly unavailable |
| Vision Lab | Upload → image validation → actual processing → result/reference review | Clear empty/error states; compare user photo with references; avoid false confidence precision |
| Soil Lab | Explicit crop/area/unit inputs → validate report → show assumptions and plan | Do not automatically run a plan on sample inputs as though it belongs to the user |
| Graph explorer | Search, filters, accessible list/table alternative, selected-node details | Keyboard alternative to visual graph; source link for node/relation |
| Predictive | Named forecast, horizon, input date, uncertainty, recommended review | Predictions clearly separate from observations; no unsupported certainty |
| RAG Explorer | Technical workspace with query, retrieved evidence, provider status and timing | Empty/failed provider states distinct; evidence navigable without raw JSON knowledge |
| Taxonomy | Searchable tree/list, breadcrumbs, selected term, sources | Keyboard tree/list works and labels stay readable on phone |
| Data Factory | Technical job list, status, provenance, last run, failure/retry affordance | Surface actual data; privileged actions require backend authorization |

## Conversation and grounding contract requirements

Do not repair context by concatenating visible UI text or asking the user to repeat known facts. The server remains authoritative for the conversation and pending clarification.

1. Maintain stable `session_id` and authenticated ownership. Use a new session for a new conversation; branch/subchat behavior must explicitly define which parent context is copied.
2. Normalize the existing `outcome`, `status`, `context`, `language`, `summary`, `sources`, `search_images`, and `trace` into a typed view model before rendering. Add only fields proven necessary, behind a backwards-compatible contract.
3. If clarification needs machine-readable choices, add server-owned `pending_input` containing field key, prompt, choices, and request/interruption identifier. Never infer that a crop is needed solely because the UI has crop cards.
4. While pending, disable generic follow-up generation. Supply `Composer.placeholder` from the pending field. After completion, restore normal composer and suggestions.
5. Context bar should display known facts only: topic, chosen district/crop, reply language. Allow corrections; corrections must be sent to the server, not only changed visually.
6. Model source states separately: not requested, pending, retrieved, partial, unavailable, cached/stale. Retrieval of a source is not claim verification. The UI needs evidence actually returned by the provider/server to show freshness or claim support.
7. Keep source-page URL distinct from image URL. Expose known attribution/rights without inventing them. Preserve existing safe URL validation.
8. Optional progress streaming should carry observed public stage events and final response IDs. It is not a display of private model reasoning. Keep the current generic wait state until that contract exists.

For the exact incident, the release gate is: original Hindi rain/spray question → district clarification only if needed → `सोलापुर` and `सोलापूर` both resolve → no “Rice” from `सावधानी` → same topic and Hindi answer → `और कल?` retains district/topic → explicit new chat has no inherited context. Test after reload and worker restart as well as a single in-memory run. UI styling cannot provide durable LangGraph memory or live source availability.

## Implementation sequence and estimates

Assumption: one frontend engineer with design/product input and backend support. Estimates are engineering effort, not a delivery commitment; provider, agronomic content, and durable state work are separate dependencies.

| Phase | Work / principal files | Estimate | Gate |
|---|---|---|---|
| 0 — Trust and continuity | Audit claims in marketing Home/Product/Nav/Footer; pending-state adapter and clarification UI in chat `App.tsx`, `PremiumAnswer.tsx`, `Composer.tsx`; exact scenario tests | 2–3 days | Public claim ledger; interrupted conversation cannot offer competing generic actions; graph scenario passes |
| 1 — Shared foundation | Add shared semantic token stylesheet and primitive contract; translation dictionaries; migrate `index.css`, navigation and settings first | 2–3 days | Token examples in all apps; English/Hindi/Marathi controls; keyboard/focus and contrast checks |
| 2 — Home and chat | Implement approved concept in small sections; extract marketing data/demo components; simplify overview and answer layout; sources/gallery behavior | 4–6 days | Responsive, localized happy path plus clarification/error/offline fixtures |
| 3 — Supporting surfaces | Product/editorial/about/release pages, auth, menus, settings; dashboard navigation and ten sections | 4–6 days | Complete route/state inventory including all mobile destinations |
| 4 — Validation and rollout | Accessibility, real-device/IME checks, performance baseline, source-state/live flow checks; staged release | 2–4 days | Release checklist and explicit evidence; rollback assets available |

Total indicative effort: **14–22 engineering days**, with dashboard dependency setup and backend/content uncertainty called out separately. Ship coherent slices rather than accumulating a single large redesign diff.

Suggested extraction boundaries: marketing `HomeHero`, `CapabilityList`, `ExampleConversation`, `TrustEvidence`; chat `ConversationHeader`, `ContextBar`, `ClarificationCard`, `AnswerBody`, `SourceList`, `ImageResults`, `Composer`, `StatusNotice`. Keep request/session orchestration outside presentational components. Use CSS tokens first for cross-app reuse; choose package structure only after checking the repository's build tooling.

## Quality gates before production

- **Language:** complete key coverage; native-speaker review for Hindi/Marathi; explicit language switch, Auto, transliteration, short district replies, and pasted multiline text. Do not use passing routing tests as proof of translation quality.
- **Conversation:** exact incident fixture and real backend integration; explicit/implicit resume; correction, topic change, cancellation, stale responses, new chat, reload, concurrent sessions and account boundaries.
- **Accessibility:** keyboard-only flows, meaningful names, visible focus, dialog focus containment/restoration, screen-reader status announcements, 200% text resizing and reflow at 320 CSS px. Target WCAG 2.2 AA: normal text contrast at least 4.5:1; large text at least 3:1; minimum target-size rules require 24×24px or permitted spacing/exceptions. Product target is 44×44px for primary touch controls. [W3C WCAG reference](https://www.w3.org/WAI/WCAG22/quickref/), [W3C dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).
- **Motion:** reduced-motion and pause/stop behavior checked on marketing, chat, and dashboard; no constant unrelated animation next to an answer.
- **Devices:** 320, 390, 768, 1024, 1440 widths; Android Chrome and iOS Safari; onscreen keyboard, camera permissions, speech unsupported/denied, touch scrolling, long citations and Devanagari wrapping. Current desktop Chromium captures do not cover these devices.
- **Performance:** baseline real deployed pages before setting bundle budgets; split optional settings/technical views, lazy-load galleries, limit font families/weights, reserve media dimensions. Aim for field p75 LCP ≤2.5s, INP ≤200ms and CLS ≤0.1, tracked separately by device. These are targets; no Core Web Vitals score was measured here. [Google Web Vitals](https://web.dev/articles/vitals).
- **Data honesty:** unknown/cached/unavailable states distinct; no manufactured sources, prices, forecast freshness, confidence, progress or success. Review static agronomic and subsidy content with dated authoritative evidence.
- **Rollout:** fixture-based browser checks in CI, targeted unit/contract checks, private preview, farmer usability sessions, then staged deployment with error/conversation monitoring. Run backend assertions against the actual deployed version before advertising the corrected flow.

## First implementation slice

Start with the trust/content corrections, complete chat localization, and the dedicated clarification UI. Then introduce tokens and implement the homepage/chat concepts. This addresses the visible failures in the user's example while giving the rest of the product a consistent foundation.

No claim of “100% working” or “production ready” is justified by a design review. Completion should be tied to the concrete gates above, provider behavior, language review, and observed multi-turn results.
