# KrushiVerse-AI — Go-to-Market 90-Day Plan

> **Status:** Draft V1 · **Date:** 2026-09-24 · **Product version:** `products/chat` v2.0.0 · **Model family:** `kv-agri-18m` 18.12M Pro
> **Owners:** Founder (Dipak Harane) + Eng + BD/FPO + Agronomy
> **Companion:** [BUSINESS_MODEL_V1.md](BUSINESS_MODEL_V1.md) · **Blockers:** [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) · **Surfaces:** [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md) · **Deploy:** [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) · **Architecture:** [../ARCHITECTURE.md](../ARCHITECTURE.md)

---

## 0. 90-Day Goal & Scoreboard

| Goal | Target | Source of truth |
|------|--------|-----------------|
| **MAU** | **500 pilot → 10,000 MAU** (district beachhead) | Firestore `users` + gateway Langfuse traces |
| **Retention** | D7 ≥32%, D30 ≥28%, helpful ≥4.2/5 | Langfuse cohort + `farm_memory` |
| **Monetization ready** | Pro paywall live, ≥120 Pro payers (₹11.9K MRR), 6 FPO MoUs → 2 paid Enterprise pilots | Razorpay/Firestore `entitlement` |
| **Quality** | MRR ≥0.80 (interim), faithfulness ≥0.88 on pilot gold set, citation tap ≥18% | `factory/eval` harness |
| **Cost** | avg cost/request <₹0.09, Hosting+Functions p95 ≤1.2s for RAG path | Cloud Monitoring + gateway cost log |
| **Coverage** | 4 districts, 4 KVKs, 12 APMCs, 6 FPOs, 4 creators | Sheets + Funnel dashboard |

**Non-goals (parked):** `dashboard.aikrushimitra.in` farmer dashboard, `qa_eval`/`pipeline_monitor` public deploy, Phase 2 neural `krushi-infer` GA, multi-region — per [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) §3 allowlist.

---

## 1. Week-by-Week Milestones (W1–W12 + W13 buffer)

### W1 — Foundation: App Check + Firestore + Pro Paywall Stub

**Theme:** close P0 deploy blockers so every future chat is attributed, bill-safe, and paywalled.

| Item | Milestone | Owner | Exit criteria | Metric |
|------|-----------|-------|---------------|--------|
| 1.1 | **Firebase App Check** live (reCAPTCHA Enterprise) | Frontend + Eng | `window.__RECAPTCHA_SITE_KEY__` + `__KRUSHI_ENABLE_APPCHECK__=true`; gateway `ENABLE_APP_CHECK=true`; `X-Firebase-AppCheck` on all `/api/*`; 59/59 Python + 46/46 Node tests green re-run (see [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) P0-5) | App Check pass rate ≥99% on real devices |
| 1.2 | **Firestore sessions replace `/api/sessions`** | Frontend | `public/index.html` → `db.collection('users').doc(uid).collection('chats')`; `DOMPurify.sanitize()` + 500-char limit + debounce 300ms per P1 items | No `dangerouslySetInnerHTML` XSS; input p95 <50 ms |
| 1.3 | **Pro paywall stub** | Eng + Product | `FREE_TIER_DAILY_LIMIT=30` enforced per UID (Firestore `rate_limits` fallback LRU); upgrade sheet at 25/30 cap; Razorpay test keys + webhook → `users/{uid}.entitlement` = `free|pro`; `PRO_TIER_DAILY_LIMIT=300` gate in `products/chat/index.js` | Paywall view → checkout start ≥18% on cap-hit cohort (stub) |
| 1.4 | **Secrets + budget alerts** | DevOps | `krushi-internal-key`, `krushi-admin-secret` in Secret Manager; GCP budget  ₹500 alert 80%/100% per [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) §5 | Alert fires on test threshold |
| 1.5 | **Instrumentation foundation** | Eng | `langfuse@^3.36.0` (already in `products/chat/package.json`) traces every `/api/chat` with `trace.metadata = {source, geo, locale, entitlement, chat_path, cache_hit, model_version, knowledge_version}`; Langfuse project `krushi-prod` | 100% traces have `chat_path` + `cost_cents` |

**Risks:** reCAPTCHA Enterprise site key not created → **mitigation:** create site key Day 1, fallback `ALLOW_INSECURE_SECRETS=0` only on staging.
**Deliverable:** `W1` tag in Langfuse, Hosting deploy `chat.aikrushimitra.in` smoke-green (see [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md) §3 smoke: phase-f-skill-anchor header).

