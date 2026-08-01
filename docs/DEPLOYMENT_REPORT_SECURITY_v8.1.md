# 🛡️ AI Krushi Mitra v8 — Production Security Hardening Deployment Report

**Date:** 27 July 2026  
**Author:** DipTech AI Engineering  
**Version:** v8.1.0-security  
**Status:** ✅ Firebase Hosting Deployed | ⏳ Cloud Run Pending  

---

## 1. Executive Summary

The AI Krushi Mitra v8 application has been redesigned from a **monolithic FastAPI** server into a **two-tier production architecture** with zero-trust security. This hardening addresses **8 critical vulnerabilities** identified in a threat model audit, including session data leaks, bill-bombing via DDoS, prompt injection attacks, and CORS abuse.

**Firebase Hosting** has been deployed to production at `https://aikrushimitrav1.web.app` with all security headers live. The backend services (Node.js gateway + Python inference) are code-complete with 105 tests passing.

---

## 2. Changes Deployed to Production

### 2.1 Firebase Hosting (LIVE ✅)

| Change | Before | After |
|--------|--------|-------|
| `Access-Control-Allow-Origin` | `*` (wildcard — any site) | **Removed** (CORS handled by Node gateway) |
| `Content-Security-Policy` | Not set | Full CSP with allowlisted CDNs |
| `Strict-Transport-Security` | Not set | `max-age=31536000; includeSubDomains; preload` |
| `X-Frame-Options` | Not set | `DENY` (clickjack protection) |
| `X-Content-Type-Options` | Not set | `nosniff` (MIME type sniffing prevention) |
| `Referrer-Policy` | Not set | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Not set | `camera=(), microphone=(self), geolocation=()` |
| API rewrites | Firebase Functions Gen2 | Prepared for Cloud Run (temporarily removed until deployed) |

**Verified live headers:**
```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-eval' https://cdn.tailwindcss.com https://unpkg.com https://www.gstatic.com https://www.google.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https:; connect-src 'self' https://api.open-meteo.com https://firestore.googleapis.com https://identitytoolkit.googleapis.com; frame-src https://www.google.com https://www.gstatic.com; frame-ancestors 'none'
Strict-Transport-Security: max-age=31556926; includeSubDomains; preload
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(self), geolocation=()
```

### 2.2 New Files Created (Code-Complete, Pending Cloud Run Deploy)

| File | Size | Purpose |
|------|------|---------|
| `backend-node/index.js` | 36 KB | Node.js API gateway — App Check, rate limit, CORS, validation, cache, proxy |
| `backend-node/package.json` | 601 B | Node dependencies (Express, firebase-admin, helmet, cors, lru-cache, rate-limit) |
| `backend-node/Dockerfile` | 345 B | Node 20 slim container, non-root user, healthcheck |
| `backend-node/test/test_gateway.mjs` | 18 KB | 46 Node.js security tests |
| `factory/server_hardened.py` | ~25 KB | Hardened Python inference — internal only, no public endpoints |
| `tests/test_server_hardened.py` | ~22 KB | 59 Python security tests |
| `.gcloudignore` | ~1.5 KB | Clean Cloud Run deploy rules |

### 2.3 Modified Files

| File | Change |
|------|--------|
| `firebase.json` | Removed `*` CORS, added 7 security headers, prepared Cloud Run rewrite |
| `Dockerfile` | Non-root user, points to `server_hardened.py`, healthcheck without torch |

---

## 3. Security Vulnerabilities Fixed

| # | Vulnerability | Severity | Fix |
|---|--------------|----------|-----|
| 1 | **Session data leak** — `GET /api/sessions` returns ALL users' chats from `/tmp` | 🔴 CRITICAL | Per-UID Firestore isolation, App Check required, endpoint removed from Python |
| 2 | **Bill-bomb DDoS** — `allow_origins=["*"]`, no rate limit, no auth | 🔴 CRITICAL | CORS locked to 2 domains, rate limit (5/min IP, 30/hr), App Check, free tier 30/day |
| 3 | **OOM via long prompt** — `query: str` with no max length | 🔴 CRITICAL | Pydantic `max_length=500`, body limit `10kb` |
| 4 | **Prompt injection** — no input filtering | 🟠 HIGH | 26-pattern blocklist at both Node and Python layers |
| 5 | **SSRF via weather** — city param sent to external geocoding | 🟡 MEDIUM | Hardcoded Maharashtra city lat/lon map, no user-controlled geocoding |
| 6 | **XSS via answer render** — model output rendered without sanitization | 🟠 HIGH | HTML tag stripping on server, CSP headers prevent inline script execution |
| 7 | **eval_bulk abuse** — public endpoint triggers 30× inference | 🔴 CRITICAL | Requires `X-Admin-Secret` header |
| 8 | **CORS + credentials abuse** — `allow_origins=["*"]` + `allow_credentials=True` | 🟠 HIGH | Only `aikrushimitra.web.app` + `krushimitra.in`, `credentials: false` |

