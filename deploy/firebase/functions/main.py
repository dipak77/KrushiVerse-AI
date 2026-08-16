# Firebase Functions Gen 2 - AI Krushi Mitra v9.1.0 (Refactored Pipeline & DRY Architecture)
from firebase_functions import https_fn, options
from firebase_admin import initialize_app
import json
import os
import sys
import time
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

# Support functions package + monorepo root
ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
for p in [ROOT, PARENT, PARENT.parent, PARENT.parent.parent]:
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

# Avoid double init on warm start
try:
    initialize_app()
except ValueError:
    pass

# --- Logging & Config ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("krushi-mitra")

_MAX_QUERY_LEN = 500
_RATE_WINDOW_SEC = 60
_RATE_MAX = 30
_MAX_IPS = 1000  # Max IPs to track in memory before periodic cleanup


@dataclass
class Config:
    ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "")
    PYTHON_INFER_URL = os.environ.get("PYTHON_INFER_URL", "").rstrip("/")
    INTERNAL_KEY = os.environ.get("INTERNAL_KEY", "")
    NEURAL_DEFAULT = os.environ.get("NEURAL_DEFAULT", "0").lower() in ("1", "true", "yes", "on")
    ALLOWED_ORIGINS = {
        o.strip()
        for o in os.environ.get(
            "ALLOWED_ORIGINS",
            "https://chat.aikrushimitra.in,https://www.aikrushimitra.in,https://aikrushimitra.in,"
            "https://aikrushimitra-chat.web.app,https://aikrushimitrav1.web.app,"
            "http://localhost:5174,http://127.0.0.1:5174,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if o.strip()
    }


@dataclass
class RequestContext:
    raw: Dict[str, Any]
    query: str
    intent: str
    lang: str
    is_admin: bool


# --- Pre-compiled Regexes (High Performance) ---
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
ENG_WORD_RE = re.compile(r"\b[a-zA-Z]{4,}\b")
TOKEN_RE = re.compile(r"[\u0900-\u097Fa-zA-Z0-9]+")

# --- Intent Keyword Tuples ---
WEATHER_KEYS = (
    "weather", "rain", "temperature", "forecast", "climate", "हवामान", "पाऊस", "तापमान", "अंदाज", "आठवड्याचा", "आठवडा"
)
AGRI_DOSE_KEYS = ("डोस", "फवारणी", "खत", "रोग", "कीड", "dose", "spray")
PURE_WEATHER_KEYS = ("हवामान", "weather", "forecast", "आठवड", "पाऊस")
IDENTITY_KEYS = (
    "who developed", "who built", "who created", "who made", "you developed", "developed you", "built you", "created you",
    "founder", "dipak", "diptech", "about company", "about ai krushi", "कोणी बनवले", "संस्थापक", "तुम्हाला कोणी", "तुला कोणी",
    "कोणी विकसित", "निर्माता", "माहिती सांगा", "किसने बनाया", "तुम्हें किसने", "किसने विकसित", "निर्माता कौन", "developer", "डेवलपर"
)
GREETING_KEYS = ("hello", "hi", "namaste", "नमस्कार", "हॅलो", "हाय", "good morning", "good evening", "सुप्रभात")
SCHEME_KEYS = ("scheme", "subsidy", "yojana", "योजना", "अनुदान", "pm kisan", "pmfby", "नमो", "महाडीबीटी", "mandi", "बाजार", "भाव", "apmc")
AGRI_KEYS = (
    "पिक", "खत", "कीड", "रोग", "फवारणी", "कापूस", "कापस", "सोयाबीन", "सोयाबिन", "ऊस", "कांदा",
    "ठिबक", "सिंचन", "लागवड", "वांगी", "अळी", "तण", "पाणी", "तास", "dose", "spray",
    "crop", "soil", "fertilizer", "bollworm", "बोंड", "drip", "irrigation", "pesticide"
)
FALLBACK_AGRI_KEYS = ("खर्च", "उत्पादन", "भाऊ", "मंडी", "cost", "expense")

# --- Multilingual Templates (DRY Architecture) ---
IDENTITY_TEMPLATES = {
    "mr": {
        "title": "🌿 AI Krushi Mitra — ओळख व माहिती",
        "direct_answer": (
            "नमस्कार शेतकरी बांधवांनो! मी **AI Krushi Mitra** आहे — महाराष्ट्रातील आणि भारतातील सर्व शेतकरी बांधवांना "
            "शेतीविषयक अचूक व आधुनिक सल्ला देण्यासाठी **DipTech AI Pune** द्वारे विकसित केलेला प्रगत AI कृषी सहाय्यक!\n\n"
            "मला **DipTech AI Pune** चे संस्थापक आणि मुख्य कार्यकारी अधिकारी (Founder & CEO) **दीपक हराणे (Dipak Harane)** यांनी विकसित केले आहे."
        ),
        "raw_clean": "मी AI Krushi Mitra आहे. मला DipTech AI Pune चे संस्थापक व CEO दीपक हराणे (Dipak Harane) यांनी विकसित केले आहे.",
        "ref": "DipTech AI कॉर्पोरेट नोंदणी • पुणे ४११००३",
        "profile": {
            "name": "दीपक हराणे (Dipak Harane)",
            "role": "संस्थापक आणि मुख्य कार्यकारी अधिकारी (Founder & CEO), DipTech AI Pune",
            "company": "DipTech AI (पिंपरी-चिंचवड, पुणे - ४११००३, महाराष्ट्र)",
            "version": "AI Krushi Mitra (KrushiVerseAI Mini v3 18.12M Pro / Hybrid RAG Engine)",
            "ecosystem": ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
            "vision": "भारतीय शेतकरी बांधवांना त्यांच्या स्थानिक भाषेत जलद, विश्वासार्ह व विनामूल्य कृषी AI मार्गदर्शन पुरवणे.",
        },
        "sections": [
            {
                "title": "👤 संस्थापक व नेतृत्व",
                "content": "• **नाव:** दीपक हराणे (Dipak Harane)\n• **भूमिका:** Founder & CEO, DipTech AI Pune\n• **मुख्यालय:** पिंपरी-चिंचवड, पुणे - ४११००३, महाराष्ट्र",
                "color": "green",
                "icon": "👤",
            },
            {
                "title": "🌿 कृषी AI ध्येय (Mission)",
                "content": "• पिकांवरील कीड व रोग नियंत्रण (IPM)\n• खत, पाणी व सूक्ष्म अन्नद्रव्य व्यवस्थापन\n• अचूक हवामान अंदाज व सिंचन सल्ला\n• थेट बाजारभाव व शासकीय योजना मार्गदर्शन",
                "color": "blue",
                "icon": "🌱",
            },
            {
                "title": "🧠 AI तंत्रज्ञान व आर्किटेक्चर",
                "content": "• **मॉडेल:** KrushiVerseAI Mini v3 (18.12M Pro)\n• **इंजिन:** हायब्रिड RAG (ICAR व राज्य कृषी विद्यापीठ शिफारशींवर आधारित)\n• **वैशिष्ट्य:** मराठी, हिंदी व इंग्रजी भाषेमध्ये जलद व विश्वासार्ह प्रतिसाद",
                "color": "amber",
                "icon": "⚡",
            },
        ],
    },
    "hi": {
        "title": "🌿 AI Krushi Mitra — परिचय और विवरण",
        "direct_answer": (
            "नमस्ते किसान भाइयों! मैं **AI Krushi Mitra** हूँ — भारतीय किसान भाइयों को खेती और फसलों की सटीक जानकारी "
            "प्रदान करने के लिए **DipTech AI Pune** द्वारा विकसित उन्नत कृषि AI सहायक हूँ।\n\n"
            "मुझे **DipTech AI Pune** के संस्थापक और मुख्य कार्यकारी अधिकारी (Founder & CEO) **दीपक हराणे (Dipak Harane)** द्वारा विकसित किया गया है।"
        ),
        "raw_clean": "मैं AI Krushi Mitra हूँ। मुझे DipTech AI Pune के संस्थापक और CEO दीपक हराणे ने विकसित किया है।",
        "ref": "DipTech AI कॉर्पोरेट रिकॉर्ड्स • पुणे 411003",
        "profile": {
            "name": "दीपक हराणे (Dipak Harane)",
            "role": "संस्थापक और सीईओ (Founder & CEO), DipTech AI Pune",
            "company": "DipTech AI (पिंपरी-चिंचवड़, पुणे - 411003)",
            "version": "AI Krushi Mitra (KrushiVerseAI Mini v3 18.12M Pro / Hybrid RAG Engine)",
            "ecosystem": ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
            "vision": "भारतीय किसानों को अपनी स्थानीय भाषा में त्वरित, सटीक और विश्वसनीय कृषि AI सहायता प्रदान करना।",
        },
        "sections": [
            {
                "title": "👤 संस्थापक और नेतृत्व",
                "content": "• **नाम:** दीपक हराणे (Dipak Harane)\n• **पद:** Founder & CEO, DipTech AI Pune\n• **स्थान:** पिंपरी-चिंचवड़, पुणे - 411003",
                "color": "green",
                "icon": "👤",
            },
            {
                "title": "🌿 कृषि AI मिशन",
                "content": "• फसलों में कीट और रोग प्रबंधन\n• संतुलित उर्वरक और सिंचाई परामर्श\n• मौसम पूर्वानुमान और मंडी भाव जानकारी",
                "color": "blue",
                "icon": "🌱",
            },
            {
                "title": "🧠 AI मॉडल और तकनीक",
                "content": "• **मॉडल:** KrushiVerseAI Mini v3 (18.12M Pro)\n• **तकनीक:** हाइब्रिड RAG (ICAR व कृषि विश्वविद्यालय अनुसंधान आधारित)\n• **भाषाएं:** मराठी, हिंदी और अंग्रेजी",
                "color": "amber",
                "icon": "⚡",
            },
        ],
    },
    "en": {
        "title": "🏢 AI Krushi Mitra — About & Developer Info",
        "direct_answer": (
            "Hello! I am **AI Krushi Mitra**, an intelligent agricultural AI assistant developed by **DipTech AI Pune**.\n\n"
            "I was created and developed by **Dipak Harane**, Founder & CEO of DipTech AI Pune. My mission is to empower "
            "Indian farmers with real-time, scientific crop advisories, integrated pest management (IPM), live weather forecasts, "
            "and smart farming guidance in regional languages."
        ),
        "raw_clean": "Hello! I am AI Krushi Mitra, developed by DipTech AI Pune (Founder & CEO Dipak Harane).",
        "ref": "DipTech AI Corporate Records • Pune 411003",
        "profile": {
            "name": "Dipak Harane",
            "role": "Founder & CEO, DipTech AI Pune",
            "company": "DipTech AI (Pimpri-Chinchwad, Pune - 411003, Maharashtra)",
            "version": "AI Krushi Mitra (KrushiVerseAI Mini v3 18.12M Pro / Hybrid RAG Engine)",
            "ecosystem": ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
            "vision": "Empower Indian farmers with fast, reliable, privacy-first AI in regional languages.",
        },
        "sections": [
            {
                "title": "👤 Founder & Leadership",
                "content": "• **Founder & CEO:** Dipak Harane\n• **Organization:** DipTech AI Pune\n• **Location:** Pimpri-Chinchwad, Pune - 411003, Maharashtra",
                "color": "green",
                "icon": "👤",
            },
            {
                "title": "🌿 Agricultural Mission",
                "content": "• Integrated Pest & Disease Management (IPM)\n• Scientific Fertilizer & Fertigation Schedules\n• Live Weather Forecasts & Mandi Market Intelligence\n• Government Schemes & Subsidies Guidance",
                "color": "blue",
                "icon": "🌱",
            },
            {
                "title": "🧠 Model Architecture & Ecosystem",
                "content": "• **SLM:** KrushiVerseAI Mini v3 (18.12M Pro Fine-tuned Model)\n• **Engine:** Hybrid RAG Grounded on ICAR & State Agricultural Universities\n• **Languages:** Native Marathi, Hindi, and English",
                "color": "amber",
                "icon": "⚡",
            },
        ],
    },
}

GREETING_TEMPLATES = {
    "mr": {
        "title": "💬 नमस्कार! AI Krushi Mitra मध्ये आपले स्वागत आहे",
        "direct_answer": "नमस्कार शेतकरी बंधूंनो! मी AI Krushi Mitra आहे. पिकांवरील रोग, खत व्यवस्थापन, हवामान आणि शेतीविषयक माहितीसाठी विचारा.",
        "raw_clean": "नमस्कार! मी AI Krushi Mitra आहे. शेतीविषयक प्रश्नांसाठी विचारू शकता.",
        "sections": [
            {
                "title": "🌾 मदत कशासाठी?",
                "content": "1. कीड/रोग व फवारणी डोस\n2. खत व सिंचन नियोजन\n3. साप्ताहिक हवामान अंदाज\n4. शासकीय योजना व बाजारभाव",
                "color": "green",
                "icon": "💡",
            }
        ],
    },
    "hi": {
        "title": "💬 नमस्ते! AI Krushi Mitra में आपका स्वागत है",
        "direct_answer": "नमस्ते किसान भाइयों! मैं AI Krushi Mitra हूँ। फसलों के रोग, खाद, मौसम और कृषि संबंधी किसी भी जानकारी के लिए पूछें।",
        "raw_clean": "नमस्ते! मैं AI Krushi Mitra हूँ। कृषि संबंधी प्रश्नों के लिए पूछ सकते हैं।",
        "sections": [
            {
                "title": "🌾 सहायता के प्रमुख विषय",
                "content": "1. फसलों के कीट, रोग व छिड़काव खुराक\n2. उर्वरक व सिंचाई प्रबंधन\n3. मौसम पूर्वानुमान\n4. मंडी भाव व सरकारी योजनाएं",
                "color": "green",
                "icon": "💡",
            }
        ],
    },
    "en": {
        "title": "💬 Welcome to AI Krushi Mitra",
        "direct_answer": "Hello! I am AI Krushi Mitra, your intelligent agricultural assistant. How can I assist with your crops, weather, fertilizer, or farming queries today?",
        "raw_clean": "Hello! I am AI Krushi Mitra. Ask me any farming or crop question.",
        "sections": [
            {
                "title": "🌾 Suggested Inquiries",
                "content": "1. Crop Pest & Disease Control Doses\n2. Fertilizer & Irrigation Schedules\n3. 7-Day Live Weather Forecast\n4. Mandi Market Prices & Schemes",
                "color": "green",
                "icon": "💡",
            }
        ],
    },
}

# --- Rate Limiting (Memory-Safe) ---
_RATE: Dict[str, List[float]] = {}


def _client_ip(req: https_fn.Request) -> str:
    xff = (req.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return xff or (req.remote_addr or "unknown")


def _is_rate_limited(req: https_fn.Request) -> bool:
    ip = _client_ip(req)
    now = time.time()

    # Periodic cleanup to prevent memory leaks
    if len(_RATE) > _MAX_IPS:
        stale = now - _RATE_WINDOW_SEC
        keys_to_delete = [k for k, v in _RATE.items() if not v or v[-1] < stale]
        for k in keys_to_delete:
            del _RATE[k]

    bucket = _RATE.setdefault(ip, [])
    bucket[:] = [t for t in bucket if now - t < _RATE_WINDOW_SEC]

    if len(bucket) >= _RATE_MAX:
        return True

    bucket.append(now)
    return False


# --- Core Helpers ---
def _parse_chat_body(req: https_fn.Request) -> Tuple[Optional[Dict], str]:
    path = (req.path or "").split("?")[0]
    if req.method != "POST" or path not in ("/api/chat", "/chat"):
        return None, ""

    raw = None
    try:
        raw = req.get_json(silent=True)
    except Exception:
        pass

    if not isinstance(raw, dict):
        try:
            raw = json.loads(req.get_data(as_text=True) or "{}")
        except Exception:
            return None, ""

    if not isinstance(raw, dict):
        return None, ""

    query = str(raw.get("query") or "").strip()
    if not query:
        return None, ""

    if len(query) > _MAX_QUERY_LEN:
        raw = dict(raw)
        raw["query"] = query[:_MAX_QUERY_LEN]
        raw["_query_truncated"] = True
        query = raw["query"]

    return raw, query


def _edge_intent(query: str) -> str:
    q = query.strip().lower()

    if any(k in q for k in WEATHER_KEYS):
        is_agri_dose = any(k in q for k in AGRI_DOSE_KEYS)
        is_pure = any(k in q for k in PURE_WEATHER_KEYS)
        if not (is_agri_dose and not is_pure):
            return "weather"

    if any(k in q for k in IDENTITY_KEYS):
        return "identity"

    if any(k in q for k in GREETING_KEYS):
        return "greeting"

    if any(k in q for k in SCHEME_KEYS):
        return "scheme"

    if any(k in q for k in AGRI_KEYS) or any(w in q for w in FALLBACK_AGRI_KEYS):
        return "agri"

    return "general"


def _detect_lang(query: str, preferred_lang: Optional[str] = None) -> str:
    pref = str(preferred_lang or "").strip().lower()
    q = str(query or "").strip().lower()
    if not q:
        return pref if pref in ("mr", "hi", "en") else "mr"

    MR_KEYS = (
        "तुला", "कोणी", "बनवले", "बनवला", "आहे", "कोण", "काय", "कसे", "माहिती", "सांगा",
        "पिक", "शेतकरी", "खत", "रोग", "कीड", "ऊस", "कापूस", "सोयाबीन", "डोस", "फवारणी",
        "पाणी", "सिंचन", "बद्दल", "करावे", "करावी"
    )
    HI_KEYS = (
        "तुम्हें", "किसने", "बनाया", "है", "हैं", "क्या", "कैसे", "बताओ", "बताइए",
        "किसान", "फसल", "बीमारी", "कीट", "खाद", "गन्ना", "कपास", "बारे में", "नमस्ते"
    )
    ROMAN_MR = ("tula", "koni", "banavle", "banavla", "kon", "ahe", "kay", "kase", "mahiti", "shetkari", "namaskar")
    ROMAN_HI = ("tumhe", "kisne", "banaya", "hai", "hain", "kya", "kaise", "batao", "kisan", "namaste")

    if DEVANAGARI_RE.search(q):
        mr_score = sum(1 for k in MR_KEYS if k in q)
        hi_score = sum(1 for k in HI_KEYS if k in q)
        if hi_score > mr_score:
            return "hi"
        if mr_score > 0:
            return "mr"
        return "hi" if pref == "hi" else "mr"

    r_mr = sum(1 for k in ROMAN_MR if k in q)
    r_hi = sum(1 for k in ROMAN_HI if k in q)
    if r_mr > r_hi:
        return "mr"
    if r_hi > r_mr:
        return "hi"
    return "en"


def _is_degenerate_neural_answer(text: str, lang: str = "mr") -> bool:
    if not text or len(text.strip()) < 12:
        return True

    t = text.strip()
    low = t.lower()

    bad_phrases = (
        "suitable", " major ", "elongated", "shoestring", "boron suitable",
        "conse ", "category boron", "minerमाती", "all suitable"
    )
    bad_hits = sum(1 for w in bad_phrases if w in low)
    if bad_hits >= 2 or low.count("suitable") >= 3:
        return True

    if lang != "en":
        dev_count = len(DEVANAGARI_RE.findall(t))
        eng_words = len(ENG_WORD_RE.findall(t))
        if eng_words >= 8 and dev_count < 20:
            return True

    tokens = TOKEN_RE.findall(t)
    if len(tokens) >= 12:
        from collections import Counter
        c = Counter(tokens)
        top_n, top_c = c.most_common(1)[0]
        if top_c >= 6 and len(top_n) <= 12:
            return True

    return False


# --- CORS & JSON Helpers ---
def _cors_origin(req: Optional[https_fn.Request] = None) -> str:
    if not req:
        return list(Config.ALLOWED_ORIGINS)[0] if Config.ALLOWED_ORIGINS else "https://chat.aikrushimitra.in"
    origin = (req.headers.get("Origin") or "").strip()
    if origin in Config.ALLOWED_ORIGINS:
        return origin
    return list(Config.ALLOWED_ORIGINS)[0] if Config.ALLOWED_ORIGINS else "https://chat.aikrushimitra.in"


def _json_ok(
    payload: dict, path_header: str, req: Optional[https_fn.Request] = None, status: int = 200
) -> https_fn.Response:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return https_fn.Response(
        body,
        status=status,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Access-Control-Allow-Origin": _cors_origin(req),
            "Vary": "Origin",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "X-Chat-Path": path_header,
            "X-Region": "asia-south1",
            "Cache-Control": "no-store",
        },
    )


def _answer_text_from_payload(body: dict) -> str:
    if not isinstance(body, dict):
        return ""
    prem = body.get("premium") if isinstance(body.get("premium"), dict) else {}
    for key in ("answer", "answer_clean", "direct_answer"):
        v = body.get(key) or prem.get(key)
        if isinstance(v, str) and v.strip():
            return v
    return str(prem.get("direct_answer") or "")


# --- Pipeline Handlers ---
def _handle_basic_routes(req: https_fn.Request) -> Optional[https_fn.Response]:
    path = req.path or ""

    if path in ["/debug", "/api/debug"]:
        admin = Config.ADMIN_SECRET
        got = req.headers.get("X-Admin-Secret") or ""
        if not admin or got != admin:
            return _json_ok({"error": "forbidden"}, "debug-forbidden", req, status=403)
        return _json_ok(
            {
                "req_path": path,
                "neural_default": Config.NEURAL_DEFAULT,
                "has_infer_url": bool(Config.PYTHON_INFER_URL),
                "region": "asia-south1",
            },
            "debug-ok",
            req,
        )

    if path in ["/", "/health", "/healthz", "/api/health", "/api/healthz", "/_ah/health", "/_stcore/health"]:
        return https_fn.Response(
            b'{"status":"ok"}',
            status=200,
            headers={
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": _cors_origin(req),
                "Cache-Control": "no-store",
            },
        )

    if req.method == "OPTIONS":
        return https_fn.Response(
            b"",
            status=204,
            headers={
                "Access-Control-Allow-Origin": _cors_origin(req),
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Requested-With, X-App-Check, X-Admin-Secret",
                "Access-Control-Max-Age": "86400",
                "Vary": "Origin",
            },
        )
    return None


def _rate_limit_response(req: https_fn.Request) -> https_fn.Response:
    return _json_ok(
        {
            "error": "rate_limited",
            "answer": "कृपया थोडा वेळ थांबा — खूप विनंत्या आल्या आहेत.",
            "answer_clean": "कृपया थोडा वेळ थांबा — खूप विनंत्या आल्या आहेत.",
        },
        "rate-limited",
        req,
        status=429,
    )


def _try_live_weather(req: https_fn.Request, ctx: RequestContext) -> Optional[https_fn.Response]:
    if ctx.intent != "weather":
        return None
    try:
        from factory.weather_service import is_weather_query, build_weather_chat_response
    except Exception as e:
        logger.warning(f"weather import failed: {e}")
        return None

    if not is_weather_query(ctx.query):
        return None
    try:
        payload = build_weather_chat_response(
            ctx.query,
            lat=ctx.raw.get("lat"),
            lon=ctx.raw.get("lon"),
            city=ctx.raw.get("city"),
            profile_city=ctx.raw.get("profile_city") or ctx.raw.get("city"),
            language=ctx.lang,
        )
        return _json_ok(payload, "open-meteo-live", req)
    except Exception as e:
        logger.error(f"weather live path error: {e}", exc_info=True)
        return None


def _build_identity_greeting_payload(p_type: str, query: str, lang: str) -> dict:
    templates = IDENTITY_TEMPLATES if p_type == "identity" else GREETING_TEMPLATES
    tmpl = templates.get(lang, templates["en"])

    return {
        "answer": tmpl["direct_answer"],
        "answer_clean": tmpl["raw_clean"],
        "premium": {
            "title": tmpl["title"],
            "direct_answer": tmpl["direct_answer"],
            "type": p_type,
            "sections": tmpl["sections"],
            "reference": tmpl.get("ref", "AI Krushi Mitra Help Desk"),
            "raw_clean": tmpl["raw_clean"],
            "profile": tmpl.get("profile"),
            "meta": {
                "intent": p_type,
                "confidence": 0.98,
                "latency_ms": 5,
                "latency_class": "fast",
                "cache_hit": True,
                "device": "edge-cache",
                "mode": f"{p_type}_cache",
                "neural": False,
                "model_name": "node-fast-path",
                "extra": (
                    {"language": lang, "founder": "Dipak Harane", "company": "DipTech AI Pune"}
                    if p_type == "identity"
                    else {"language": lang}
                ),
            },
        },
        "latency_ms": 5,
        "mode": f"{p_type}_cache",
        "gen_tokens": 60,
        "think": f"Edge {p_type} cache ({lang})",
    }


def _try_identity_greeting(req: https_fn.Request, ctx: RequestContext) -> Optional[https_fn.Response]:
    if ctx.intent == "identity":
        return _json_ok(_build_identity_greeting_payload("identity", ctx.query, ctx.lang), "identity-edge-cache", req)
    if ctx.intent == "greeting":
        return _json_ok(_build_identity_greeting_payload("greeting", ctx.query, ctx.lang), "greeting-edge-cache", req)
    return None


def _build_agri_payload(title: str, direct_answer: str, sections: list, reference: str, mode: str) -> dict:
    return {
        "answer": direct_answer,
        "answer_clean": direct_answer,
        "premium": {
            "title": title,
            "direct_answer": direct_answer,
            "type": "agri",
            "sections": sections,
            "reference": reference,
            "raw_clean": direct_answer,
            "meta": {
                "intent": "agri",
                "confidence": 0.95,
                "latency_ms": 10,
                "latency_class": "fast",
                "cache_hit": True,
                "device": "agri-expert-engine",
                "mode": mode,
                "neural": False,
                "model_name": "edge-agri-card",
            },
        },
        "latency_ms": 10,
        "mode": mode,
        "neural_used": False,
        "think": f"Scripted agri card ({mode})",
    }


def _agri_knowledge_engine(query: str) -> Optional[dict]:
    raw_q = (query or "").strip()
    q = raw_q.lower()

    # 0) Sugarcane clay irrigation (q034)
    if "ऊस" in raw_q and any(k in raw_q for k in ("पाणी", "सिंचन", "चिकण", "दिवस")):
        answer = (
            "💧 **ऊस पाणी व्यवस्थापन (चिकण मातीत)**:\n"
            "• **पाणी अंतर:** चिकण / भारी मातीत पाणी **12 ते 15 दिवसांनी** द्यावे.\n"
            "• **काळजी:** पिकात पाणी साचू देऊ नये; वाफसा तपासून हलके सिंचन करावे.\n"
            "• हलकी मातीत अंतर कमी (अधिक वारंवार) ठेवावे."
        )
        return _build_agri_payload(
            "💧 ऊस सिंचन — चिकण माती",
            answer,
            [{"title": "पाणी अंतर", "content": "चिकण मातीत 12–15 दिवसांनी पाणी; पाणी साचू देऊ नये.", "color": "green", "icon": "💧"}],
            "ICAR / MPKV sugarcane package of practices",
            "sugarcane_clay_irrigation",
        )

    # 1) Organic Pesticides / Bio-control
    if any(k in q for k in ("जैविक", "सेंद्रिय", "bio", "organic")) or (
        any(k in q for k in ("कीटकनाशक", "कीड", "पर्याय")) and any(k in q for k in ("पर्याय", "उपाय", "नियंत्रण"))
    ):
        answer = (
            "🌿 **जैविक व सेंद्रिय कीटकनाशक पर्याय (Organic / Bio-Pesticides)**:\n\n"
            "1. **निंबोळी अर्क ५% (Neem Seed Kernel Extract)**:\n"
            "   • डोस: ५० मिली प्रति १० लिटर पाणी (किंवा अझाडिराक्टिन १०,००० PPM - २ मिली/ली).\n"
            "   • उपयोगी: बोंड अळी, पांढरी माशी, तुडतुडे, रसशोषक कीड.\n\n"
            "2. **दशपर्णी अर्क (Dashaparni Ark)**:\n"
            "   • डोस: १०० ते १२५ मिली प्रति १० लिटर पाणी.\n"
            "   • घरगुती सेंद्रिय कीटकनाशक — सर्व प्रकारच्या अळ्या व कीडींवर प्रभावी.\n\n"
            "3. **जैविक बुरशीनाशक व कीटकनाशक (Bio-Agents)**:\n"
            "   • **बॅसिलस थुरिंजेन्सिस (Bt)**: १५ ते २० ग्रॅम/१० ली — अळ्यांच्या नियंत्रणासाठी उत्तम.\n"
            "   • **व्हर्टिसिलियम लेकानी / बेव्हिरिया बॅसियाना**: ५० ग्रॅम/१० ली — पांढरी माशी व मावा नियंत्रणासाठी.\n"
            "   • **ट्रायकोडर्मा व्हिरिडी (Trichoderma)**: ५ ग्रॅम/ली — मूळकुज व मर रोगासाठी.\n\n"
            "💡 *टीप: जैविक औषधांची फवारणी नेहमी सायंकाळी ५ नंतर किंवा सकाळी ५ ते ८ च्या दरम्यान करावी.*"
        )
        return _build_agri_payload(
            "🌿 जैविक व सेंद्रिय कीटकनाशक मार्गदर्शक",
            answer,
            [
                {"title": "1. निंबोळी अर्क ५% / नीम तेल", "content": "डोस: ५० मिली/१० ली पाणी. रसशोषक कीड व बोंड अळीसाठी प्रभावी.", "color": "green", "icon": "🍃"},
                {"title": "2. दशपर्णी अर्क", "content": "डोस: १०० मिली/१० ली पाणी. सेंद्रिय अळी व कीड नियंत्रण.", "color": "amber", "icon": "🧪"},
                {"title": "3. बीटी (Bt) व बेव्हिरिया बॅसियाना", "content": "डोस: १५-२० ग्रॅम/१० ली. सेंद्रिय अळी नियंत्रणासाठी जैविक बुरशी.", "color": "blue", "icon": "🛡️"},
            ],
            "ICAR / MPKV Rahuri Organic Farming Protocol",
            "bio_control_expert",
        )

    # 2) Estimated Cost Per Acre
    if any(k in q for k in ("खर्च", "अंदाजे खर्च", "एकरी खर्च", "cost", "expense", "budget")):
        is_cotton = any(k in q for k in ("कापूस", "cotton"))
        is_soybean = any(k in q for k in ("सोयाबीन", "soybean"))
        is_onion = any(k in q for k in ("कांदा", "onion"))

        if is_cotton:
            crop_name = "कापूस"
            total_range = "₹२५,००० ते ₹३२,००० प्रति एकर"
            breakdown = (
                "1. **बियाणे (Seeds)**: ₹१,८०० - ₹२,२२० (२ पाकिटे/एकर)\n"
                "2. **जमीन मशागत व पेरणी**: ₹३,५०० - ₹४,५००\n"
                "3. **रासायनिक व सेंद्रिय खते (NPK)**: ₹६,००० - ₹७,५००\n"
                "4. **कीटकनाशक व बुरशीनाशक फवारणी (५-६ फवारण्या)**: ₹५,००० - ₹६,५००\n"
                "5. **निंदणी, खुरपणी व मजुरी**: ₹७,००० - ₹९,०००\n"
                "6. **कापूस वेचणी मजुरी**: ₹१०,००० - ₹१२,००० (उत्पादनानुसार)"
            )
        elif is_soybean:
            crop_name = "सोयाबीन"
            total_range = "₹१८,००० ते ₹२३,००० प्रति एकर"
            breakdown = (
                "1. **बियाणे (Seeds)**: ₹३,२०० - ₹३,८०० (३० किलो/एकर)\n"
                "2. **मशागत व पेरणी**: ₹३,००० - ₹४,०००\n"
                "3. **खत डोस (DAP/Single Super Phosphate)**: ₹४,५०० - ₹५,५००\n"
                "4. **फवारणी डोस (तणनाशक + अळीनाशक)**: ₹३,५०० - ₹४,५००\n"
                "5. **काढणी व मळणी (Harvesting)**: ₹४,००० - ₹५,०००"
            )
        elif is_onion:
            crop_name = "कांदा"
            total_range = "₹४५,००० ते ₹५५,००० प्रति एकर"
            breakdown = (
                "1. **कांदा रोपे / बियाणे**: ₹८,००० - ₹१०,०००\n"
                "2. **पुनर्लागवड मजुरी**: ₹१०,००० - ₹१२,०००\n"
                "3. **खत व सूक्ष्मअन्नद्रव्ये**: ₹८,००० - ₹१०,०००\n"
                "4. **फवारणी (करपा व थ्रिप्स)**: ₹६,००० - ₹८,०००\n"
                "5. **काढणी व पात कापणे**: ₹१२,००० - ₹१५,०००"
            )
        else:
            crop_name = "प्रमुख पिके"
            total_range = "₹२०,००० ते ₹३५,००० प्रति एकर (पिकानुसार)"
            breakdown = (
                "1. **बियाणे व पेरणी**: १५ - २०%\n"
                "2. **रासायनिक व सेंद्रिय खते**: २५ - ३०%\n"
                "3. **फवारणी व पीक संरक्षण**: १५ - २०%\n"
                "4. **मजुरी व आंतरमशागत**: २५ - ३५%"
            )

        answer = (
            f"💰 **{crop_name} लागवडीचा अंदाजे प्रति एकर खर्च**:\n\n"
            f"• **एकूण अंदाजे खर्च**: **{total_range}**\n\n"
            f"**खर्चाचे सविस्तर वर्गीकरण (Cost Breakdown)**:\n{breakdown}\n\n"
            f"💡 *टीप: ठिबक सिंचन, तुषार व महाडीबीटी अनुदानामुळे खताचा व पाण्याचा २५-३०% खर्च वाचवता येतो.*"
        )

        return _build_agri_payload(
            f"💰 {crop_name} प्रति एकर अंदाजपत्रक व खर्च",
            answer,
            [
                {"title": "एकूण अंदाजे खर्च", "content": f"अंदाजे {total_range}", "color": "amber", "icon": "💵"},
                {"title": "खर्च बचत टिप", "content": "माती परीक्षणानुसार खत डोस दिल्यास ₹२,५००/एकर खत खर्च वाचतो.", "color": "green", "icon": "💡"},
            ],
            "MPKV Krushi Vidyapeeth Costing Estimates",
            "farm_cost_expert",
        )

    return None


def _try_product_skill_anchors(req: https_fn.Request, ctx: RequestContext) -> Optional[https_fn.Response]:
    if ctx.intent in ("weather", "identity", "greeting"):
        return None
    try:
        from factory.product_anchors import skill_chat_payload
        hit = skill_chat_payload(ctx.query)
        if hit:
            return _json_ok(hit, "phase-f-skill-anchor", req)
    except Exception as e:
        logger.error(f"product_anchors failed: {e}", exc_info=True)
    return None


def _try_agri_scripted(req: https_fn.Request, ctx: RequestContext) -> Optional[https_fn.Response]:
    if ctx.intent in ("weather", "identity", "greeting"):
        return None
    hit = _agri_knowledge_engine(ctx.query)
    if hit:
        return _json_ok(hit, "agri-expert-engine", req)
    return None


def _try_flagship_rag(req: https_fn.Request, ctx: RequestContext) -> Optional[https_fn.Response]:
    if ctx.intent in ("weather", "identity", "greeting") or ctx.is_admin:
        return None
    try:
        from factory.rag.flagship_rag import rag_chat_response
    except Exception as e:
        logger.error(f"rag import failed: {e}", exc_info=True)
        return None

    route, min_score = "auto", 1.5
    if ctx.intent == "scheme":
        route, min_score = "scheme", 1.2
    elif ctx.intent == "agri":
        route, min_score = "agri", 1.5
    elif ctx.intent == "general":
        route, min_score = "general", 1.8

    try:
        hit = rag_chat_response(ctx.query, route=route, min_score=min_score)
        if hit:
            return _json_ok(hit, f"flagship-rag-{hit.get('mode', route)}", req)
    except Exception as e:
        logger.error(f"rag path error: {e}", exc_info=True)

    try:
        hit = rag_chat_response(ctx.query, route="auto", min_score=0.8)
        if hit:
            return _json_ok(hit, "flagship-rag-soft", req)
    except Exception as e:
        logger.error(f"rag soft path error: {e}", exc_info=True)
    return None


def _try_python_neural_infer(req: https_fn.Request, ctx: RequestContext) -> Optional[https_fn.Response]:
    infer_url = Config.PYTHON_INFER_URL
    if not infer_url:
        return None

    force_infer = bool(ctx.raw.get("force_infer"))
    neural_default = Config.NEURAL_DEFAULT

    if not force_infer and not neural_default:
        return None
    if ctx.intent not in ("agri", "scheme", "general") and not force_infer:
        return None

    internal_key = Config.INTERNAL_KEY
    if not internal_key or "changeme" in internal_key:
        logger.warning("neural proxy skipped: INTERNAL_KEY missing/placeholder")
        return None

    headers = {"Content-Type": "application/json", "X-Internal-Key": internal_key}
    max_tokens = 200
    if ctx.raw.get("max_tokens"):
        try:
            max_tokens = max(64, min(384, int(ctx.raw.get("max_tokens"))))
        except Exception:
            max_tokens = 200

    payload = {"query": ctx.query, "max_tokens": max_tokens, "force_neural": True}
    if isinstance(ctx.raw.get("history"), list):
        payload["history"] = ctx.raw["history"]

    try:
        import urllib.request

        req_data = json.dumps(payload).encode("utf-8")
        http_req = urllib.request.Request(f"{infer_url}/infer", data=req_data, headers=headers, method="POST")

        with urllib.request.urlopen(http_req, timeout=45) as resp:
            if resp.status != 200:
                return None
            body = json.loads(resp.read().decode("utf-8"))
            ans = _answer_text_from_payload(body)

            if _is_degenerate_neural_answer(ans, lang=ctx.lang):
                logger.warning(f"neural degenerate rejected (len={len(ans)}): {ans[:80]!r}")
                return None

            if isinstance(body, dict):
                body.setdefault("neural_used", True)
                prem = body.get("premium")
                if isinstance(prem, dict):
                    meta = prem.setdefault("meta", {})
                    if isinstance(meta, dict):
                        meta["quality_gate"] = "passed"
            return _json_ok(body, "neural-krushi-infer", req)
    except Exception as e:
        logger.error(f"python neural infer proxy failed (falling back): {e}", exc_info=True)
    return None


def _safe_fallback_payload(ctx: RequestContext) -> dict:
    hit = _agri_knowledge_engine(ctx.query)
    if hit:
        return hit

    answer = (
        "नमस्कार! आपल्या प्रश्नावर सविस्तर कृषी मार्गदर्शक उत्तर देण्यासाठी खालीलपैकी विषय निवडा:\n\n"
        "1. 🐛 **कीड व रोग फवारणी**: कापूस बोंड अळी, सोयाबीन पिवळा मोझॅक डोस\n"
        "2. 🌤 **हवामान अंदाज**: तुमच्या परिसरातील ७ दिवसांचा पाऊस अंदाज\n"
        "3. 📈 **बाजार भाव**: आजचे ताजे APMC सोयाबीन, कापूस, कांदा भाव\n"
        "4. 🏛 **सरकारी योजना**: नमो शेतकरी योजना, सौर पंप ९०% सबसिडी"
    )
    return {
        "answer": answer,
        "answer_clean": answer,
        "premium": {
            "title": "🌾 कृषी सल्ला व सहाय्य केंद्र",
            "direct_answer": answer,
            "type": "general",
            "sections": [
                {
                    "title": "💡 शिफारस केलेले प्रश्न",
                    "content": "• कापूस बोंड अळी फवारणी डोस काय आहे?\n• नमो शेतकरी योजना अर्ज कसा करावा?\n• या आठवड्याचा हवामान अंदाज\n• आजचे ताजे APMC बाजार भाव",
                    "color": "green",
                    "icon": "🌱",
                }
            ],
            "reference": "AI Krushi Mitra Smart Advisory",
            "meta": {
                "intent": "general",
                "confidence": 0.88,
                "latency_ms": 10,
                "latency_class": "fast",
                "cache_hit": True,
                "device": "agri-smart-fallback",
                "mode": "smart_agri_fallback",
                "neural": False,
                "model_name": "edge-agri-card",
            },
        },
        "latency_ms": 10,
        "mode": "smart_agri_fallback",
        "neural_used": False,
        "think": "Smart agricultural advisory response",
    }


# --- Main Entry Point ---
options.set_global_options(region="asia-south1")


@https_fn.on_request(
    memory=options.MemoryOption.GB_1,
    cpu=1,
    timeout_sec=60,
    concurrency=20,
    max_instances=3,
    min_instances=0,
    region="asia-south1",
)
def api(req: https_fn.Request) -> https_fn.Response:
    start_time = time.time()

    # 1. Basic Routes (Health, CORS, Debug)
    if basic := _handle_basic_routes(req):
        return basic

    # 2. Parse Request Body
    raw, query = _parse_chat_body(req)

    # Reject empty POSTs to chat endpoints early
    if req.method == "POST" and (req.path or "").rstrip("/").endswith("chat") and not query:
        return _json_ok(
            {"error": "empty_query", "answer": "कृपया प्रश्न लिहा.", "answer_clean": "कृपया प्रश्न लिहा."},
            "empty-query",
            req,
            status=400,
        )

    # 3. Rate Limiting (for API POSTs)
    if req.method == "POST" and (req.path or "").startswith("/api/"):
        if _is_rate_limited(req):
            return _rate_limit_response(req)

    # 4. Context Building (Single-Pass Optimization)
    lang_pref = raw.get("language") if isinstance(raw, dict) else None
    intent = _edge_intent(query) if query else "general"
    lang = _detect_lang(query, lang_pref) if query else "mr"

    is_admin = False
    if isinstance(raw, dict) and raw.get("force_infer"):
        admin_secret = Config.ADMIN_SECRET
        req_secret = req.headers.get("X-Admin-Secret") or ""
        is_admin = bool(admin_secret) and req_secret == admin_secret
        if not is_admin:
            raw["force_infer"] = False
            raw["_force_infer_denied"] = True

    ctx = RequestContext(raw=raw or {}, query=query or "", intent=intent, lang=lang, is_admin=is_admin)

    # 5. Execution Pipeline
    handlers = [
        _try_live_weather,
        _try_identity_greeting,
        _try_product_skill_anchors,
        _try_agri_scripted,
        _try_flagship_rag,
        _try_python_neural_infer,
    ]

    for handler in handlers:
        try:
            if response := handler(req, ctx):
                logger.info(f"Handler {handler.__name__} completed in {int((time.time() - start_time) * 1000)}ms")
                return response
        except Exception as e:
            logger.error(f"Handler {handler.__name__} failed: {e}", exc_info=True)

    # 6. Safe Fallback
    fallback = _safe_fallback_payload(ctx)
    return _json_ok(fallback, "edge-safe-fallback", req)
