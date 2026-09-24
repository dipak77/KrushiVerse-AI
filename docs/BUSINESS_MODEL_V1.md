# KrushiVerse-AI — Business Model V1

> **Status:** Draft V1 · **Date:** 2026-09-24 · **Product version:** `products/chat` v2.0.0 · **Model family:** `kv-agri-18m` (MiniLMPro 18.12M Pro, GQA) — also referenced as 16M-class on-device model
> **Owners:** DipTech AI / KrushiVerse-AI (Dipak Harane)
> **Companion doc:** [GO_TO_MARKET_90_DAY_PLAN.md](GO_TO_MARKET_90_DAY_PLAN.md) · **Architecture:** [../ARCHITECTURE.md](../ARCHITECTURE.md) · [PROJECT_OVERVIEW.md](../PROJECT_OVERVIEW.md) · [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md) · [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) · [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md)

---

## 1. Executive Summary

KrushiVerse-AI (AI Krushi Mitra / शेतीमित्र AI) is a regional-first agri intelligence OS: Marathi-first chat (30 chats/day free), grounding in mandi prices + weather + ICAR PoP, image diagnosis, and LangGraph tool orchestration — deployable via a light Firebase path today and a private `krushi-infer` path when neural is promoted. See [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md) and [PROD_CHAT_SECURITY_COST_REVIEW.md](PROD_CHAT_SECURITY_COST_REVIEW.md) for the live cost-efficient topology.

**Path to $1M ARR in this doc:** a freemium funnel (80% Free / 15% Pro / 5% Enterprise in strict illustration, realistic operating mix ~92% / 7.5% / 0.5% at scale) converts WhatsApp + FPO + KVK + mandi QR traffic into ₹99/mo Pro and ₹5,000/mo FPO seats. **Unit economics at 100K registered (illustrative 80/15/5):** ~$2.0M ARR domestic pricing; **realistic mix at 100K farmers + ~120 FPOs:** ~$0.31M ARR — therefore $1M requires either ~280K farmers on realistic mix or ~55K farmers on the strict 80/15/5 mix with blended $2/mo international pricing. Full math in §4.

---

## 2. Value Proposition by Persona

### 2.1 Persona A — Smallholder Farmer (Marathi, 1–3 acres, Vidarbha / Marathwada / W. Maharashtra)

- **Profile:** Reads Marathi (Devanagari), uses low-cost Android + Jio, voice/typing mix, 1–2 crops per season (soybean, cotton, tur, onion). Trusts neighbor + Krishi Sevak more than a helpline.
- **Jobs-to-be-done:** "सध्या कापसाला ठिबक किती तास देऊ?", "पानावर डाग — कोणता रोग? किती औषध?", "उद्या पाऊस आहे का? फवारणी करावी का?", "सोलापूर मंडी आज भाव काय?"
- **KrushiVerse promise:**
  - **Marathi-first grounded answer with citations:** not a generic LLM guess — hybrid RAG (Vector + BM25 + GraphRAG via `app/knowledge/hybrid_search.py` + `graph_rag.py`) + live mandi/weather evidence, rendered in Marathi with transliteration tolerance (see [architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md](architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md) and [DECG_2.0_SPECIFICATION.md](architecture/DECG_2.0_SPECIFICATION.md)).
  - **Conflict-aware safety:** LangGraph arbiter blocks a foliar spray if Open-Meteo shows rain ≥2.5 mm / 50% prob, checks soil pH vs. DAP, enforces pre-harvest interval (PHI). See [architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md](architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md) §4.
  - **Visual diagnosis on Pro:** upload leaf/Soil Health Card photo → disease/NPK plan (via `app/vision/disease_classifier.py` + `ocr_processor.py`), with fallback skill cards on Free.
  - **Mandi + weather next-action:** not "info" but "postpone spray 24h, sell at X mandi after Thursday, irrigate Y hours by ETc" (`app/live_feeds/`, `app/predictive/`).
- **Free vs. Pro trigger:** hits 30 chats/day cap during pest season → paywall nudge: "आजची मर्यादा संपली — ₹99 मध्ये फोटो-तपासणी + मंडी अलर्ट अनलॉक करा".
- **Success metric:** 7-day retained farmer who took a recommended action (spray postponed, dose corrected, mandi timed). Measured via Langfuse event `action_taken`.

### 2.2 Persona B — FPO / Cooperative (50–500 members, 1–2 staff, one mandi cluster)

- **Profile:** Secretary/CEO aggregates member queries, negotiates input bulk purchase, needs repeatable advisories, scheme eligibility, and price dashboards. Pays from FPO budget, not per-farmer UPI.
- **Jobs-to-be-done:** "Weekly PoP sheet for 200 soybean acres in Latur", "Which members are eligible for PMFBY / PoCRA / Magel Tyala?", "Send mandi price digest to WhatsApp group", "Private data not sent to open AI".
- **KrushiVerse promise:**
  - **Enterprise workspace:** FPO-branded dashboard (parked `products/farmer` → `dashboard.aikrushimitra.in` per [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md)), member roster, plot memory (`app/memory/farm_memory.py`), bulk RAG over FPO's own PoP PDFs.
  - **Custom RAG + API:** FPO uploads its package-of-practices / past advisories → private Qdrant namespace + GraphRAG entity linking (AgriKG ontology per [ARCHITECTURE.md](../ARCHITECTURE.md) Layer 2–3). API `POST /api/rag/advanced` scoped to tenant.
  - **Broadcast & alerts:** mandi arrival/price trend push via WhatsApp template; weather frost/rain gate for the FPO's taluka.
  - **Governance:** PII segmentation by `tenant_id`, consent, audit logs, source citations with publisher + timestamp (Layer 7–8 in ARCHITECTURE.md).
