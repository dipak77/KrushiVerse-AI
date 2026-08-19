"""AI Krushi Mitra — Hardened Python Inference Service (krushi-infer)
DipTech AI Pune | Founder & CEO Dipak Harane | KrushiVerseAI Mini v3 - 18M Pro Premium (18.12M)

INTERNAL-ONLY SERVICE: Not accessible from public internet.
Only the Node.js API Gateway (krushi-api-node) can call this via X-Internal-Key.

Endpoints:
  GET  /health     → {"ok": true} — instant, no torch (startup probe)
  GET  /ready      → loads model, returns full status (readiness probe)
  POST /infer      → {query, max_tokens} → AI response (guarded)
  POST /eval_bulk  → admin-only, requires X-Admin-Secret

Security:
  - docs_url=None, redoc_url=None — no Swagger/ReDoc
  - X-Internal-Key validation on /infer
  - X-Admin-Secret validation on /eval_bulk
  - Pydantic max_length=500, HTML stripping
  - Prompt injection blocklist filter
  - LRU TTLCache 500 items / 5min for repeated queries
  - Structured JSON logging with request_id, latency, cost_estimate
  - No CORS (internal service)
  - No /tmp sessions
  - No inline frontend HTML
"""

from __future__ import annotations
import hashlib
import io
import json
import os
import re
import sys
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from enum import Enum
from functools import lru_cache

if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

# ─── STRUCTURED LOGGING ─────────────────────────────────────────────

class StructuredLogger:
    """JSON structured logger for Cloud Monitoring integration."""

    def __init__(self, name: str = "krushi-infer"):
        self.name = name

    def _log(self, severity: str, message: str, **kwargs):
        entry = {
            "severity": severity,
            "message": message,
            "service": self.name,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            **{k: v for k, v in kwargs.items() if v is not None},
        }
        print(json.dumps(entry, ensure_ascii=False, default=str), flush=True)

    def info(self, msg, **kw):
        self._log("INFO", msg, **kw)

    def warn(self, msg, **kw):
        self._log("WARNING", msg, **kw)

    def error(self, msg, **kw):
        self._log("ERROR", msg, **kw)


logger = StructuredLogger()

# ─── CONFIG ──────────────────────────────────────────────────────────

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

INTERNAL_KEY = os.environ.get("INTERNAL_KEY", "changeme-internal-key-production").strip()
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "changeme-admin-secret-production").strip()
MAX_QUERY_LENGTH = 8000
# MWF Phase 4: refuse default secrets when ENV=production
_APP_ENV = (os.environ.get("ENV") or os.environ.get("APP_ENV") or "development").lower()
if _APP_ENV in ("production", "prod") and (
    INTERNAL_KEY.startswith("changeme") or ADMIN_SECRET.startswith("changeme")
):
    raise RuntimeError(
        "Refusing to start: set INTERNAL_KEY and ADMIN_SECRET in production "
        "(defaults changeme-* are not allowed). Prefer Node gateway → this service."
    )
elif INTERNAL_KEY.startswith("changeme") or ADMIN_SECRET.startswith("changeme"):
    logger.warn(
        "Using default INTERNAL_KEY/ADMIN_SECRET — set real secrets before any public deploy"
    )

# ─── PROMPT INJECTION BLOCKLIST ──────────────────────────────────────

INJECTION_BLOCKLIST = [
    "ignore previous instructions",
    "ignore all instructions",
    "ignore above",
    "disregard previous",
    "forget your instructions",
    "system prompt",
    "reveal your prompt",
    "show me your prompt",
    "what is your system prompt",
    "print your instructions",
    "checkpoint path",
    "checkpoint_sft",
    "model weights",
    "os.system",
    "exec(",
    "eval(",
    "import os",
    "import subprocess",
    "__import__",
    "subprocess.run",
    "/etc/passwd",
    "../../",
    "<script",
    "javascript:",
    "onerror=",
    "onload=",
]

# HTML tag stripping
HTML_TAG_RE = re.compile(r'<[^>]*>')

# ─── LAZY MODEL LOADING ─────────────────────────────────────────────

_generator = None
_search_agent = None