---

### W2 — Content & Data Sprint + FPO Zero

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 2.1 | **District RAG ingest:** Solapur + Nashik mandis, rabi PoP (soybean, cotton, onion), scheme allowlist (PMFBY/PoCRA) — lineage + freshness SLA tagged | Factory / Data | `factory/data` lake ingest + Qdrant reindex; `retrieved_context.citations` include publisher+timestamp |
| 2.2 | **FPO 0 onboarding** (first anchor FPO, Solapur) | BD | MoU signed, 200 member sheet imported, secretary trained, QR posters delivered |
| 2.3 | **WhatsApp Business API request** approved; 3 HSM templates (Marathi) submitted | Growth | WABA ID + templates approved |
| 2.4 | **KVK 1–2 alignment** (Solapur, Ahmednagar) | Agronomy | Scientist co-sign on 20 gold QAs; trial calendar set |
| 2.5 | **Eval harness cut:** 120 Marathi gold queries (crop×stage×intent) → `factory/eval` MRR + faithfulness | Eng | Interim MRR ≥0.78 |

**Metric:** 200 farmers in `FPO 0` able to hit RAG answer with mandi price <6h fresh.

---

### W3 — Pilot Launch: 500-Farmer Pilot (2 FPOs + 2 KVKs + 2 Mandis + WhatsApp puddle)

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 3.1 | **Soft launch to 500** (200 FPO + 150 KVK + 100 mandi QR + 50 organic) | All | 500 UID created, App Check enforced, Firestore `acquisition_source` populated |
| 3.2 | **Field kits live:** 6 posters + 2 A1 mandi QR at Solapur APMC | Field ops | Daily QR scan log |
| 3.3 | **Daily standup dashboard:** MAU, activation (≥3 chats/7d), citation tap, cost/request | Eng | Langfuse funnel W3 cohort visible |
| 3.4 | **Support loop:** Marathi feedback "हो/नाही" + free-text → triage sheet; safety escalations <4h | Agronomy | <1.5% tickets/MAU |

**Metric gates (pilot):** Activation ≥58%, D7 ≥30%, p95 RAG ≤1.2s, faithfulness ≥0.88, helpful ≥4.0. If miss → W4 fix before scale.

---

### W4 — Pilot Readout + Fix + Paywall Hardening

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 4.1 | **Pilot readout** (farmer interviews ×12, FPO secretary debrief, KVK scientist review) | PM + Agronomy | Top 8 failure modes filed (e.g., onion dose confusion, rain wash advice missing) |
| 4.2 | **RAG + LangGraph patch:** top-20 anchors added to `product_anchors.py`, DECG freshness bug fixes, fallback menu Marathi polish | Eng | MRR +0.04, citation tap +3 pp |
| 4.3 | **Paywall UX v2:** Marathi sheet at 28/30 ("आजची मर्यादा संपली — ₹99 मध्ये फोटो-तपासणी सुरू ठेवा"), ₹99/mo + ₹999/year toggle, UPI deep link | Product | Checkout start → paid ≥8% pilot |
| 4.4 | **Cloud Monitoring + alerts** (RPS, p95, cache hit, Python inst, cost/hour) + alert policies (error >5%, RPS >100/min Node, Python >3, cost >80%) per [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) P2 | DevOps | Dashboard green; test alert fires |

**Metric:** D7 30% → 34% after fixes; cost/request <₹0.09.

---

### W5 — Distribution Ignition: FPO 3–4 + Mandi 6 + Creator 1–2

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 5.1 | **FPO 3–4** (Nashik onion, Ahmednagar tur) launch | BD | 400 MAU/FPO in 14 days, 55% members active |
| 5.2 | **Mandi 6** (add Pune, Jalgaon) QR + weekly Agmarknet board sync | Field | 900 cumulative mandi MAU |
| 5.3 | **YouTube creator 1–2** (Marathi agri, 80K+ subs) publish; UTM `yt_*` | Creator ops | 600–1,000 MAU, CAC ≤₹150 |
| 5.4 | **Referral loop v1:** `?ref=<uid>` + "7 दिवस Pro दोघांना" | Product | k-factor ≥0.18 |
| 5.5 | **WhatsApp channel** 1,200 opt-ins, weekly mandi digest | Growth | Opt-in→chat 20% |