- **Willingness to pay:** ₹2,499–₹9,999/mo depending on active members + API QPS (see §3).
- **Success metric:** FPO renews quarterly; ≥60% member MAU; ≥2 broadcast digests/week sent.

### 2.3 Persona C — Agri-Input Retailer (1 shop, 3–8 villages, sells Urea/DAP/MOP, seeds, pesticides)

- **Profile:** Retailer is the de facto extension worker. Farmers ask "किती मात्रा?" before buying. Retailer wants footfall, basket size, and liability cover (correct dose).
- **Jobs-to-be-done:** "Give printed dose slip for 1 acre tomato", "Which fungicide for early blight at flowering?", "Stock which SKU next week?"
- **KrushiVerse promise:**
  - **Dose slip + label compliance:** `app/predictive/fertilizer_planner.py` converts SHC NPK → Urea/DAP/MOP bag math; firewall checks dose/unit + PHI + PPE.
  - **QR counter kit:** shop QR → Free chat; retailer upsells Pro via affiliate code (tracks at gateway `products/chat/index.js` per [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) free-tier + App Check flow).
  - **Demand signal:** anonymized top queries per taluka → retailer stocks right SKU.
  - **Monetization angle:** Retailer is a **distribution partner** (CAC offset) and a **future B2B2C sponsor** (input-company co-pay for Pro seats).
- **Success metric:** QR scans/shop/week; affiliate Pro conversions; retailer NPS.

---

## 3. Pricing Tiers

| Tier | Price (IN) | Price (Intl) | Quota & Features | Enforcement (today) | Target Gross Margin |
|------|-----------|-------------|------------------|---------------------|---------------------|
| **Free** | ₹0 | $0 | **30 chats/day/Firebase UID**, skill cards, hybrid RAG, weather (Open-Meteo), market guidance, no image diagnosis; upgrade prompt at 25/30. | `FREE_TIER_DAILY_LIMIT=30` + Firestore `rate_limits` per [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) §P1/P3; gateway rate limit 30 POST/min/IP + 5/min tighter on API per [DEPLOYMENT_REPORT_SECURITY_v8.1.md](DEPLOYMENT_REPORT_SECURITY_v8.1.md) | — (acquisition) |
| **Pro** | **₹99/mo** (₹1,188/year) | **$2/mo** ($24/year) | **300 chats/day**, **image diagnosis** (leaf disease + SHC OCR), **mandi alerts** (daily/weekly push), voice input (Web Speech → Whisper path), priority RAG + lower truncation, SHC history & farm memory, no ads. | Firebase Auth (anonymous → phone → Google) + `products/chat` paywall stub; Stripe/Razorpay webhook → Firestore `users/{uid}.entitlement=pro`; gateway checks `entitlement` before quota bump (`PRO_TIER_DAILY_LIMIT=300`). | 75–82% |
| **Enterprise** | **₹2,499 / ₹5,999 / ₹9,999 mo** (Starter/Growth/Scale) | **$29 / $79 / $149 mo** | Everything in Pro **plus:** FPO/API: custom RAG namespace (private Qdrant + BM25), 500–5,000 members, 2–20 QPS API, SLA, data residency, SSO, usage & audit dashboard, PoP/broadcast templates. Billed per FPO/retail-chain entity, not per farmer. | `tenant_id` isolation + API key + `ADMIN_SECRET`/`INTERNAL_KEY` per [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) §1; `serve/infer` tenant-scoped retrieval via [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) `serve/` lane. | 80–88% |

### Packaging notes

- **Free quota rationale:** 30/day stops bill-bomb (see [PROD_CHAT_SECURITY_COST_REVIEW.md](PROD_CHAT_SECURITY_COST_REVIEW.md) C1/H3) while letting a farmer finish a pest episode (5–10 turns). Shown in `PENDING_AND_NEXT_PLAN.md` Sprint 4.
- **Pro price rationale:** ₹99 = 1.5–2× a pesticide sachet; $2 = global floor. Annual option: ₹999/year ($18) — 15% discount — to lower churn drag.
- **Enterprise fencing:** no freemium API; only RAG cards reach free. Neural + private ingestion only on paid tenant (cost fence from [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md) priority table).

---

## 4. Unit Economics to $1M ARR

### 4.1 Definitions & Assumptions (all assumptions stated)