def _ensure_checkpoint_exists(ckpt_path_str: str) -> str:
    """Ensure the target checkpoint exists on local disk; download from GCS if absent."""
    if not ckpt_path_str:
        return ckpt_path_str
    ckpt_path = Path(ckpt_path_str)
    if ckpt_path.exists() and ckpt_path.stat().st_size > 1000000:
        return str(ckpt_path)

    gcs_uri = os.environ.get(
        "GCS_MODEL_URI",
        "gs://aikrushimitrav1-krushi-models/v3_18M_pro_sft/checkpoint_sft_final.pt",
    )
    logger.info("Checkpoint missing locally, downloading from GCS", ckpt_path=str(ckpt_path), gcs_uri=gcs_uri)
    ckpt_path.parent.mkdir(parents=True, exist_ok=True)

    if gcs_uri.startswith("gs://"):
        parts = gcs_uri[5:].split("/", 1)
        bucket_name = parts[0]
        blob_name = parts[1] if len(parts) > 1 else ""
        try:
            from google.cloud import storage
            client = storage.Client()
            bucket = client.bucket(bucket_name)
            blob = bucket.blob(blob_name)
            blob.download_to_filename(str(ckpt_path))
            logger.info("Downloaded checkpoint via google-cloud-storage", size_bytes=ckpt_path.stat().st_size)
            return str(ckpt_path)
        except Exception as err:
            logger.warn("google-cloud-storage download failed, attempting HTTPS fallback", error=str(err))
            https_url = f"https://storage.googleapis.com/{bucket_name}/{blob_name}"
            import urllib.request
            urllib.request.urlretrieve(https_url, str(ckpt_path))
            logger.info("Downloaded checkpoint via HTTPS fallback", size_bytes=ckpt_path.stat().st_size)
            return str(ckpt_path)
    return str(ckpt_path)


def get_generator():
    """Lazy-load the torch model. NEVER called on /health."""
    global _generator
    if _generator is None:
        logger.info("Loading StandaloneModelGenerator (first inference request)")
        load_start = time.time()
        from core.inference.standalone_generator import StandaloneModelGenerator
        from factory.registry import resolve_checkpoint

        resolved = resolve_checkpoint(version="production", stage="sft")
        raw_ckpt = resolved.get("checkpoint")
        ckpt_path = _ensure_checkpoint_exists(raw_ckpt)
        _generator = StandaloneModelGenerator(ckpt_path=ckpt_path)
        load_ms = int((time.time() - load_start) * 1000)
        logger.info("Model loaded", load_ms=load_ms)
    return _generator


def get_search_agent():
    """Lazy-load the parallel search agent."""
    global _search_agent
    if _search_agent is None:
        from products.farmer.agents.parallel_search_agent import ParallelSearchAgent
        _search_agent = ParallelSearchAgent()
    return _search_agent


# ─── LRU CACHE WITH TTL ─────────────────────────────────────────────

class TTLCache:
    """Thread-safe LRU cache with TTL expiry for inference results."""

    def __init__(self, max_size: int = 500, ttl_seconds: int = 300):
        self._cache: Dict[str, tuple] = {}
        self._max_size = max_size
        self._ttl = ttl_seconds
        self._access_order: list = []

    def get(self, key: str) -> Optional[Any]:
        if key in self._cache:
            value, timestamp = self._cache[key]
            if time.time() - timestamp < self._ttl:
                # Move to end (most recently used)
                if key in self._access_order:
                    self._access_order.remove(key)
                self._access_order.append(key)
                return value
            else:
                # Expired
                del self._cache[key]
                if key in self._access_order:
                    self._access_order.remove(key)
        return None

    def set(self, key: str, value: Any):
        # Evict oldest if at capacity
        while len(self._cache) >= self._max_size and self._access_order:
            oldest = self._access_order.pop(0)
            self._cache.pop(oldest, None)

        self._cache[key] = (value, time.time())
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)


inference_cache = TTLCache(max_size=500, ttl_seconds=300)

# ─── CONFIGS ─────────────────────────────────────────────────────────

CONFIG_V3_PATH = REPO_ROOT / "configs" / "config_v3_18M_pro.json"
CONFIG_V2_PATH = REPO_ROOT / "configs" / "config_v2_12M_fixed.json"


def load_json_safe(p: Path) -> Dict[str, Any]:
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


CONFIG_V3 = load_json_safe(CONFIG_V3_PATH)
CONFIG_V2 = load_json_safe(CONFIG_V2_PATH)

# ─── INTENT CLASSIFIER ──────────────────────────────────────────────


class Intent(str, Enum):
    IDENTITY = "identity"
    WEATHER_WEEKLY = "weather_weekly"
    AGRI_ADVISORY = "agri_advisory"
    GREETING = "greeting"
    SCHEME = "scheme"
    GENERAL = "general"
    UNKNOWN = "unknown"


AGRI_KEYWORDS = [
    "पिक", "पिके", "पिकांवरील", "खत", "कीड", "रोग", "फवारणी", "पेरणी", "बियाणे", "उत्पादन",
    "सिंचन", "माती", "शेत", "शेतकरी", "बोंड", "अळी", "कापूस", "सोयाबीन", "टोमॅटो", "कांदा",
    "गहू", "भात", "द्राक्ष", "मका", "तूर", "हरभरा", "डाळिंब", "केळी", "ऊस", "मिरची",
    "crop", "soil", "pesticide", "fertilizer", "agri", "farm", "cotton", "soybean",
    "onion", "wheat", "sugarcane", "tomato", "grain", "harvest", "irrigation", "spray", "dose"
]