**Metric:** Cumulative 2,500–3,000 MAU.

---

### W6 — Language & Media Tightening

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 6.1 | **Pro image diagnosis** feature-flag to Pro cohort (leaf + SHC OCR) | Eng | 60 Pro users upload; disease classifier precision ≥0.82 on pilot set |
| 6.2 | **Voice input** (Web Speech → Marathi) A/B 20% | Frontend | Latency vs. text measured separately per [ARCHITECTURE.md](../ARCHITECTURE.md) (voice p95 separate) |
| 6.3 | **Marathi fluency** + transliteration audit (roman Marathi queries) | NLP | Intent accuracy ≥94% on 120 gold (per ARCHITECTURE target; blocking if <90%) |
| 6.4 | **Cost optimizer dry-run** `scripts/cloud_cost_optimizer.ps1` | FinOps | Report per [plans/MWF_CLOUD_COST_OPTIMIZER.md](plans/MWF_CLOUD_COST_OPTIMIZER.md) §5 checklist; no `min-instances>0` |

**Metric:** Pro conversion 8% → 11% on cap-hit; voice CSAT ≥4.0.

---

### W7 — Wave-1 Scale: 6 FPOs + 8 KVK Touchpoints + 12 Mandis

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 7.1 | **FPO 5–6** (Pune, Nagpur) + refill FPO 0–2 second meeting | BD | 1,500 MAU net new |
| 7.2 | **KVK 3–4** (Pune, Nashik) advisory day | Agronomy | 200 MAU/KVK |
| 7.3 | **Mandi 12** full Solapur+Nashik+Pune+Ahmednagar cluster | Field | 1,800 MAU |
| 7.4 | **Creator 3** | Creator | 400 MAU |

**Metric:** Cumulative 6,500–7,500 MAU; D30 26% → 28%.

---

### W8 — Monetization Push: FPO Bulk → Pro Conversion

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 8.1 | **FPO secretary incentive:** ₹20/activated farmer + leader board | BD | Activated 70% members in top FPO |
| 8.2 | **Annual plan nudge:** rabi season bundle push via WhatsApp | Growth | Annual share 20% → 28% |
| 8.3 | **Enterprise pilot 1:** FPO 0 private RAG namespace (200 members, 2 QPS) | Eng | API live at `$29/mo` Starter; audit log green |
| 8.4 | **Paywall copy A/B** (Marathi: "मंडी अलर्ट चुकवू नका" vs. "फोटो-तपासणी अनलॉक करा") | Product | +2 pp conversion winner |

**Metric:** 90–110 Pro payers; 1 Enterprise pilot $29/mo.

---

### W9 — Input B2B2C Pilot (B2B2C v0)

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 9.1 | **Input brand pilot:** 1 pesticide/seed brand × 30 retailer QRs → "₹5,000 खरेदी → 3 महिने Pro" | BD/B2B2C | 15 retailers live, 300 sponsored Pro activations at ₹220/qtr bulk |
| 9.2 | **Retailer affiliate** tracking per `utm_source=input_*` | Eng | Attribution 100% |
| 9.3 | **Safety firewall audit:** no brand bias in dose advice (DECG firewall trace) | Agronomy | Audit pass |

**Metric:** Sponsored revenue ₹66K/qtr; blended CAC drops ₹92 → ₹78.

---

### W10 — 10K Push: Creator 4–6 + Referral v2 + Government Affiliate Intro

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 10.1 | **Creator 4–6** wave (micro, 30–60K subs, high trust) | Creator | 900 MAU |
| 10.2 | **Referral v2:** leaderboard + weekly 7-day Pro lottery | Product | k-factor 0.18 → 0.28 |
| 10.3 | **Govt affiliate intro:** CSC tie-up scoping for PMFBY/PM-KISAN eligibility flow (Government Agent) | BD | 1 CSC pilot MOU, ₹50 referral UX stub |
| 10.4 | **District health check:** per-district RAG freshness + mandi coverage ≥75% queries <6h | Data | Coverage green or district paused |

**Metric:** 9,000–10,000 MAU.

---