| Parameter | Value (assumption) | Source / justification |
|-----------|-------------------|------------------------|
| **FX** | ₹83.3 = $1 | Blended FY26. Used to convert domestic ARR to USD for $1M target. |
| **Pro ARPU (domestic)** | ₹99/mo = ₹1,188/year = **$14.26/year** | Tier §3. Annual prepaid blended ARPU modeled at $13.1 after 15% annual discount on ~20% of cohort. |
| **Pro ARPU (international / blended $2/mo)** | $24/year, blended $22 after annual discount | Used in parallel column; India GTM is domestic-heavy so primary $1M path shown on $14.26. |
| **Enterprise ARPU** | **₹5,000/mo avg** = ₹60,000/year = **$720/year** (mix of Starter/Growth/Scale) | Reference: ₹2,499 × 40% + ₹5,999 × 40% + ₹9,999 × 20% ≈ ₹5,320; rounded down to ₹5,000 avg. US mirror $79/mo avg. |
| **Gross margin** | **80%** Free→Pro path, 84% Enterprise (RAG/API heavier) | Live path is skill cards + RAG (cheap, no torch by default per [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md)); neural only on 5–10% of Pro queries (`NEURAL_DEFAULT=0`). Measured as `cost_per_request` in Node gateway. |
| **Variable cost per request** | ₹0.08 (card/RAG), ₹0.45 (neural `krushi-infer` torch), ₹0.03 (cache hit <2 ms per [PROJECT_OVERVIEW.md](../PROJECT_OVERVIEW.md) §2.4) | Derived from gateway LRU + Firestore quota + Open-Meteo free tier. At 80% cache on repeat rabi queries effective cost ≈ ₹0.06. |
| **CAC — Free (organic)** | **₹90 ($1.08)** blended | WhatsApp+QR+referral loop; YouTube creator ₹1,500 per 1,000 views → ~2% CTR. Validated target in §5. |
| **CAC — Pro** | **₹400 ($4.80)** | 4.4× free CAC; paywall upsell + UPI friction. Drops to ₹280 after FPO affiliate (B2B2C). |
| **CAC — Enterprise (per FPO)** | **₹12,000 ($144)** | Field BD + KVK workshop. Drops to ₹7,000 after case-study flywheel. |
| **Churn — Pro** | **7% monthly** → ~58% annual (cohort) | Agri seasonality: rabi exit churn spike. Mitigated by annual plan + mandi alerts. Sensitivity in §4.4. |
| **Churn — Enterprise** | **18% annual** | 1-year FPO contract + sarpanch procurement cycle. |
| **LTV formula** | Monthly: `ARPU_month × margin / monthly_churn` · Annual: `ARR × margin / annual_churn` | Standard SaaS; presented both. |
| **Net Revenue Retention (NRR)** | Pro 78% (seasonal churn > expansion), Enterprise 108% (seat expansion) | Enterprise expands members/QPS in year 2. |

### 4.2 LTV & CAC Payback

| Tier | ARPU/mo | Margin | Monthly churn | **LTV (monthly)** | CAC | **CAC payback** | Annual churn | **LTV (annual)** |
|------|---------|--------|---------------|-------------------|-----|-----------------|--------------|------------------|
| **Pro (₹99)** | ₹99 | 80% → ₹79.2 | 7% | **₹1,131 ($13.6)** | ₹400 ($4.80) | **5.1 mo** | 58% | ₹1,138 ($13.7) — converges; with annual plan cohort churn 42% → **₹2,829 ($34)** |
| **Pro ($2)** | $2.00 | 80% → $1.60 | 7% | **$22.86** | $4.80 | 3.0 mo | 58% | $33.10 |
| **Enterprise** | ₹5,000 | 84% → ₹4,200 | 1.64% mo (18% annual) | **₹256,098 ($3,075)** | ₹12,000 | **2.9 mo** | 18% | **₹280,000 ($3,360)** at ₹60K ARR ×0.84/0.18 |
| **Enterprise ($79 avg)** | $79 | 84% → $66.36 | 1.64% | **$4,046** | $144 | 2.2 mo | 18% | $4,424 |

**Reading:** Pro LTV/CAC ≈ 2.8× (monthly churn) → 7.1× with annual-prepaid mix — healthy if annual take-rate ≥20%. Enterprise LTV/CAC ≈ 21× — funds free-user acquisition.

### 4.3 ARR Math at Tier Mixes (the $1M table)

#### A — Strict illustration: 80% Free / 15% Pro / 5% Enterprise (as requested)

> Counts Enterprise as individual accounts (each FPO = 1 customer). Costs converted at ₹83.3.

| Total registered customers | Free (80%) | Pro (15%) | Enterprise (5%) | **ARR (domestic Pro ₹1,188 + Enterprise ₹60K)** | **ARR (blended $24 Pro + $720 Ent)** | **Blended ARR with 30% intl Pro** | Gross profit (80%/84% blended) |
|---|---|---|---|---|---|---|---|
| **10,000** | 8,000 | 1,500 | 500 | ₹1,782,000 + ₹30,000,000 = **₹31.78M = $381,600** | $36,000 + $360,000 = **$396,000** | $390,000 | ~$320K |
| **50,000** | 40,000 | 7,500 | 2,500 | ₹8.91M + ₹150M = **₹158.9M = $1,907,800** | $180,000 + $1,800,000 = **$1,980,000** | $1,950,000 | ~$1.62M |
| **100,000** | 80,000 | 15,000 | 5,000 | ₹17.82M + ₹300M = **₹317.82M = $3,815,600** | $360,000 + $3,600,000 = **$3,960,000** | $3,900,000 | ~$3.24M |