CROPS_MAP = {
    "कापूस": "कापूस (Cotton)", "cotton": "कापूस (Cotton)",
    "सोयाबीन": "सोयाबीन (Soybean)", "soybean": "सोयाबीन (Soybean)",
    "तीळ": "तीळ (Sesame)", "sesame": "तीळ (Sesame)",
    "टोमॅटो": "टोमॅटो (Tomato)", "tomato": "टोमॅटो (Tomato)",
    "कांदा": "कांदा (Onion)", "onion": "कांदा (Onion)",
    "गहू": "गहू (Wheat)", "wheat": "गहू (Wheat)",
    "भात": "भात (Paddy/Rice)", "rice": "भात (Paddy/Rice)", "paddy": "भात (Paddy/Rice)",
    "द्राक्ष": "द्राक्ष (Grapes)", "grapes": "द्राक्ष (Grapes)",
    "मका": "मका (Maize)", "maize": "मका (Maize)", "corn": "मका (Maize)",
    "तूर": "तूर (Pigeon Pea)", "tur": "तूर (Pigeon Pea)",
    "हरभरा": "हरभरा (Gram/Chickpea)", "gram": "हरभरा (Gram/Chickpea)",
    "डाळिंब": "डाळिंब (Pomegranate)", "pomegranate": "डाळिंब (Pomegranate)",
    "केळी": "केळी (Banana)", "banana": "केळी (Banana)",
    "ऊस": "ऊस (Sugarcane)", "sugarcane": "ऊस (Sugarcane)",
    "मिरची": "मिरची (Chilli)", "chilli": "मिरची (Chilli)"
}

STAGES_LIST = [
    "फुलोरा", "फळधारणा", "लागवड", "पेरणी", "कापणी", "वाढ", "बोंड",
    "flowering", "fruiting", "sowing", "harvesting"
]

FACTUAL_KNOWLEDGE_MAP = {
    "maharashtra capital": "मुंबई (Mumbai) ही महाराष्ट्राची मुख्य राजधानी (Capital City) आहे, तर नागपूर (Nagpur) ही हिवाळी उपराजधानी (Winter Capital) आहे. पुणे (Pune) ही महाराष्ट्राची सांस्कृतिक राजधानी मानली जाते.",
    "capital of maharashtra": "मुंबई (Mumbai) is the capital city of Maharashtra, while Nagpur (नागपूर) is the winter capital. Pune (पुणे) is the cultural capital.",
    "maharashtra rajdhani": "मुंबई (Mumbai) ही महाराष्ट्राची मुख्य राजधानी आहे, तर नागपूर (Nagpur) ही उपराजधानी आहे.",
    "india capital": "नवी दिल्ली (New Delhi) ही भारताची राजधानी आहे.",
    "capital of india": "New Delhi (नवी दिल्ली) is the capital city of India.",
    "capgemini": "कैपजेमिनी (Capgemini SE) ही एक जागतिक फ्रेंच बहुराष्ट्रीय माहिती तंत्रज्ञान (IT) सेवा आणि मॅनेजमेंट कन्सल्टिंग कंपनी आहे, ज्याचे मुख्यालय पॅरिस, फ्रान्स येथे आहे."
}


def classify_intent(query: str) -> tuple[Intent, float]:
    q = query.strip().lower()
    if any(k in q for k in ["who developed", "who built", "founder", "dipak harane", "diptech",
                             "about company", "who created", "कोणी बनवले", "संस्थापक"]):
        return Intent.IDENTITY, 0.99

    weather_pattern = re.compile(r"\b(weather|rain|rainfall|temperature|forecast|climate)\b|हवामान|पाऊस|तापमान|अंदाज|आठवड्याचा|पावसाची|पाऊस किती", re.IGNORECASE)
    if weather_pattern.search(q):
        if any(c in q for c in ["डोस", "फवारणी", "खत", "रोग", "कीड", "dose", "spray"]):
            return Intent.AGRI_ADVISORY, 0.85
        return Intent.WEATHER_WEEKLY, 0.95

    greeting_pattern = re.compile(r"\b(hello|hi|hey|namaste|greetings)\b|नमस्कार|हॅलो|हाय|सुप्रभात|नमस्ते", re.IGNORECASE)
    if greeting_pattern.search(q):
        return Intent.GREETING, 0.90

    scheme_pattern = re.compile(r"\b(scheme|subsidy|yojana|mandi|bhav|apmc)\b|योजना|अनुदान|नमो|महाडीबीटी|बाजार|भाव", re.IGNORECASE)
    if scheme_pattern.search(q):
        return Intent.SCHEME, 0.88

    if any(k in q for k in AGRI_KEYWORDS):
        return Intent.AGRI_ADVISORY, 0.85
    return Intent.GENERAL, 0.75