### W11 — 10K Hardening: Performance + Hindi Prep

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 11.1 | **Performance pass:** gateway LRU tune + `krushi-infer` hold (Phase 2 still 0), `cloud_cost_optimizer` prune old revisions (Keep 3) | Eng/FinOps | p95 ≤1.2s at 2× pilot QPS, cost/request <₹0.10 |
| 11.2 | **Hindi golden set** 200 queries (crop×stage, transliteration) | NLP | Intent ≥92% before any Hindi rollout (gated) |
| 11.3 | **NRR check:** Enterprise 1 → Growth upsell path | BD | NRR ≥102% |
| 11.4 | **Support SLO:** <4h safety escalation, <1.5% tickets/MAU | Ops | SLO green |

---

### W12 — 10K Readout + $1M Plan Lock

| Item | Milestone | Owner | Exit criteria |
|------|-----------|-------|---------------|
| 12.1 | **10K readout deck:** funnel by source (WhatsApp/FPO/KVK/YT/QR/referral), cohort retention, Pro/Enterprise revenue, cost/request, faithfulness trend | PM | Deck + Langfuse cohort share link |
| 12.2 | **$1M lock:** commit to one of (a) 25K strict-mix path, (b) 280K realistic-mix + B2B2C/government affiliate path (see [BUSINESS_MODEL_V1.md](BUSINESS_MODEL_V1.md) §4.3) with Q1 district list | Founder + PM | Board memo |
| 12.3 | **Phase 2 go/no-go:** `krushi-infer` GCS weights + honest `content_pass` without anchors — per [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) §5 — or defer | Eng | Written decision |
| 12.4 | **Case studies ×3** (FPO, KVK, retailer) for Wave-2 BD | BD | PDF + video testimonial Marathi |

**Metric:** 10,000 MAU locked; 120+ Pro; 2 Enterprise pilots; D30 28%; CAC ₹92; faithfulness ≥0.88.

---

### W13 — Buffer / Spillover

Reserve for reCAPTCHA Enterprise delay, WABA approval lag, or mandi API outage. If W12 green, start Wave-2 district ingest (Jalgaon, Nagpur) or Hindi pilot trigger.

---

## 2. Gantt (summary)

```
W1  ████ Foundation (App Check/Firestore/Paywall/Instrumentation)
W2  ████ Ingest FPO0+WABA+KVK+Eval
W3  ████ 500-pilot launch
W4  ████ Readout+Fix+Paywall v2
W5  ████ FPO3-4+Mandi6+YT1-2+Referral
W6  ████ ImageDx+Voice+Fluency+CostOpt
W7  ████ Wave-1 scale 6FPO/12mandi/YT3
W8  ████ Monetization (FPO→Pro, Ent pilot)
W9  ████ B2B2C input pilot
W10 ████ 10K push (YT4-6+Referral v2+Govt)
W11 ████ Hardening+Hindi prep
W12 ████ 10K readout + $1M lock
W13 ░░░░ Buffer
```

---

## 3. Weekly Metrics & Gates (operational)

| Week | MAU cum | Activation ≥3/7d | D7 | Pro payers cum | Enterprise | CAC cum | cost/req | faithfulness | Gate |
|------|---------|------------------|----|----------------|------------|---------|----------|--------------|------|
| W1 | 0 | — | — | 0 | 0 | — | — | — | App Check + Paywall stub live, 100% traces |
| W2 | 0 | — | — | 0 | 0 | — | — | 0.78 | Ingest + FPO0 MoU |
| W3 | 500 | 58% | 30% | 5 | 0 | ₹110 | ₹0.09 | 0.88 | Pilot live |
| W4 | 650 | 60% | 34% | 12 | 0 | ₹105 | ₹0.085 | 0.89 | Readout + Cloud Monitoring |
| W5 | 2,800 | 62% | 32% | 28 | 0 | ₹98 | ₹0.085 | 0.89 | FPO3-4 live |
| W6 | 3,600 | 62% | 32% | 40 | 0 | ₹96 | ₹0.085 | 0.89 | ImageDx flag |
| W7 | 7,000 | 63% | 31% | 65 | 0 | ₹95 | ₹0.085 | 0.88 | Wave-1 scale |
| W8 | 8,000 | 63% | 30% | 100 | 1 ($29) | ₹92 | ₹0.085 | 0.88 | Ent pilot 1 |
| W9 | 8,600 | 64% | 30% | 115 | 1 | ₹78 | ₹0.08 | 0.88 | B2B2C 300 sponsored |
| W10 | 9,500 | 64% | 29% | 125 | 1 | ₹88 | ₹0.08 | 0.88 | 10K push |
| W11 | 9,800 | 65% | 29% | 130 | 1–2 | ₹90 | <₹0.10 | 0.88 | Hardening |
| W12 | 10,000 | 65% | ≥28% | 140 | 2 | ₹92 | <₹0.09 | ≥0.88 | 10K lock |

