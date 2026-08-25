# Local Mode — Run & Test Guide (Phases A–D verification pack)

Verified end-to-end on 2026-08-25 against the running local stack. Every command
below was executed live; expected outputs are the actual observed ones.

---

## 1 · Start the stack (3 terminals or the one-liners below)

```powershell
# Terminal 1 — FastAPI backend (:8000)
venv\Scripts\python -m uvicorn products.farmer.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Node gateway (:3000)  (dev: auth optional, local-review allowed)
$env:PYTHON_BACKEND_URL="http://127.0.0.1:8000"; node deploy\gateway\index.js

# Terminal 3 — Web dev server (:5174)  (local-review user, proxy -> :3000)
$env:VITE_LOCAL_REVIEW="true"; cd products\chat\web; npm run dev
```

Open **http://127.0.0.1:5174** — you land as **Local Reviewer** (no Google login).

> Requires `products/chat/web/.env.development.local`:
> `VITE_LOCAL_REVIEW=true` + `VITE_API_PROXY_TARGET=http://127.0.0.1:3000`
> (git-ignored; highest Vite precedence — the committed `.env.development`
> points the proxy at production hosting and will silently break local /api).

Health: `GET http://127.0.0.1:8000/api/health` → `{"status":"Online",...}`
Stop stack: PIDs in `artifacts/local-run/pids.txt`.

---

## 2 · API test data — per-fix matrix (curl / PowerShell-safe via python)

> **Encoding rule:** send Marathi bodies only from python/Node (UTF-8). PowerShell
> `Invoke-WebRequest -Body 'मराठी'` mangles to ANSI — use the python snippets.

### A1 · Pest-outbreak honesty (no fabricated CRITICAL)
```python
# python - <<'PY'
import json,urllib.request
def post(path, obj, timeout=60):
    req=urllib.request.Request("http://127.0.0.1:8000"+path,
        data=json.dumps(obj).encode(), headers={"Content-Type":"application/json"}, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
print(post("/api/predict/pest-risk", {"crop":"Pomegranate"}))   # if routed w/o weather
```
Direct unit contract (already test-locked): `calculate_outbreak_risk(crop, None, None, None)`
→ `{"available": false, "assessed_risks": [], environmental_conditions: {temperature_c: null, ...}}`.
**Fail signal:** any `risk_percentage` with `available != true`.

### A3 · Market labeling + unmatched crop
```
GET /api/live/market?crop=Cotton
→ {"mode":"local_kb_snapshot","source":"local open-market snapshot (Agmarknet-style)",
   "as_of_label":"2026-07-18","records":[...]}
GET /api/live/market?crop=ZzzNotACrop
→ {"mode":"not_found","records":[],"note":"No price rows matched crop='ZzzNotACrop' ..."}
```
**Fail signal:** bare list, or rows of OTHER crops for an unknown crop.

### A/H2 · Weather tool — unknown district never becomes Pune
```
POST /api/tools/open_meteo_weather  {"location":"MarsDistrict"}
→ data.location_resolved=false, temperature_c=null, provider="Local weather fallback..."
```

### A/H5 · UI live survives weather outage (was guaranteed 500)
```
GET /api/ui/live?location=Mumbai
→ 200, mode="degraded", weather.series=[], weather.temp=null
```

### A1 · Soil OCR English alias
```
POST /api/soil/ocr   (form) raw_ocr_text="pH: 7.2, Nitrogen: 180 kg/ha, Phosphorus: 22, Potassium: 280"
→ evaluations.nitrogen_status = "Low / कमी"   AND   nitrogen_status_en = "Deficient"
```

### A6 · Vision endpoint (threadpool) — keyword diagnosis without photo
```
POST /api/vision/diagnose  (form) crop_hint=Grapes, query=भुरी
→ {"provenance":"keyword_heuristic","disease_id":"d_grapes_powdery_mildew_bhuri_",...}
```