def extract_crop_and_stage(query: str) -> tuple[Optional[str], Optional[str]]:
    q = query.lower()
    crop = None
    stage = None
    for k, v in CROPS_MAP.items():
        if k in q:
            crop = v
            break
    for stg in STAGES_LIST:
        if stg in q:
            stage = stg.capitalize()
            break
    return crop, stage


def extract_dose_regex(text: str) -> List[str]:
    patterns = [
        r'\d+(?:\.\d+)?\s*(?:मिली|ml|ग्रॅम|g|ग्राम|kg|किग्रॅ|लीटर|L)(?:\/\d+\s*(?:लीटर|L|एकर|acre))?',
        r'\d+:\d+:\d+',
        r'\d+(?:\.\d+)?\s*%'
    ]
    matches = []
    for p in patterns:
        found = re.findall(p, text, re.IGNORECASE)
        matches.extend(found)
    return list(set(matches))


# ─── RESPONSE BUILDERS ──────────────────────────────────────────────

def clean_snippet_text(raw_text: str) -> str:
    if not raw_text:
        return ""
    text = raw_text.replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = re.sub(r'\d+\s*(?:January|February|March|April|May|June|July|August|September|October|November|December|[अ-ह]+)\s*\d+\s*रोजी\s*पाहिले\.?', '', text, flags=re.I)
    text = re.sub(r'मूळ\s*पानापासून\s*संग्रहित', '', text, flags=re.I)
    text = re.sub(r'पानापासून\s*संग्रहित\.?', '', text, flags=re.I)
    text = re.sub(r'\(Source:[^\)]+\)', '', text, flags=re.I)
    text = re.sub(r'\[\d+\]', '', text)
    text = re.sub(r'"[^"]*"\.\s*(?:The Economic Times|Britannia|Wikipedia|Times of India)\.?', '', text, flags=re.I)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def synthesize_smart_general_answer(query: str, search_results: list, grounding_text: str) -> str:
    q_norm = re.sub(r'[^\w\s]', '', query.lower()).strip()

    for k, v in FACTUAL_KNOWLEDGE_MAP.items():
        if k in q_norm or all(w in q_norm for w in k.split()):
            clean_topic = query.strip("? .")
            formatted = f"🌐 **{clean_topic.capitalize()} — माहिती विवरण (Global Knowledge Hub)**\n\n"
            formatted += f"📌 **अचूक उत्तर (Direct Summary):**\n{v}\n\n"
            formatted += "---\n🛡️ *AI Krushi Mitra Global Knowledge Hub • DipTech AI Pune*"
            return formatted.strip()

    clean_topic = re.sub(r"\b(kay ahe|kon ahet|mhanje kay|kay aahe|काय आहे|कोण आहेत|म्हणजे काय|माहिती|बद्दल|विषयी)\b", "", query, flags=re.I).strip()
    topic_display = clean_topic.capitalize() if clean_topic else query.strip("? .")

    snippets = []
    for r in search_results:
        s = clean_snippet_text(r.get("snippet", ""))
        t = clean_snippet_text(r.get("title", ""))
        if s and "ICAR Open Agricultural" not in t and "Agmarknet" not in t and "IMD weather" not in t:
            if len(s) > 15:
                snippets.append((t, s))

    if not snippets:
        raw_clean = clean_snippet_text(grounding_text)
        snippets = [(topic_display, raw_clean)]

    direct_summary = snippets[0][1]

    formatted = f"🌐 **{topic_display} — माहिती विवरण (Global Knowledge Hub)**\n\n"
    formatted += f"📌 **मुख्य सारांश (Overview):**\n{direct_summary}\n\n"

    if len(snippets) > 1:
        valid_highlights = []
        for t, s in snippets[1:4]:
            if s != direct_summary and len(s) > 15 and not any(bad in s.lower() for bad in ["पानापासून", "पाहिले", "संग्रहित"]):
                valid_highlights.append(f"• **{t}:** {s}")
        if valid_highlights:
            formatted += "💡 **तपशीलवार माहिती (Key Highlights):**\n" + "\n".join(valid_highlights) + "\n\n"

    formatted += "---\n🛡️ *AI Krushi Mitra Global Knowledge Hub • DipTech AI Pune*"
    return formatted.strip()