**Kill/pause gates:** if D7 <22% for 2 consecutive weeks → pause paid creators, fix RAG freshness; if `safety_violation` >0.3% traces → gate `krushi-infer` off; if cost/request >₹0.12 for 3 days → `FARMER_PROXY_ENABLED=false` fallback (per [BUSINESS_MODEL_V1.md](BUSINESS_MODEL_V1.md) §8).

---

## 4. Instrumentation: Langfuse → Conversion Funnel

Stack already declares `langfuse@^3.36.0` in `products/chat/package.json` v2.0.0; gateway `products/chat/index.js` is the trace entrypoint (per [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) P2: farmer proxy + `FREE_TIER_DAILY_LIMIT`).

### 4.1 Trace Schema (every `/api/chat`)

```js
// products/chat/index.js — illustrative (keep consistent with actual p0_guards.mjs)
langfuse.trace({
  name: "chat",
  metadata: {
    source: "qr_mandi_solapur" /* | wa_channel | fpo_solapur | yt_creator1 | referral | organic */,
    geo: "solapur", locale: "mr", entitlement: "free|pro|enterprise",
    chat_path: "phase-f-skill-anchor|flagship-rag|neural-krushi-infer|fallback",
    cache_hit: true, model_version: "3.0.0", knowledge_version: "2026-09-24",
    utm_source: "yt_creator1", ref_uid: "FARM_101"
  },
  tags: ["mr", "rabi", "solapur", "cotton"]
});
// + observation per LangGraph node (planner→tool_worker→conflict_arbiter→synthesizer)
// + score: helpful (0/1), citation_tap (0/1), safety_block (0/1), faithfulness (0-1)
// + cost: { tokens, cost_cents, latency_ms, cache_hit }
```

### 4.2 Funnel Definition in Langfuse

| Funnel step | Langfuse filter | Conversion target |
|-------------|-----------------|-------------------|
| **A. Visit** | `trace.metadata.source` exists | — |
| **B. Chat** | `trace.name=chat` + `observation.output.final_answer` exists | Visit→Chat ≥55% |
| **C. Activation** | `user_id` has ≥3 traces in 7d + 1 with `retrieved_context.live_feed=true` | Chat→Activation ≥62% |
| **D. Paywall view** | `trace.metadata.paywall_view=true` (cap 25/30) | Activation→Paywall ≥35% |
| **E. Checkout** | `trace.metadata.checkout_start=true` | Paywall→Checkout ≥18% |
| **F. Pro** | `trace.metadata.entitlement` flips `free→pro` | Checkout→Pro ≥45% |
| **G. Retained Pro** | `user_id` with Pro + ≥4 chats in next 7d | Pro→Retained ≥70% |
| **H. Enterprise** | `tenant_id` created + `FPO_MoU=true` | MAU→Enterprise ~0.02% farmer MAU |

**Dashboard:** Langfuse → Analytics → Funnels (A→G); cohort by `source`, `geo`, `crop`, `chat_path`. Weekly export to Sheets for BD.

### 4.3 Additional Telemetry

- **Gateway logs:** `X-Chat-Path`, `X-Cache`, `latency_ms`, `cost_cents` → Cloud Logging → Monitoring (RPS, p95, cache hit, Python inst) per [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) P2.
- **Firestore counters:** `rate_limits/free_<hash>_day_<YYYYMMDD>` + `referrals/{ref}` + `users/{uid}.entitlement`.
- **Eval:** `factory/eval` harness scores fed back as Langfuse `faithfulness` dataset runs (nightly).

---

## 5. Owners & Rituals