### End-to-end disease pipeline (full RAG + KB, ~12 s first hit)
```python
post("/api/query", {"query":"डाळिंबावरील तेल्या रोग नियंत्रण","language":"mr","farm_id":"FARM_101"}, 280)
→ kind=crop_disease, crop=Pomegranate,
  agent_outputs.disease.disease_id="d2", disease_identified_mr="तेल्या रोग",
  answer contains "तेल्या" + "तज्ञ कृषी शिफारशी" block with symptoms + organic control
```
More Marathi queries that must hit specific KB ids:
| Query | Expected disease_id |
|---|---|
| द्राक्षावरील भुरी रोग उपाय | d_grapes_powdery_mildew_bhuri_ |
| मिरचीवरील विषाणू रोग लक्षणे व उपाय | d21 (Leaf Curl) |
| कपाशीवरील गुलाबी बोंड अळी | d1 (Pink Bollworm) |

### C1 · Gateway auth (S1) — on :3000
```
POST /api/chat  Authorization: Bearer garbage        → 401 {"error":"invalid_token"}
POST /api/chat  Authorization: Bearer local-review   → 200 (dev-only principal)
POST /api/chat  (no header)                          → 200 (dev)  [401 if GATEWAY_REQUIRE_AUTH=true]
```
### C1 · Per-user cache (S3): same query, different uid ⇒ different cache entry
(unit-locked in `deploy/gateway/test/gateway.test.js`, 6/6).

### D-side quick API probes
- `/api/live/iot` & `/api/live/satellite` → contain `"simulated": true` + note (H4).
- Unknown farm: `POST /api/query` with `"farm_id":"FARM_NOPE_1"` → response flags
  `demo_farm_used: true` (P4).

---

## 3 · UI test data (http://127.0.0.1:5174)

**B1 — photo & error survival:** attach a leaf photo → send → reload page.
Photo preview + Retry (on induced failure) must persist. Persisted `role:"error"`
messages must render as ⚠️ error cards, never as your own words.

**B3 — race guard:** send a query, immediately switch session mid-flight → the
late answer must land in the ORIGINAL session, not the new one.

**D1 — a11y:** gear icon → Settings: Tab cycles inside dialog only; Escape
returns focus to gear; toggles announce as switch on/off.

**D2 — Hindi labels:** switch header language to हिंदी → answer header chip
reads Hindi (e.g. "फ़सल स्वास्थ्य"), not Marathi.

**D3 — long chat:** paste in console to seed 120 messages, reload:
```js
const m=[];for(let i=0;i<60;i++){m.push({id:'u'+i,role:'user',content:'प्रश्न '+i});m.push({id:'a'+i,role:'assistant',content:'उत्तर '+i})}
const s={id:'sess_big01',title:'Big',updatedAt:Date.now(),messages:m};
localStorage.setItem('krushi_sessions_u_local-review-user',JSON.stringify({[s.id]:s}));
localStorage.setItem('krushi_cur_local-review-user',s.id); location.reload();
```
Only ~15 rows mount (DevTools elements count), scroll stays smooth.

**D4 — offline:** DevTools → Network → Offline → banner
"तुम्ही ऑफलाइन आहात — मसुदा जतन झाला आहे…" appears; answers blocked, draft safe.

**Automated:** `node scripts/ui-selftest.ts` (16 checks + screenshots →
`artifacts/ui-phase-b2/`) and `node scripts/live-chat-check.ts` (live E2E vs
this stack, screenshots → `artifacts/local-run/`).

---

## 4 · Screenshot evidence index
| File | Shows |
|---|---|
| artifacts/local-run/live-03-answer.png | Live E2E answer card + follow-up chips |
| artifacts/local-run/live-01/02.png | Overview & thinking states |
| artifacts/ui-phase-b2/mobile-*.png | Mobile overview/sidebar/settings/long-chat/offline |

## 5 · Known local-only behaviors (not bugs)
- Gateway without Firebase creds: any *real-looking* bearer → 401
  `admin_sdk_unavailable`-class detail; `local-review` principal is the dev path.
- `/api/chat` (alias) = fast neural path (brand/weather/agri router, ~8 s CPU);
  full disease-RAG pipeline lives at `/api/query` (~12 s first hit, then warm).
- `outbreak_risk_analysis` is computed honestly at the model layer but the
  planner's legacy response does not surface it (pre-existing shape).