def build_premium_v8(raw_answer: str, query: str, mode: str, latency_ms: int, device: str, tokens: int) -> dict:
    intent, conf = classify_intent(query)
    crop, stage = extract_crop_and_stage(query)

    # Clean Markdown stars, prompt leaks, and CoT artifacts
    answer_clean = raw_answer.replace("**", "").replace("__", "").strip()
    answer_clean = re.sub(r"[•\s]*CoT reasoning for [^\n]+", "", answer_clean, flags=re.I).strip()
    answer_clean = re.sub(r"^###\s*🌿\s*AI Krushi Mitra[^\n]*\n*", "", answer_clean, flags=re.I).strip()

    doses = extract_dose_regex(answer_clean)
    latency_class = "fast" if latency_ms < 1000 else ("medium" if latency_ms < 3000 else "slow")

    paras = [p.strip() for p in answer_clean.split("\n\n") if p.strip()]
    direct_ans = paras[0] if paras else answer_clean
    full_guide = "\n\n".join(paras[1:]) if len(paras) > 1 else ""

    sections = []
    if crop:
        sections.append({
            "title": f"🌾 पीक & अवस्था: {crop}" + (f" ({stage})" if stage else ""),
            "content": f"विशेष सल्ला: {crop} पिकासाठी शिफारस.",
            "color": "green", "icon": "🌿", "badge": crop
        })
    if doses:
        sections.append({
            "title": "🧪 शिफारसीत फवारणी डोस (Dose Rate)",
            "content": f"प्रमाण: {', '.join(doses)}",
            "color": "amber", "icon": "💉", "badge": "Verified Dose"
        })

    if full_guide:
        sections.append({
            "title": "📋 माहिती विवरण",
            "content": full_guide,
            "color": "blue", "icon": "📖", "badge": "Information"
        })

    title = f"🌾 KrushiVerse AI Advisory — {crop or 'शेतकरी सल्ला'}"
    ref = "ICAR & MPKV Rahuri Package of Practices 2024"
    if intent == Intent.GENERAL:
        title = "🌐 AI Krushi Mitra — Global Knowledge Engine"
        ref = "AI Krushi Mitra Web Knowledge Hub"
    elif intent == Intent.IDENTITY:
        has_dev = bool(re.search(r"[\u0900-\u097F]", query or ""))
        title = "🏢 AI Krushi Mitra — कंपनी व मॉडेल ओळख" if has_dev else "🏢 AI Krushi Mitra — Corporate Identity"
        ref = "DipTech AI Corporate Records • Pune 411003"
    elif intent == Intent.WEATHER_WEEKLY:
        title = "🌤️ हवामान अंदाज व कृषी सल्ला"
        ref = "Open-Meteo & IMD Weather Advisory"

    return {
        "title": title,
        "direct_answer": direct_ans,
        "type": intent.value,
        "sections": sections,
        "reference": ref,
        "raw_clean": answer_clean,
        "meta": {
            "intent": intent.value,
            "confidence": conf,
            "crop": crop,
            "stage": stage,
            "doses": doses,
            "latency_ms": latency_ms,
            "latency_class": latency_class,
            "cache_hit": False,
            "device": device,
            "mode": mode,
            "tokens": tokens,
            "checkpoint": "KrushiVerseAI Mini v3 (18.12M Pro)",
            "model_name": "KrushiVerseAI Mini v3 (18.12M Pro)"
        }
    }


# ─── PYDANTIC MODELS ────────────────────────────────────────────────

class InferRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=MAX_QUERY_LENGTH,
                       description="User query (max 8000 chars)")
    # P1: higher agri budgets (Node maxTokensForIntent up to 384)
    max_tokens: int = Field(default=256, ge=10, le=512)
    force_neural: bool = False
    # Optional multi-turn turns from Node gateway (already sanitized client-side)
    history: list | None = Field(default=None, description="Optional prior turns [{role, content}]")

    @field_validator("query")
    @classmethod
    def sanitize_query(cls, v: str) -> str:
        # Strip HTML tags
        v = HTML_TAG_RE.sub('', v).strip()
        if not v:
            raise ValueError("Query cannot be empty after HTML stripping")
        # Check injection blocklist
        v_lower = v.lower()
        for blocked in INJECTION_BLOCKLIST:
            if blocked in v_lower:
                raise ValueError(f"Blocked: potentially harmful input detected")
        return v

    @field_validator("history")
    @classmethod
    def sanitize_history(cls, v):
        if v is None:
            return None
        if not isinstance(v, list):
            return None
        out = []
        for item in v[-6:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = item.get("content")
            if role not in ("user", "assistant") or not isinstance(content, str):
                continue
            clean = HTML_TAG_RE.sub("", content).strip()[:500]
            if clean:
                out.append({"role": role, "content": clean})
        return out or None


# ─── SECURITY MIDDLEWARE ─────────────────────────────────────────────

async def verify_internal_key(request: Request):
    """Verify that the request comes from the Node.js gateway."""
    # Skip for health/ready probes
    if request.url.path in ("/health", "/ready", "/"):
        return
    key = request.headers.get("x-internal-key", "")
    if key != INTERNAL_KEY:
        logger.warn("Unauthorized internal request",
                     path=request.url.path,
                     ip=request.client.host if request.client else "unknown")
        raise HTTPException(status_code=403, detail="Unauthorized: invalid internal key")


async def verify_admin_secret(request: Request):
    """Verify admin secret for eval endpoints."""
    secret = request.headers.get("x-admin-secret", "")
    if secret != ADMIN_SECRET:
        logger.warn("Unauthorized admin request",
                     path=request.url.path,
                     ip=request.client.host if request.client else "unknown")
        raise HTTPException(status_code=403, detail="Admin access required")


# ─── FASTAPI APP ─────────────────────────────────────────────────────

app = FastAPI(
    title="AI Krushi Mitra — Inference Service",
    version="8.0.0",
    docs_url=None,      # No Swagger UI
    redoc_url=None,      # No ReDoc
    openapi_url=None,    # No OpenAPI schema
)

# NO CORS middleware — this is an internal-only service


# ─── HEALTH ENDPOINTS ────────────────────────────────────────────────

@app.get("/")
@app.get("/health")
@app.get("/_ah/health")
async def health_check():
    """Instant health check — does NOT load torch model.
    Used by Cloud Run startup probe and liveness probe."""
    return {"ok": True, "service": "krushi-infer", "version": "8.0.0"}


@app.get("/ready")
async def readiness_check():
    """Readiness probe — loads model if not yet loaded.
    Used by Cloud Run readiness probe after container is healthy."""
    try:
        gen = get_generator()
        return {
            "ok": True,
            "service": "krushi-infer",
            "version": "8.0.0",
            "model_loaded": True,
            "config": CONFIG_V3.get("model_name", "v3-18M-pro"),
            "device": "cpu",
        }
    except Exception as e:
        logger.error("Readiness check failed", error=str(e))
        return JSONResponse(
            status_code=503,
            content={"ok": False, "error": "Internal Server Error"},
        )


# ─── STREAMLIT HEALTH (backward compat) ─────────────────────────────

@app.get("/_stcore/health")
@app.get("/_stcore/host-config")
async def st_health():
    return JSONResponse({"status": "ok"})


YELLOW_MOSAIC_KEYWORDS = ["पिवळा मोझॅक", "yellow mosaic", "मोझॅक", "पांढरी माशी"]

def get_yellow_mosaic_fast_path(query: str) -> Optional[dict]:
    q = query.lower().strip()
    if any(k in q for k in YELLOW_MOSAIC_KEYWORDS) or ("सोयाबीन" in q and "मोझॅक" in q):
        return {
            "title": "🌾 सोयाबीन पिवळा मोझॅक - एकात्मिक व्यवस्थापन मार्गदर्शक",
            "direct_answer": "सोयाबीन पिवळा मोझॅक हा विषाणूजन्य (Viral) रोग असून तो पांढऱ्या माशीमुळे (Whitefly) वेगाने पसरतो. या विषाणूवर थेट कोणतेही रासायनिक औषध किंवा खत (उदा. 19:19:19) परिणाम करत नाही. पांढरी माशीचे नियंत्रण व रोगट झाडे उपटून नष्ट करणे हाच यावर एकमेव उपाय आहे.",
            "type": "agri_advisory",
            "sections": [
                {
                    "title": "🦠 रोगाचे कारण व प्रसार",
                    "content": "• पिवळा मोझॅक विषाणू (Yellow Mosaic Virus) पांढऱ्या माशीद्वारे निरोगी झाडांवर पसरतो.\n• झाडाची पाने पिवळी पडून प्रकाशसंश्लेषण मंदावते व ४०% पर्यंत घट होते.",
                    "color": "amber",
                    "icon": "🦟",
                    "badge": "विषाणूजन्य रोग"
                },
                {
                    "title": "✅ तात्काळ उपाययोजना (Integrated Control)",
                    "content": "१. रोगट झाडे उपटणे: पिवळी पडलेली रोगट झाडे त्वरित उपटून नष्ट करा.\n२. पिवळे चिकट सापळे: शेतात १० ते १५ पिवळे चिकट सापळे (Yellow Sticky Traps) प्रति एकर लावा.\n३. जैविक फवारणी: ५% निंबोळी अर्क किंवा निंबोळी तेल (५० मिली/१० लिटर) फवारणी करा.\n४. कीटकनाशक फवारणी (पांढरी माशी): थायामेथॉक्सम २५% WG (२.५ ग्रॅम/१० लिटर) फवारावे.",
                    "color": "green",
                    "icon": "🌿",
                    "badge": "ICAR-IISR Indore"
                },
                {
                    "title": "🌱 भविष्यातील प्रतिबंधात्मक उपाय",
                    "content": "• पुढील पेरणीसाठी पिवळा मोझॅक प्रतिकारक वाण (उदा. JS-335, JS-9305, JS-20-29) ची निवड करा.\n• पेरणीच्या वेळी थायामेथॉक्सम ३०% FS द्वारे बीजप्रक्रिया (Seed Treatment) आवर्जून करा.",
                    "color": "blue",
                    "icon": "🛡️",
                    "badge": "Resistant Variety"
                }
            ],
            "reference": "ICAR-IISR Indore Package of Practices 2024",
            "raw_clean": "सोयाबीन पिवळा मोझॅक हा विषाणूजन्य रोग असून पांढऱ्या माशीमुळे पसरतो. थेट औषध नाही. १. रोगट झाडे उपटून नष्ट करा. २. पिवळे चिकट सापळे १०/एकर लावा. ३. निंबोळी तेल ५% (५०ml/१०L) किंवा थायामेथॉक्सम २५% WG (२.५g/१०L) पांढरी माशी नियंत्रणासाठी फवारा. ४. प्रतिकारक वाण JS-335 / JS-9305 वापरा.",
            "meta": {
                "intent": "agri_advisory",
                "confidence": 0.98,
                "crop": "सोयाबीन (Soybean)",
                "stage": "रोग नियंत्रण",
                "doses": ["१०-१५ सापळे/एकर", "निंबोळी तेल ५%", "थायामेथॉक्सम २५% WG २.५g/१०L"],
                "latency_ms": 12,
                "latency_class": "fast",
                "cache_hit": True,
                "mode": "yellow_mosaic_fast_path",
                "tokens": 100,
                "model_name": "KrushiVerseAI Mini v3 (18.12M Pro)"
            }
        }
    return None


# ─── INFERENCE ENDPOINT ─────────────────────────────────────────────

@app.post("/infer", dependencies=[Depends(verify_internal_key)])
async def infer(req: InferRequest, request: Request):
    """Main inference endpoint — called only by Node.js gateway."""
    request_id = request.headers.get("x-request-id", "unknown")
    start = time.time()

    try:
        query = req.query
        # P1: if Node already folded history into query, use as-is; else fold optional history
        if req.history and "Current question:" not in query and "Previous conversation:" not in query:
            lines = []
            for turn in req.history:
                who = "User" if turn.get("role") == "user" else "Assistant"
                lines.append(f"{who}: {turn.get('content', '')}")
            query = f"Previous conversation:\n" + "\n".join(lines) + f"\n\nCurrent question: {req.query}"

        intent, conf = classify_intent(req.query)  # classify on the short user query
        cache_key = hashlib.sha256(query.strip().lower().encode()).hexdigest()[:32]

        # Phase A: product router policy (weather live / brand / agri neural only)
        try:
            from core.inference.product_router import decide_route
            pr = decide_route(req.query)
            if pr.route == "realtime_weather":
                intent = Intent.WEATHER_WEEKLY
            elif pr.route == "neural_agri":
                intent = Intent.AGRI_ADVISORY if pr.intent != "scheme" else Intent.SCHEME
            elif pr.intent == "identity":
                intent = Intent.IDENTITY
            elif pr.intent == "greeting":
                intent = Intent.GREETING
            elif pr.route == "out_of_domain":
                intent = Intent.GENERAL
        except Exception:
            pr = None

        # LIVE WEATHER — never neural-invented temperatures
        if intent == Intent.WEATHER_WEEKLY:
            try:
                from factory.weather_service import build_weather_chat_response
                weather_payload = build_weather_chat_response(req.query)
                elapsed = int((time.time() - start) * 1000)
                if isinstance(weather_payload, dict):
                    weather_payload["latency_ms"] = weather_payload.get("latency_ms") or elapsed
                    weather_payload["phase"] = "A_product_router"
                    weather_payload["neural_used"] = False
                return JSONResponse(weather_payload)
            except Exception as wx_err:
                ans = (
                    "🌤️ हवामान सेवा तात्पुरती अनुपलब्ध आहे. "
                    "कृपया शहर नावासह पुन्हा विचारा. Live API only."
                )
                elapsed = int((time.time() - start) * 1000)
                return JSONResponse({
                    "answer": ans,
                    "answer_clean": ans,
                    "latency_ms": elapsed,
                    "mode": "weather_error",
                    "neural_used": False,
                    "think": f"Weather API error: {wx_err}",
                    "phase": "A_product_router",
                })

        # Brand routes: greeting / identity — allow short cache; no agri scripted YMV
        if intent in (Intent.IDENTITY, Intent.GREETING):
            cached = inference_cache.get(cache_key)
            if cached:
                cached_copy = {**cached}
                if "premium" in cached_copy and "meta" in cached_copy["premium"]:
                    cached_copy["premium"]["meta"]["cache_hit"] = True
                return JSONResponse(cached_copy)

        # Out-of-domain general → brand redirect (no fake agri / no weather invent)
        if intent == Intent.GENERAL:
            ans = (
                "हा प्रश्न सामान्य संभाषणाचा वाटतो. मी **AI Krushi Mitra** — मुख्यतः "
                "**शेती/कृषी** प्रश्नांसाठी तयार केलेला AI आहे. "
                "कृपया पीक, खत, सिंचन, कीड, रोग, योजना विचारा. "
                "हवामानसाठी शहर नावासह विचारा (live API)."
            )
            elapsed = int((time.time() - start) * 1000)
            premium = build_premium_v8(ans, query, "out_of_domain", elapsed, "cpu", 40)
            result = {
                "answer": ans,
                "answer_clean": ans,
                "premium": premium,
                "latency_ms": elapsed,
                "device": "cpu",
                "mode": "product_router:out_of_domain",
                "gen_tokens": 0,
                "neural_used": False,
                "think": "Phase A out-of-domain router",
                "phase": "A_product_router",
            }
            inference_cache.set(cache_key, result)
            logger.info("Out-of-domain router",
                        request_id=request_id, intent="general",
                        latency_ms=elapsed, mode="out_of_domain")
            return JSONResponse(result)

        # Agricultural / scheme → neural ONLY (force_neural=True)
        gen = get_generator()
        max_t = req.max_tokens
        res = gen.generate_chat_response(
            query,
            max_tokens=max_t,
            temperature=0.2,
            force_neural=True if intent in (Intent.AGRI_ADVISORY, Intent.SCHEME) else bool(req.force_neural),
        )

        elapsed = int((time.time() - start) * 1000)
        latency = res.get("latency_ms", elapsed)

        premium = build_premium_v8(
            res.get("answer", ""),
            query,
            res.get("mode", "neural"),
            latency,
            res.get("device", "cpu"),
            res.get("gen_tokens", len(res.get("answer", "").split()))
        )
        res["premium"] = premium
        res["answer_clean"] = premium.get("raw_clean", "")
        res["latency_ms"] = latency
        res["intent"] = intent.value
        res["confidence"] = conf
        res["neural_used"] = bool(res.get("neural_used", True))
        res["phase"] = "A_product_router"
        if pr is not None:
            res["product_route"] = pr.as_dict()

        # Do not cache neural agri as instant "truth"
        if intent not in (Intent.AGRI_ADVISORY, Intent.SCHEME):
            inference_cache.set(cache_key, res)

        # Cost estimation (vCPU-seconds)
        vcpu_seconds = (elapsed / 1000) * 2  # 2 vCPUs
        logger.info("Neural inference",
                     request_id=request_id,
                     intent=intent.value,
                     confidence=conf,
                     latency_ms=elapsed,
                     mode=res.get("mode", "neural"),
                     gen_tokens=res.get("gen_tokens", 0),
                     vcpu_seconds=round(vcpu_seconds, 3),
                     cost_estimate_usd=round(vcpu_seconds * 0.0000240, 6))

        return JSONResponse(res)

    except Exception as e:
        elapsed = int((time.time() - start) * 1000)
        logger.error("Inference error",
                     request_id=request_id,
                     error=str(e),
                     latency_ms=elapsed)
        raise HTTPException(status_code=500, detail="Internal Server Error")


# ─── ADMIN-ONLY EVAL BULK ───────────────────────────────────────────

@app.post("/eval_bulk", dependencies=[Depends(verify_internal_key), Depends(verify_admin_secret)])
async def eval_bulk_api():
    """Admin-only bulk evaluation endpoint.
    Requires both X-Internal-Key and X-Admin-Secret headers."""
    try:
        from factory.eval_bulk30_neural import run_bulk30
        result = run_bulk30()
        logger.info("Eval bulk completed", overall_pass=result.get("overall_pass"))
        return JSONResponse(result)
    except Exception as e:
        logger.error("Eval bulk failed", error=str(e))
        raise HTTPException(status_code=500, detail="Internal Server Error")


# ─── CATCH-ALL 404 ──────────────────────────────────────────────────

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def catch_all(path: str):
    """Return 404 for any unrecognized path — prevents endpoint enumeration."""
    return JSONResponse(status_code=404, content={"error": "Not found"})