**$1M crossover on strict mix:**
- Domestic pricing: **~26,250 total customers** → 3,938 Pro + 1,312 Ent → ARR ≈ $1.01M.
- International $24 Pro pricing: **~25,300 total** → ARR ≈ $1.00M.
- Blended: **~25,700 total**. Bottom line: the 5% Enterprise tail dominates — 500 FPOs at 10K is already an enterprise-heavy book.

#### B — Realistic operating mix (recommended for planning)

Farmers ≠ FPOs. FPOs are separate legal entities. At India scale, a district with 50K farmers has 20–40 FPOs, not 2,500.

| Total farmer MAU | Farmer split: Free / Pro | FPO/seats (Enterprise customers) | **ARR (domestic)** | **ARR (blended intl Pro)** | Notes |
|---|---|---|---|---|---|
| **10,000** | 9,200 Free (92%) / 800 Pro (8%) | 12 FPOs @ ₹60K | 800×₹1,188 + 12×₹60K = **₹1.67M = $20,050** | $14,600 | Pre-PMF pilot (reality check) |
| **50,000** | 45,000 / 5,000 (10%) | 50 FPOs | 5,000×₹1,188 + 50×₹60K = **₹8.94M = $107,300** | $141,000 | Early district scale |
| **100,000** | 88,000 / 12,000 (12%) | 120 FPOs | 12,000×₹1,188 + 120×₹60K = **₹21.46M = $257,600** | $352,800 | 2–3 districts |
| **280,000** | 240,800 / 39,200 (14%) | 340 FPOs | ₹46.56M + ₹20.40M = **₹66.96M = $803,800** domestic → + Govt affiliate + sponsored Pro lifts to **$1.02M** | $1.18M | **$1M domestic requires govt/input affiliate kicker** |
| **100,000 farmers + 900 Enterprise @ ₹60K (if 5% were literal)** | — | 5,000 Ent unrealistic | — | **$3.92M** | Strict illustration only — not an operating plan |

> **Interpretation:** With realistic FPO density, **$1M ARR on farmer Pro alone needs 70% intl pricing + annual plans** or a **B2B2C/government affiliate** (input company sponsors ₹200/farmer/year, or MAHADBT/PM-KISAN scheme referral fee ₹50/eligible farmer). §6 playbook quantifies the affiliate.

#### C — Sensitivity (what moves $1M)

| Lever | Base | Better | ARR at 100K farmers (realistic mix) |
|-------|------|--------|-------------------------------------|
| Pro conversion | 12% | 18% (annual nudge + mandi alerts) | $257K → **$382K** (+49%) |
| Pro price | ₹99 | ₹149 (adds voice+100 images/mo) | $257K → $368K (+43%), churn +1.2 pp assumed |
| Enterprise ARPU | ₹60K | ₹96K (Scale-heavy) | $257K → $330K (+28%) |
| Govt/input affiliate | ₹0 | ₹150/farmer/year on 40% base | +₹6.0M (**+$72K**) |
| Annual prepaid share | 20% | 45% | LTV $13.7 → $34; churn drag -16 pp; ARR same year, **NRR +18 pp** |

### 4.4 Cohort & Churn View

- **Pro cohort (1,000 pays in Month 0):** Month 1: 930 · M3: 810 · M6: 704 · M12: 420 (58% annual churn). With mandi alerts + seasonal push, M12 retention 48% → 520 retained; annual plan holders retain 71%.
- **Enterprise cohort (100 FPOs):** Year 1 renew 82/100; 18 churned → 12 re-win in Y2 via referral; expansion 8 FPOs upgrade Starter→Growth.
- **Payback:** Pro CAC ₹400 recovered in ~5 months; Enterprise in <3 months — so Q2 cash from a January campaign funds Q3 acquisition.

---

## 5. Distribution to First 10,000 (0 → 10K MAU)

**Doctrine:** Be where the farmer already is — WhatsApp, mandi, KVK demo plot — not an app store. Chat is at `chat.aikrushimitra.in` (live) + `products/chat` per [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md) and [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md).

### 5.1 Six Channels (with weekly targets)