---

## 4. Architecture Changes

### Before (Monolithic — Vulnerable)
```
Browser → Firebase Hosting (CORS: *) → Firebase Functions Gen2 → server.py (4GB)
                                                                   ├── /api/chat      (public, no auth, no limit)
                                                                   ├── /api/sessions   (LEAKS ALL USERS)
                                                                   ├── /api/eval_bulk  (public, 30× cost)
                                                                   ├── /api/health     (loads torch on startup!)
                                                                   └── /               (inline React HTML)
```

### After (Two-Tier — Hardened)
```
Browser → Firebase Hosting (CSP, HSTS, X-Frame DENY)
            → Cloud Run: krushi-api-node (512MB, public, max 20)
                ├── App Check verification
                ├── Rate limiting (IP 5/min + 30/hr, UID 20/min, Global 1000/min)
                ├── Input validation + 26-pattern injection filter
                ├── Fast-path cache (identity/greeting/weather = 80% never wake Python)
                ├── Firestore sessions (per-UID isolation)
                └── Proxy → Cloud Run: krushi-infer (4GB, PRIVATE, internal only, max 5)
                              ├── /health    → instant {"ok":true} — NO torch
                              ├── /ready     → loads model, returns status
                              ├── /infer     → X-Internal-Key required
                              └── /eval_bulk → X-Admin-Secret required
```

---

## 5. Test Results

### Python Tests — 59/59 PASSED ✅
| Test Class | Tests | Coverage |
|-----------|-------|----------|
| TestHealthEndpoints | 5 | `/health`, `/`, `/_ah/health`, `/_stcore/health`, no-auth |
| TestDocsHidden | 3 | `/docs`, `/redoc`, `/openapi.json` → 404 |
| TestInternalKeyAuth | 3 | No key→403, wrong key→403, correct key→accepted |
| TestInputValidation | 6 | Empty, missing, >500 chars, HTML strip, max_tokens |
| TestPromptInjectionFilter | 13 | 12 payloads blocked + normal queries pass |
| TestAdminProtection | 3 | Both keys required for `/eval_bulk` |
| TestRemovedEndpoints | 4 | Sessions leak gone, public chat gone, no HTML |
| TestCatchAll | 3 | Random paths → 404 |
| TestIntentClassifier | 7 | All 6 intents + weather+dose edge case |
| TestCropStageExtraction | 4 | Cotton, soybean, flowering, no-crop |
| TestTTLCache | 4 | Set/get, miss, eviction, TTL expiry |
| TestDoseExtraction | 4 | ml/L, %, NPK ratio, no-dose |

### Node.js Tests — 46/46 PASSED ✅
| Test Suite | Tests | Coverage |
|-----------|-------|----------|
| Input Validation | 10 | Null, non-string, empty, whitespace, length, HTML strip |
| Prompt Injection Filter | 16 | 14 blocked + XSS neutralization + safe query pass |
| Intent Classifier | 7 | All intents + weather+dose edge case |
| City Extraction | 4 | Pune, Mumbai, Nagpur, default fallback |
| CORS Origin Validation | 3 | Production origins, wildcard blocked, random blocked |
| Free Tier Enforcement | 3 | First request OK, 30-limit block, UID isolation |
| Security Constants | 3 | Max length, blocklist size, critical patterns |

---

## 6. Cost Estimate (Pay-As-You-Go)

| Component | Specs | Monthly Cost |
|-----------|-------|-------------|
| Node.js gateway | 512MB, 1 CPU, max 20, 80% fast-path | ~$2-3 |
| Python inference | 4GB, 2 CPU, max 5, 20% slow-path | ~$8-12 |
| Firestore | Free tier (50K reads/day, 20K writes/day) | $0 |
| Firebase Hosting | Static CDN | $0 |
| **Total (10K req/day)** | | **~$10-15/month** |

---

*AI Krushi Mitra • DipTech AI Pune • Founder & CEO Dipak Harane*