| Role | Owner | Ritual |
|------|-------|--------|
| Founder / PM | Dipak Harane | Weekly readout Fri 17:00 IST (funnel + cost + safety) |
| Eng (gateway+RAG+LangGraph) | Eng lead | Daily 15-min standup + deploy via `scripts/release_chat_prod.ps1` (only public lane per [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) §3) |
| BD — FPO/KVK/Mandi | BD lead | Mon field plan, Fri MoU pipeline |
| Agronomy | KVK scientist advisor | Wed gold-set review + safety firewall audit |
| Growth / Creator | Growth | Tue WA/YT calendar, Thu QR kit dispatch |
| FinOps | DevOps | Mon `cloud_cost_optimizer.ps1` dry-run review, monthly execute |

**Slack/WhatsApp:** `#krushi-funnel` (daily MAU + CAC), `#krushi-safety` (guard blocks), `#krushi-cost` (cost/req).

---

## 6. Budget (90 days, 10K path)

| Item | Amount | Note |
|------|--------|------|
| Creator fees (6) | ₹90,000 | ₹15K avg ×6 |
| FPO secretary incentive (2,400 farmers ×₹20) | ₹48,000 | Only on activation |
| Mandi posters + weatherproof QR (12) | ₹36,000 | ₹3K/APMC |
| WhatsApp HSM + API | ₹18,000 | ~₹0.30/template × 60K sends |
| KVK trial logistics | ₹24,000 | Travel + demo kit |
| Razorpay + infra overrun buffer | ₹15,000 | Hosting/Functions/Budget buffer |
| **Total** | **~₹231,000 ($2,774)** | CAC ₹92 → ₹920K implied; balance is organic + referral offset; conservative buffer 25% → **₹289K ($3,470)** |

At 140 Pro × ₹99 = ₹13,860 MRR → 21-month gross-margin payback on acquisition spend — acceptable for freemium; accelerates with annual + B2B2C.

---

## 7. Risks & Mitigations (90-day)

| Risk | Mitigation | Trigger |
|------|-----------|---------|
| WABA approval delay | Start with WhatsApp **Channel** (no approval) + SMS fallback; WABA HSM runs parallel | W2 Day 10 no approval → channel-only push |
| Mandi API stale | Agmarknet ingest 06:00 + 14:00 IST + 18:00 catch-up; circuit breaker → "भाव उद्या सकाळी अद्यतनित" + timestamp disclosure | Mandi lag >6h → pause mandi alerts, show staleness banner |
| reCAPTCHA Enterprise quota | Staging `SKIP_APP_CHECK=true` only; prod gate `ENABLE_APP_CHECK` with graceful degrade (rate limit tighter if App Check miss) | App Check fail >2% → fallback rate limit 10/min/IP |
| Creator delay | Keep 2 warm backups; micro-creators can ship in 48h | W5 creator miss → swap |
| KVK scientist leave | Two KVKs per district; gold set captured async | One KVK no-show → shift to FPO pilot weight |

---

## 8. Definition of Done — Day 90

- [ ] 10,000 MAU attributed by source, 65% activation, D30 28%
- [ ] App Check + Firestore sessions + DOMPurify + 500-char limit + paywall live on `chat.aikrushimitra.in`
- [ ] Langfuse funnel A→G live, Cloud Monitoring dashboards + 4 alert policies green, budget alert 80%/100%
- [ ] 6 FPO MoUs, 12 mandi QRs, 4 KVKs, 4 creators, referral k≥0.18, WA channel 3,500 MAU
- [ ] 120+ Pro ($14K ARR run-rate), 2 Enterprise pilots, B2B2C 300 sponsored, govt affiliate MOU draft
- [ ] MRR/ARR readout + $1M lock memo + 3 case studies

---

## 9. References

- [BUSINESS_MODEL_V1.md](BUSINESS_MODEL_V1.md) — pricing, unit economics, moat, risks
- [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) — P0/P1/P2 blockers mapped to W1/W4
- [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) — App Check, Firestore free-tier, budget alerts
- [DEPLOYMENT_REPORT_SECURITY_v8.1.md](DEPLOYMENT_REPORT_SECURITY_v8.1.md) — rate limits, security headers
- [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md) · [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) — lane allowlist, Hosting targets
- [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md) · [plans/MWF_CLOUD_COST_OPTIMIZER.md](plans/MWF_CLOUD_COST_OPTIMIZER.md) — cost fences, optimizer cadence
- [ARCHITECTURE.md](../ARCHITECTURE.md) · [architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md](architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md) — p95, MRR, LangGraph nodes
- `products/chat/package.json` v2.0.0 — `langfuse@^3.36.0`