| # | Channel | Mechanic | Owner | Asset | Target (12 weeks) | CAC | Conversion |
|---|---------|----------|-------|-------|-------------------|-----|------------|
| **1** | **WhatsApp channel** | Channel + Business API template → daily mandi mini-card + CTA "पुन्हा विचारा — chat.aikrushimitra.in". Auto-replies pipe to chat via `FARMER_API_URL` bridge (see [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) P2). | Growth + Eng | HSM templates (Marathi), opt-in QR | 3,500 MAU | ₹55 | 22% opt-in→chat |
| **2** | **FPO partnerships (anchor 6)** | MoU with 6 FPOs (Solapur, Nashik, Ahmednagar, Pune, Jalgaon, Nagpur) — 80–300 members each. Secretary demos at weekly meeting; bulk-import FPO PoP into private RAG pilot. | BD (FPO) | FPO kit: poster + QR + Marathi 1-pager + secretary incentive ₹20/activated farmer | 2,400 MAU (400/FPO) | ₹110 | 55% of members active in 14 days |
| **3** | **KVK pilots (4)** | Joint advisory day: KVK scientist co-signs answer, farmers compare KrushiVerse vs. KVK sheet. Captures gold eval. | Agronomy + KVK | Trial protocol, feedback sheet, SHC OCR demo | 800 MAU (200/KVK) | ₹95 | High trust → 70% W2 retention |
| **4** | **YouTube Marathi creators (4–6)** | 60–90s integration: "मी शेतात फोटो काढला, KrushiVerse ने रोग ओळखला". Codes `CREATOR10` → 10% off Pro. | Creator ops | Creator brief + UTM `?utm_source=yt_*` → gateway logs | 2,000 MAU (300–500/creator) | ₹140 | 8–12% view→chat |
| **5** | **Referral loop (farmer → farmer)** | "मित्राला पाठवा — दोघांना 7 दिवस Pro". Link `?ref=<uid>` → Firestore `referrals`. Payout after referee sends 3 chats. | Product | Referral card (Marathi), share sheet | 1,200 MAU via referrals (k-factor 0.18 → 0.32 after reward) | ₹45 marginal | Viral lift 18–32% |
| **6** | **Offline QR at mandis (12 APMCs)** | A1 poster at entry + weighing desk: "आजचा भाव विचारा — QR स्कॅन करा". Weekly price board sync with Agmarknet pull (`app/live_feeds/market_feed.py`). | Field ops | Weatherproof QR, weekly mandi sheet | 1,800 MAU (150/mandi) | ₹70 | Spikes on market days (Thu–Sat) |

**Math:** 3,500+2,400+800+2,000+1,200+1,800 = **11,700 gross** → 10,000 MAU after 14% overlap/dedupe (phone-auth dedupe). **Blended CAC at 10K: ~₹92 ($1.10)** — within §4.1.

### 5.2 10K Funnel Gates

- **Gate 1 — Activation:** ≥3 chats in first 7 days + 1 live-feed query (weather/mandi) → 62% of registrants.
- **Gate 2 — Trust:** citation tap rate ≥18%, "was this helpful? हो/नाही" ≥4.2/5.
- **Gate 3 — Pay intent:** ≥2 sessions hitting 25/30 cap → shown Pro wall; 9–13% convert in rabi pressure.

All gates instrumented via Langfuse traces + gateway `X-Chat-Path` header (`phase-f-skill-anchor` vs `flagship-rag` vs `neural-krushi-infer`) per [PROD_CHAT_SECURITY_COST_REVIEW.md](PROD_CHAT_SECURITY_COST_REVIEW.md) cheatsheet.

---

## 6. Scaling to 100K — Playbook

### 6.1 District-Wise Rollout (hub-and-spoke)

Do not spray nationally. Roll **district by district** where RAG + market coverage is green.

| Phase | Districts | MAU | Entry | Exit criteria |
|-------|-----------|-----|-------|---------------|
| **Wave 1** (Mo 3–5) | Pune, Nashik, Solapur, Ahmednagar | 10K → 35K | FPO 6 → 18; KVK 4 → 8; mandi 12 → 28 | ≥75% queries have mandi+weather evidence <6h fresh; p95 ≤1.2s per [ARCHITECTURE.md](../ARCHITECTURE.md) target; retention D30 ≥ 28% |
| **Wave 2** (Mo 6–9) | Jalgaon, Nagpur, Aurangabad, Kolhapur, Sangli | 35K → 75K | Add 20 FPOs; language expand §6.2 | Pro conversion ≥12%; Enterprise ≥50 FPOs; cost per request <₹0.10 |
| **Wave 3** (Mo 10–14) | Rest of MH + border KA/MP (Belagavi, Khandwa) | 75K → 100K+ | Input B2B2C §6.3 + govt affiliate §6.4 | NRR Enterprise >105%; blended CAC <₹110; support ticket <1.5% MAU |

**Operational cadence per district:** 1 week data sprint (mandi codes + PoP ingest + KG triples), 1 week FPO/KVK onboarding, 2 weeks growth push, 1 week eval + RAG reindex (independent of model training per [plans/MWF_DECISION_LOCK.md](plans/MWF_DECISION_LOCK.md) D9).

### 6.2 Language Expansion

- **Now:** Marathi + English (already), tokenized with 8k unigram SentencePiece (`configs/config_v3_18M_pro.json`) per [PROJECT_OVERVIEW.md](../PROJECT_OVERVIEW.md) §2.2.
- **Next:** Hindi (largest spillover — MP, KA Hindi pockets) via same tokenizer + BGE-M3 1024-d enrichment (ARCHITECTURE Layer 2) + LangGraph vernacular trie extension for Hindi entities (add to `core/agents/langgraph_orchestrator` per [architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md](architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md) §5).
- **Voice:** Whisper STT + Marathi/Hindi TTS behind feature flag; latency budget separated from text p95 (ARCHITECTURE §Production targets).
- **Rule:** No new language without a 200-query golden set (balanced intent, transliteration) and ≥94% intent accuracy target (ARCHITECTURE §Product targets) before rollout.

