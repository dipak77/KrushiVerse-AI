# 📋 AI Krushi Mitra — Pending Items & Next Plan

**Date:** 27 July 2026  
**Version:** v8.1.0-security  
**Author:** DipTech AI Engineering  

---

## 1. Pending Items (Must-Do Before Full Production)

### 🔴 P0 — Critical (Deploy Blockers)

| # | Item | Status | Owner | Details |
|---|------|--------|-------|---------|
| 1 | **Deploy krushi-infer Cloud Run** | ✅ Deployed (verify rewrite) | DevOps | Private, 4GB/2CPU, asia-south1, internal-only ingress — LIVE per GROK review; verify Secret Manager & end-to-end. See `docs/DEPLOYMENT_PROCEDURE.md` Step 2. |
| 2 | **Deploy krushi-api-node Cloud Run** | ✅ Deployed (verify rewrite) | DevOps | Public, 512MB/1CPU, asia-south1 — LIVE per GROK review; firebase.json `chat` hosting rewrite `/api/** → krushi-api-node (asia-south1)` verified, secret/rewrite still pending verify. See `docs/DEPLOYMENT_PROCEDURE.md` Step 3. |
| 3 | **Create GCP Secrets** | ⏳ Pending | DevOps | `krushi-internal-key` and `krushi-admin-secret` in Secret Manager. |
| 4 | **Add Cloud Run rewrite to firebase.json** | ⏳ Pending | DevOps | Add `/api/** → krushi-api-node` rewrite after Cloud Run is live. |
| 5 | **Set up Firebase App Check** | ⏳ Pending | Frontend | Create reCAPTCHA Enterprise site key in GCP Console, initialize in `public/index.html`. |

### 🟠 P1 — High Priority (Security Completeness)

| # | Item | Status | Details |
|---|------|--------|---------|
| 6 | **Update public/index.html** — Add App Check | ⏳ Pending | Initialize `firebase.appCheck()` with reCAPTCHA Enterprise, send `X-Firebase-AppCheck` header on all `/api/*` requests. |
| 7 | **Update public/index.html** — Firestore sessions | ⏳ Pending | Replace `fetch("/api/sessions")` calls with Firestore SDK: `db.collection('users').doc(uid).collection('chats')`. |
| 8 | **Update public/index.html** — DOMPurify | ⏳ Pending | Add `DOMPurify.sanitize()` on all rendered AI answers before `dangerouslySetInnerHTML` or `whitespace-pre-wrap` rendering. |
| 9 | **Update public/index.html** — Input limits | ⏳ Pending | Add 500-char counter on input, disable Send while loading, debounce 300ms. |
| 10 | **Set GCP budget alerts** | ⏳ Pending | ₹500 monthly budget with 80% and 100% threshold notifications. |

### 🟡 P2 — Medium Priority (Observability & Hardening)

| # | Item | Status | Details |
|---|------|--------|---------|
| 11 | **Cloud Monitoring dashboards** | ⏳ Pending | Create dashboards for: RPS, p95 latency, cache hit ratio, Python instance count, cost/hour. |
| 12 | **Alert policies** | ⏳ Pending | Error rate >5%, RPS >100/min on Node, Python instances >3, cost >80% budget. |
| 13 | **Cloud Armor WAF** | ⏳ Pending | Add Cloud Armor security policy on Node gateway for DDoS protection (optional, adds cost). |
| 14 | **Firebase Auth integration** | ⏳ Pending | Add anonymous auth for UID tracking, upgrade to phone/Google auth for premium tier. |

---

## 2. Completed Items ✅

| # | Item | Status | Date |
|---|------|--------|------|
| 1 | Threat model (8 attacks) | ✅ Done | 27 Jul 2026 |
| 2 | Architecture redesign (two-tier) | ✅ Done | 27 Jul 2026 |
| 3 | Node.js API gateway code | ✅ Done | 27 Jul 2026 |
| 4 | Python hardened server code | ✅ Done | 27 Jul 2026 |
| 5 | Firebase Hosting security headers | ✅ Deployed | 27 Jul 2026 |
| 6 | Remove `CORS: *` | ✅ Deployed | 27 Jul 2026 |
| 7 | Python tests (59/59) | ✅ Passing | 27 Jul 2026 |
| 8 | Node.js tests (46/46) | ✅ Passing | 27 Jul 2026 |
| 9 | Docker configs (both services) | ✅ Done | 27 Jul 2026 |
| 10 | `.gcloudignore` | ✅ Done | 27 Jul 2026 |
| 11 | Documentation | ✅ Done | 27 Jul 2026 |

---

## 3. Next Sprint Plan (v8.2.0)

### Sprint 1 — Cloud Run Deployment (Week 1)
- [ ] Deploy krushi-infer + krushi-api-node to Cloud Run
- [ ] Create secrets in Secret Manager
- [ ] Update firebase.json with Cloud Run rewrite
- [ ] End-to-end testing on staging
- [ ] Production go-live

### Sprint 2 — Frontend Security (Week 2)
- [ ] Integrate Firebase App Check (reCAPTCHA Enterprise)
- [ ] Migrate sessions from `/api/sessions` to Firestore SDK
- [ ] Add DOMPurify for answer rendering
- [ ] Add input length counter and debounce
- [ ] Test on mobile browsers (Chrome, Samsung Internet)

### Sprint 3 — Observability & Monitoring (Week 3)
- [ ] Create Cloud Monitoring dashboards
- [ ] Set up alert policies
- [ ] Set up budget alerts
- [ ] Add cost-per-request logging dashboard
- [ ] Create automated health check cron

### Sprint 4 — Auth & Premium Tier (Week 4)
- [ ] Firebase Auth (anonymous → phone → Google)
- [ ] Premium tier: 100 chats/day, voice input, image upload
- [ ] Free tier: 30 chats/day with upgrade prompt
- [ ] Usage analytics dashboard for founder

---

## 4. Future Roadmap (v9.0)

| Feature | Priority | Description |
|---------|----------|-------------|
| **Cloud Tasks queue** | P2 | Queue heavy requests when Python overloaded |
| **Memorystore Redis** | P2 | Replace in-memory LRU with shared Redis for multi-instance |
| **Cloud Armor WAF** | P2 | Advanced DDoS protection at edge |
| **Voice input (STT)** | P3 | Web Speech API → Marathi transcription |
| **Image upload (Vision)** | P3 | Leaf disease classification via Vision API |
| **Multi-region** | P3 | Failover to us-central1 for global users |
| **CI/CD pipeline** | P2 | GitHub Actions → Cloud Build → Cloud Run |
| **Load testing** | P2 | k6 or Locust load test at 100 RPS |

---

*AI Krushi Mitra • DipTech AI Pune • Founder & CEO Dipak Harane*