### 6.3 B2B2C via Input Companies (pesticide / seed / fertilizer)

- **Offer:** Input co sponsors Pro for its dealer network: "Buy ₹5,000 of X → 3 months Pro free". KrushiVerse bills brand at **₹220/farmer/quarter** (bulk), farmer pays ₹0, brand gets anonymized demand heatmap + attribution (`utm_source=input_<brand>`).
- **Economics:** At 100K MAU, 25% sponsored = 25,000 × ₹220/qtr = **₹22M/year ($264K)** — closes the $1M gap without raising farmer price. Modeled after UPI affiliate and KVK trust bundle. Governance: never bias chemical advice; firewall + citation checks remain (DECG Layer 7–8); sponsored tag disclosed.
- **Targets:** 2 brands by Mo 7, 5 brands by Mo 12.

### 6.4 Government Scheme Affiliate

- **Mechanic:** Government Agent (`app/agents/government_agent.py`) maps eligibility (PM-KISAN, PMFBY ₹1 crop insurance, PoCRA, Magel Tyala). Affiliate = assisted application via CSC/FPO → **₹50 referral fee** (disclosed, opt-in) or FPO service fee share.
- **Scale math:** 40% of 100K = 40,000 eligible × ₹50 = **₹2.0M/year ($24K)** direct + retention lift (scheme users retain 1.8×).
- **Freshness SLA:** scheme content reindexed weekly; source allowlist + effective dates per ARCHITECTURE Layer 0–2 — stale scheme = suppressed answer.

### 6.5 Capacity & Cost Scaling

- Keep `min-instances=0` (cost rule from [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md)) until p95 breach; then `min=1` only in rabi peak (20:00–22:00).
- `krushi-infer` at 100K MAU: if Pro=12% (12K) × 6 queries/day × 10% neural = 7,200 neural inferences/day → at 1.5 s × 2 vCPU → ~3 instance-hours/day → ~$90/mo — negligible vs. Pro revenue $14K/mo. Cache hit on 35% weather/mandi cuts it further.
- Use `scripts/cloud_cost_optimizer.ps1` monthly (see [plans/MWF_CLOUD_COST_OPTIMIZER.md](plans/MWF_CLOUD_COST_OPTIMIZER.md) checklist).

---

## 7. Moat

| Moat pillar | What it is | Why it compounds | Evidence in repo |
|-------------|------------|----------------|------------------|
| **1. On-device 16M-class model (18.12M Pro, GQA, RoPE, SwiGLU)** | Custom Marathi-English agri LM (`core/models/v3_18M_pro.py`, `factory/pretrain_18M_pro.py`, `configs/config_v3_18M_pro.json`), quantized INT8/GGUF via `mini/models/quantize.py`; runs CPU/local GPU, no per-token OpenAI bill. | Cost per neural request ~₹0.45 vs. ₹2–4 for frontier API; deployable offline at FPO edge; weights never baked into Hosting/Functions per [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) §3 allowlist. | [PROJECT_OVERVIEW.md](../PROJECT_OVERVIEW.md) §2.2, [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) §4–5 |
| **2. Vernacular RAG + AgriKG** | BGE-M3 1024-d + BM25 + RRF (k=60) + cross-encoder rerank + GraphRAG (NetworkX / Neo4j) over crop↔disease↔fertilizer↔scheme triples, entity-normalized via `mini/taxonomy` Marathi aliases (`कांदा`=Onion). | Retrieval MRR ≥0.89 & faithfulness ≥0.91 targets (ARCHITECTURE §Product targets); generic web RAG fails on "ऊस पाणी चिकण" → miss. | `app/knowledge/*`, `app/memory/farm_memory.py` |
| **3. Mandi + weather grounding** | Live Open-Meteo + Agmarknet/`data.gov.in` via `app/live_feeds/` with freshness metadata (timestamp, source, expiry) — never served from stale cache for live prices. | Farmer action depends on *today's* price/rain, not a 2023 blog; builds trust vs. hallucinated advice; creates switching cost once FPO ingest is tenant-scoped. | `app/live_feeds/weather_feed.py`, `market_feed.py`, [PROD_CHAT_SECURITY_COST_REVIEW.md](PROD_CHAT_SECURITY_COST_REVIEW.md) path cheatsheet |
| **4. LangGraph tool orchestration** | 14-node `AgriStateGraph` (`core.agents.langgraph_orchestrator`): sanitize → vernacular entity → planner → DECG retrieval → map-reduce `Send()` tool workers → conflict arbiter (rain-vs-spray etc.) → safety firewall → grounded synthesizer → output guard → telemetry. Typed state, max 6 hops, HITL `interrupt()` for missing crop/dose. | Cross-agent negotiation prevents real harm (spray before rain = runoff + wasted ₹). Observable trace for eval & Langfuse. Linear if-ladder cannot do this. | [architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md](architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md) §2–5 |
| **5. Data flywheel (consented)** | Each KVK/FPO session → provenance + feedback + held-out gold sets (`factory/eval/`, `tests/app1_client`) → quality gate → LoRA/SFT → `factory/registry/MODEL_REGISTRY.json` promotion without full pretrain (per [plans/MWF_DECISION_LOCK.md](plans/MWF_DECISION_LOCK.md) D8). | Model improves on farmer dialect (Devanagari longest-match trie) while RAG reindexes weekly — competitors retraining generic LLM do not get this loop. | [MODEL_AND_DATA_VERSIONING.md](MODEL_AND_DATA_VERSIONING.md), [docs/plans/MWF_DECISION_LOCK.md](plans/MWF_DECISION_LOCK.md) |
| **6. Cost-shaped serving** | LRU `/api/*` cache <2 ms (gateway `lru-cache`), `NEURAL_DEFAULT=0`, `INTERNAL_KEY` private infer, `min-instances=0`, no torch in Functions (slim `requirements.txt`). | Gross margin 80%+ at ₹99; frontier-wrapper competitors bleed on token bill at 30 chats/day. | [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md), [DEPLOYMENT_REPORT_SECURITY_v8.1.md](DEPLOYMENT_REPORT_SECURITY_v8.1.md) |

**Net effect:** a regional competitor needs the tokenizer + Agmarknet ingest + FPO relationships + LangGraph arbiter — not just a prompt.

---

## 8. Risks & Mitigations

| Risk | Impact | Probability | Mitigation | Owner | Signal / Test |
|------|--------|-------------|------------|-------|---------------|
| **Hallucination — wrong dose / chemical** | Farmer harm, liability, FSSAI breach, churn | High if RAG stale / neural ungated | DECG Layers 7–8: citation required (doc+page+timestamp), numeral allowlist, CIBRC firewall, output guard; Expert escalation path; `NEURAL_DEFAULT=0` so anchors/RAG serve 90% queries; eval gates (agric accuracy, hallucination rate) in `factory/eval/`. | Agronomy + Eng | faithfulness (RAGAS) <0.91 → block release; red-team safety probes 100% refusal on double-dose mix (see `archive/v2_15M_plan/KrushiVerseAI_15M_Prod_Plan.md` success criteria) |
| **Data freshness — old mandi/weather/scheme** | Mis-timed sale, spray before rain, stale subsidy | High (API flakes) | Freshness metadata + circuit breakers + offline fallback (ARCHITECTURE §Production concerns); Redis cache keyed by `locale+geo+freshness_class+knowledge_version`; live prices never from stale cache; IMD/mandi adapters tagged with `retrieval_timestamp`; reindex cron + alert if lag >6h. | Live-feeds Eng | `market_feed` p95 lag dashboard; alert if any mandi >24h stale |
| **Cost per request blow-up** | Gross margin collapse, budget breach | Med (if neural forced) | `NEURAL_DEFAULT=0`, skill anchors first, gateway quota + App Check (fixes C1 in [PROD_CHAT_SECURITY_COST_REVIEW.md](PROD_CHAT_SECURITY_COST_REVIEW.md)), Firestore free-tier, budget alert ₹500 (80%/100%) per [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) §5, `cloud_cost_optimizer.ps1` monthly, torch off Functions. | FinOps | Cost/request >₹0.12 for 3 days → auto `FARMER_PROXY_ENABLED=false` + throttle |
| **Translation/vernacular collapse** | Marathi answer ungrammatical → trust loss | Med | SentencePiece unigram 8k trained on Marathi agri corpus; longest-match Devanagari trie preserves entities; golden multilingual queries + usability eval per ARCHITECTURE §Evaluation; never drop citation spans during compression. | NLP | Marathi fluency eval <threshold → block release; feedback "समजले नाही" >12% → rollback |
| **Prompt injection / bill-bomb** | Data exfil, abuse, cloud bill | High (public endpoint) | 26-pattern blocklist at Node + Python (M2), App Check + Firebase Auth on gateway (C1→ fixed via Hosting→Node rewrite), CORS allowlist only (`aikrushimitra.in`, `chat.*`, Vite 5174/5175) per [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md), rate limit + WAF (Cloud Armor optional P2). | Security | Injection block rate >99% on eval; RPS >100/min alert fires |
| **KVK/FPO channel concentration** | Single FPO churn = 300 MAU loss | Med | 6→26 FPOs diversified, no district >20% MAU; referral loop reduces paid CAC dependency; govt + input B2B2C hedge. | BD | Weekly MAU by source; alert if top source >30% |
| **Model not in prod (cost fence)** | Feature promise vs. availability gap | Current | Keep Phase F anchors (no torch) as product; Phase 2 (`krushi-infer` with GCS weights) only after honest `content_pass` eval per [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) §5. No silent fallback. | Eng/PM | `X-Chat-Path` histogram: anchors+RAG ≥85% before Phase 2 |

---

## 9. Metrics & Instrumentation (North Star → Langfuse Funnel)

**North Star:** **Weekly Active Farmers who took a grounded action** (spray/irrigate/mandi timing executed) — not chats.

| Funnel stage | Event | Instrument | Target at 10K | Target at 100K |
|--------------|-------|------------|---------------|----------------|
| Acquisition | `qr_scan`, `yt_click`, `wa_optin`, `fpo_invite` | Gateway UTM + Firestore `acquisition_source` + Langfuse `trace.metadata.source` | 14K scans → 10K MAU | 140K scans → 100K MAU |
| Activation | `first_3_chats_7d` + `live_feed_query` | Langfuse trace `retrieved_context.freshness <6h` | 62% | 68% |
| Trust | `citation_tap`, `helpful_ho` | UI Telemetry → Langfuse score | 18% tap, 4.2/5 | 22% tap, 4.4/5 |
| Monetization | `paywall_view`, `checkout_start`, `pro_activated` | Razorpay webhook → Firestore `entitlement` → Langfuse `conversion` | 11% Pro conversion on cap-hit cohort | 14% |
| Retention | `D7`, `D30`, `seasonal_return` | Firestore `farm_memory` + Langfuse cohort | D30 28% | D30 34% |
| Expansion | `fpo_broadcast_sent`, `api_qps` | `tenant_id` traces | 12 FPOs active | 120 FPOs |
| Safety | `safety_violation`, `output_guard_block`, `faithfulness` | DECG output_guard + eval harness | faithfulness ≥0.91 | ≥0.93 |

**Instrumentation path (Langfuse → conversion funnel):** `products/chat/index.js` (gateway) wraps every `/api/chat` in a Langfuse trace (`langfuse@^3.36.0` per `products/chat/package.json`) → tags `model_version` (registry `production` pointer), `knowledge_version`, `locale=mr`, `geo=taluka`, `chat_path` (anchor/RAG/neural), `cache_hit`, `cost_cents`, `entitlement` → streamed to Langfuse → dashboard cohorts by source/crop/district → funnel `acquisition → activation → paywall → Pro → retention`. See [GO_TO_MARKET_90_DAY_PLAN.md](GO_TO_MARKET_90_DAY_PLAN.md) §4 for week-by-week dash wiring.

---

## 10. Appendix — Cost per Request Sanity Check

At 100K MAU × 4 chats/day avg × 30 days = 12M chats/mo.

| Path | Share | Cost | Monthly |
|------|-------|------|---------|
| LRU cache hit (gateway) | 20% → 2.4M | ₹0.03 | ₹72K |
| Skill anchor / RAG (Python cheap) | 70% → 8.4M | ₹0.08 | ₹672K |
| Neural `krushi-infer` | 10% → 1.2M | ₹0.45 | ₹540K |
| **Weighted avg** | 100% | **≈ ₹0.107** | **₹1.284M ($15.4K/mo)** |

Revenue at 100K realistic mix: ₹1.79M/mo (12K Pro ₹1.188M + 120 FPO ₹0.60M) → **gross margin 28% at 100K if neural 10%** — hence the fence: keep neural at 5–7% until LTV improves, margin lifts to 45–55%. With B2B2C sponsorship (+₹1.83M/mo from input co at 25K sponsored) margin becomes 62%+. The lever is **cache + anchors**, not cheaper GPUs.

> **A note on a $420/mo @10k QPD figure:** cloud-bill figures are environment-dependent. Publish only with a dated workload definition per [ARCHITECTURE.md](../ARCHITECTURE.md) cost note — we do not claim one here; we show componentized math above.

---

## 11. References (verified)

- Architecture & serving lanes: [ARCHITECTURE.md](../ARCHITECTURE.md) · [PROJECT_OVERVIEW.md](../PROJECT_OVERVIEW.md) · [PRODUCT_ARCHITECTURE.md](PRODUCT_ARCHITECTURE.md) · [PRODUCT_SURFACES.md](PRODUCT_SURFACES.md)
- Deployment & cost fences: [DEPLOYMENT_PROCEDURE.md](DEPLOYMENT_PROCEDURE.md) · [COST_OPTIMIZED_DEPLOY_HANDOFF.md](COST_OPTIMIZED_DEPLOY_HANDOFF.md) · [PROD_CHAT_SECURITY_COST_REVIEW.md](PROD_CHAT_SECURITY_COST_REVIEW.md) · [plans/MWF_CLOUD_COST_OPTIMIZER.md](plans/MWF_CLOUD_COST_OPTIMIZER.md)
- Next plan & blockers: [PENDING_AND_NEXT_PLAN.md](PENDING_AND_NEXT_PLAN.md) · [DEPLOYMENT_REPORT_SECURITY_v8.1.md](DEPLOYMENT_REPORT_SECURITY_v8.1.md)
- Agentic orchestration: [architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md](architecture/LANGGRAPH_AGENTIC_ORCHESTRATION.md) · [architecture/DECG_2.0_SPECIFICATION.md](architecture/DECG_2.0_SPECIFICATION.md) · [architecture/SEARCH_GROUNDING_REVIEW.md](architecture/SEARCH_GROUNDING_REVIEW.md)
- Model & data versioning: [MODEL_AND_DATA_VERSIONING.md](MODEL_AND_DATA_VERSIONING.md) · `configs/config_v3_18M_pro.json`
