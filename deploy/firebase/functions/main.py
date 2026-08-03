# Firebase Functions Gen 2 - AI Krushi Mitra v8.2.0 - Fixed for Maharashtra
from firebase_functions import https_fn, options
from firebase_admin import initialize_app
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# FIX 1: Support functions package + monorepo factory/
ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
for p in [ROOT, PARENT, PARENT.parent, PARENT.parent.parent]:
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

# FIX 2: Avoid double init on warm start
try:
    initialize_app()
except ValueError:
    pass

# NOTE: Do NOT import factory.server / FastAPI TestClient here.
# The slim Functions package has no monorepo factory.server, no .pt weights, and
# TestClient-in-prod would risk OOM, 30s timeouts, and fake "neural" paths.
# Chat order: weather → identity → anchors → scripted → RAG → optional infer proxy.


_MAX_QUERY_LEN = 500


def _parse_chat_body(req: https_fn.Request):
    path = (req.path or "").split("?")[0]
    if req.method != "POST" or path not in ("/api/chat", "/chat"):
        return None, None
    raw = None
    try:
        raw = req.get_json(silent=True)
    except Exception:
        raw = None
    if not isinstance(raw, dict):
        try:
            raw = json.loads(req.get_data(as_text=True) or "{}")
        except Exception:
            return None, None
    query = str(raw.get("query") or "").strip()
    if not query:
        return None, None
    if len(query) > _MAX_QUERY_LEN:
        raw = dict(raw)
        raw["query"] = query[:_MAX_QUERY_LEN]
        raw["_query_truncated"] = True
        query = raw["query"]
    # force_infer is a cost bomb if public — only honor with admin secret
    if isinstance(raw, dict) and raw.get("force_infer"):
        admin = os.environ.get("ADMIN_SECRET") or ""
        got = req.headers.get("X-Admin-Secret") or ""
        if not admin or got != admin:
            raw = dict(raw)
            raw["force_infer"] = False
            raw["_force_infer_denied"] = True
    return raw, query


def _edge_intent(query: str) -> str:
    q = query.strip().lower()
    weather_keys = (
        "weather", "rain", "temperature", "forecast", "climate",
        "हवामान", "पाऊस", "तापमान", "अंदाज", "आठवड्याचा", "आठवडा",
    )
    if any(k in q for k in weather_keys):
        agri_dose = ("डोस", "फवारणी", "खत", "रोग", "कीड", "dose", "spray")
        pure = any(k in q for k in ("हवामान", "weather", "forecast", "आठवड", "पाऊस"))
        if not (any(c in q for c in agri_dose) and not pure):
            return "weather"
    # Identity: "who developed you", "you developed", "who built", founder, etc.
    identity_keys = (
        "who developed", "who built", "who created", "who made",
        "you developed", "developed you", "built you", "created you",
        "founder", "dipak", "diptech", "about company", "about ai krushi",
        "कोणी बनवले", "संस्थापक", "तुम्हाला कोणी", "developer",
    )
    if any(k in q for k in identity_keys):
        return "identity"
    if any(k in q for k in ("hello", "hi", "namaste", "नमस्कार", "हॅलो", "हाय", "good morning", "good evening")):
        return "greeting"
    if any(k in q for k in ("scheme", "subsidy", "yojana", "योजना", "अनुदान", "pm kisan", "pmfby", "नमो", "महाडीबीटी", "mandi", "बाजार", "भाव", "apmc")):
        return "scheme"
    agri = (
        "पिक", "खत", "कीड", "रोग", "फवारणी", "कापूस", "कापस", "सोयाबीन", "सोयाबिन", "ऊस", "कांदा",
        "ठिबक", "सिंचन", "लागवड", "वांगी", "अळी", "तण", "पाणी", "तास", "dose", "spray",
        "crop", "soil", "fertilizer", "bollworm", "बोंड", "drip", "irrigation", "pesticide"
    )
    if any(k in q for k in agri):
        return "agri"
    return "agri" if any(w in q for w in ("तास", "पाणी", "खर्च", "कीड")) else "general"


def _identity_payload() -> dict:
    answer = (
        "AI Krushi Mitra is developed by DipTech AI (Pimpri-Chinchwad, Pune 411003). "
        "Founder & CEO: Dipak Harane. Model: KrushiVerseAI Mini v3 — 18.12M Pro Premium."
    )
    return {
        "answer": answer,
        "answer_clean": answer,
        "premium": {
            "title": "🏢 AI Krushi Mitra — Corporate Identity",
            "direct_answer": answer,
            "type": "identity",
            "sections": [
                {
                    "title": "Founder",
                    "content": "Dipak Harane — Founder & CEO, DipTech AI Pune",
                    "color": "green",
                    "icon": "👤",
                },
                {
                    "title": "Company",
                    "content": "DipTech AI · Pimpri-Chinchwad, Pune 411003",
                    "color": "blue",
                    "icon": "🏢",
                },
                {
                    "title": "Product",
                    "content": "AI Krushi Mitra · Marathi-first agri chat · chat.aikrushimitra.in",
                    "color": "green",
                    "icon": "🌿",
                },
            ],
            "reference": "DipTech AI Corporate Records · Pune 411003",
            "raw_clean": answer,
            "meta": {
                "intent": "identity",
                "confidence": 0.99,
                "latency_ms": 5,
                "latency_class": "fast",
                "cache_hit": True,
                "device": "edge-cache",
                "mode": "identity_cache",
                "neural": False,
                "model_name": "node-fast-path",
            },
        },
        "latency_ms": 5,
        "mode": "identity_cache",
        "gen_tokens": 60,
        "think": "Edge identity cache: Dipak Harane / DipTech AI Pune",
    }


def _greeting_payload() -> dict:
    answer = (
        "नमस्कार शेतकरी बंधूंनो! मी AI Krushi Mitra आहे. "
        "पिकांवरील रोग, खत, हवामान आणि योजना यासाठी विचारा."
    )
    return {
        "answer": answer,
        "answer_clean": answer,
        "premium": {
            "title": "💬 नमस्कार! AI Krushi Mitra",
            "direct_answer": answer,
            "type": "greeting",
            "sections": [
                {
                    "title": "🌾 मदत कशासाठी?",
                    "content": "1. कीड/रोग व फवारणी\n2. खत व सिंचन\n3. हवामान अंदाज\n4. शासकीय योजना",
                    "color": "green",
                    "icon": "💡",
                }
            ],
            "reference": "AI Krushi Mitra Help Desk",
            "raw_clean": answer,
            "meta": {
                "intent": "greeting",
                "confidence": 0.95,
                "latency_ms": 8,
                "latency_class": "fast",
                "cache_hit": True,
                "device": "edge-cache",
                "mode": "greeting_cache",
                "neural": False,
                "model_name": "node-fast-path",
            },
        },
        "latency_ms": 8,
        "mode": "greeting_cache",
        "gen_tokens": 40,
        "think": "Edge greeting cache",
    }


def _try_identity_greeting(req: https_fn.Request):
    """Serve identity/greeting without loading factory.server (avoids 500 on edge)."""
    _raw, query = _parse_chat_body(req)
    if not query:
        return None
    intent = _edge_intent(query)
    if intent == "identity":
        return _json_ok(_identity_payload(), "identity-edge-cache", req)
    if intent == "greeting":
        return _json_ok(_greeting_payload(), "greeting-edge-cache", req)
    return None


def _agri_knowledge_engine(query: str) -> Optional[dict]:
    raw_q = (query or "").strip()
    q = raw_q.lower()

    # 0) Sugarcane clay irrigation (q034) — must beat neural garbage
    if "ऊस" in raw_q and any(k in raw_q for k in ("पाणी", "सिंचन", "चिकण", "दिवस")):
        answer = (
            "💧 **ऊस पाणी व्यवस्थापन (चिकण मातीत)**:\n"
            "• **पाणी अंतर:** चिकण / भारी मातीत पाणी **12 ते 15 दिवसांनी** द्यावे.\n"
            "• **काळजी:** पिकात पाणी साचू देऊ नये; वाफसा तपासून हलके सिंचन करावे.\n"
            "• हलकी मातीत अंतर कमी (अधिक वारंवार) ठेवावे."
        )
        return {
            "answer": answer,
            "answer_clean": answer,
            "premium": {
                "title": "💧 ऊस सिंचन — चिकण माती",
                "direct_answer": answer,
                "type": "agri",
                "sections": [
                    {
                        "title": "पाणी अंतर",
                        "content": "चिकण मातीत 12–15 दिवसांनी पाणी; पाणी साचू देऊ नये.",
                        "color": "green",
                        "icon": "💧",
                    }
                ],
                "reference": "ICAR / MPKV sugarcane package of practices",
                "meta": {
                    "intent": "agri",
                    "confidence": 0.95,
                    "latency_ms": 10,
                    "latency_class": "fast",
                    "cache_hit": True,
                    "device": "agri-expert-engine",
                    "mode": "sugarcane_clay_irrigation",
                    "neural": False,
                    "model_name": "edge-agri-card",
                },
            },
            "latency_ms": 10,
            "mode": "sugarcane_clay_irrigation",
            "neural_used": False,
            "think": "Scripted sugarcane clay irrigation card (q034)",
        }

    # 1) Organic Pesticides / Bio-control (जैविक कीटकनाशक)
    if any(k in q for k in ("जैविक", "सेंद्रिय", "bio", "organic")) or (any(k in q for k in ("कीटकनाशक", "कीड", "पर्याय")) and any(k in q for k in ("पर्याय", "उपाय", "नियंत्रण"))):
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
        return {
            "answer": answer,
            "answer_clean": answer,
            "premium": {
                "title": "🌿 जैविक व सेंद्रिय कीटकनाशक मार्गदर्शक",
                "direct_answer": answer,
                "type": "agri",
                "sections": [
                    {
                        "title": "1. निंबोळी अर्क ५% / नीम तेल",
                        "content": "डोस: ५० मिली/१० ली पाणी. रसशोषक कीड व बोंड अळीसाठी प्रभावी.",
                        "color": "green",
                        "icon": "🍃",
                    },
                    {
                        "title": "2. दशपर्णी अर्क",
                        "content": "डोस: १०० मिली/१० ली पाणी. सेंद्रिय अळी व कीड नियंत्रण.",
                        "color": "amber",
                        "icon": "🧪",
                    },
                    {
                        "title": "3. बीटी (Bt) व बेव्हिरिया बॅसियाना",
                        "content": "डोस: १५-२० ग्रॅम/१० ली. सेंद्रिय अळी नियंत्रणासाठी जैविक बुरशी.",
                        "color": "blue",
                        "icon": "🛡️",
                    },
                ],
                "reference": "ICAR / MPKV Rahuri Organic Farming Protocol",
                "meta": {
                    "intent": "agri",
                    "confidence": 0.92,
                    "latency_ms": 12,
                    "latency_class": "fast",
                    "cache_hit": True,
                    "device": "agri-expert-engine",
                    "mode": "bio_control_expert",
                    "neural": False,
                    "model_name": "edge-agri-card",
                },
            },
            "latency_ms": 12,
            "mode": "bio_control_expert",
            "neural_used": False,
            "think": "Agronomic expert bio-pesticide advisory match",
        }

    # 2) Estimated Cost Per Acre (प्रति एकर खर्च / बजेट)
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
        return {
            "answer": answer,
            "answer_clean": answer,
            "premium": {
                "title": f"💰 {crop_name} प्रति एकर अंदाजपत्रक व खर्च",
                "direct_answer": answer,
                "type": "agri",
                "sections": [
                    {
                        "title": "एकूण अंदाजे खर्च",
                        "content": f"अंदाजे {total_range}",
                        "color": "amber",
                        "icon": "💵",
                    },
                    {
                        "title": "खर्च बचत टिप",
                        "content": "माती परीक्षणानुसार खत डोस दिल्यास ₹२,५००/एकर खत खर्च वाचतो.",
                        "color": "green",
                        "icon": "💡",
                    },
                ],
                "reference": "MPKV Krushi Vidyapeeth Costing Estimates",
                "meta": {
                    "intent": "agri",
                    "confidence": 0.90,
                    "latency_ms": 10,
                    "latency_class": "fast",
                    "cache_hit": True,
                    "device": "agri-cost-engine",
                    "mode": "farm_cost_expert",
                    "neural": False,
                    "model_name": "edge-agri-card",
                },
            },
            "latency_ms": 10,
            "mode": "farm_cost_expert",
            "neural_used": False,
            "think": "Agronomic expert cost budget advisory match",
        }

    return None


def _safe_fallback_payload(query: str, err: str = "") -> dict:
    hit = _agri_knowledge_engine(query)
    if hit is not None:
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


# Allowed browser origins for chat product (no wildcard CORS).
_ALLOWED_ORIGINS = {
    "https://chat.aikrushimitra.in",
    "https://www.aikrushimitra.in",
    "https://aikrushimitra.in",
    "https://aikrushimitra-chat.web.app",
    "https://aikrushimitrav1.web.app",
    "https://aikrushimitrav1.firebaseapp.com",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
}

# Simple per-instance rate limit (best-effort; resets on cold start).
_RATE: Dict[str, list] = {}
_RATE_WINDOW_SEC = 60
_RATE_MAX = 30  # chat POSTs per IP per minute


def _client_ip(req: https_fn.Request) -> str:
    xff = (req.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return xff or (req.remote_addr or "unknown")


def _rate_limited(req: https_fn.Request) -> bool:
    """Return True if over limit (should reject)."""
    import time as _time

    ip = _client_ip(req)
    now = _time.time()
    bucket = _RATE.setdefault(ip, [])
    _RATE[ip] = [t for t in bucket if now - t < _RATE_WINDOW_SEC]
    if len(_RATE[ip]) >= _RATE_MAX:
        return True
    _RATE[ip].append(now)
    return False


def _cors_origin(req: Optional[https_fn.Request] = None) -> str:
    if req is None:
        return "https://chat.aikrushimitra.in"
    origin = (req.headers.get("Origin") or "").strip()
    if origin in _ALLOWED_ORIGINS:
        return origin
    # Same-origin Hosting rewrites often omit Origin — allow product host only via empty
    return "https://chat.aikrushimitra.in"


def _json_ok(
    payload: dict,
    path_header: str,
    req: Optional[https_fn.Request] = None,
    status: int = 200,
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


def _is_degenerate_neural_answer(text: str) -> bool:
    """Detect collapsed / English filler generations that must not reach farmers."""
    t = (text or "").strip()
    if len(t) < 12:
        return True
    low = t.lower()
    # Known collapse tokens from weak 18M CPU decode
    bad_hits = sum(
        1
        for w in (
            "suitable",
            " major ",
            "elongated",
            "shoestring",
            "boron suitable",
            "conse ",
            "category boron",
            "minerमाती",
            "all suitable",
        )
        if w in low or w.strip() in low
    )
    if bad_hits >= 2:
        return True
    if low.count("suitable") >= 3:
        return True
    # High English token density with almost no Devanagari digits/advice
    import re as _re

    dev = len(_re.findall(r"[\u0900-\u097F]", t))
    eng_words = len(_re.findall(r"\b[a-zA-Z]{4,}\b", t))
    if eng_words >= 8 and dev < 20:
        return True
    # Extreme repetition of short tokens
    tokens = _re.findall(r"[\u0900-\u097Fa-zA-Z0-9]+", t)
    if len(tokens) >= 12:
        from collections import Counter

        c = Counter(tokens)
        top_n, top_c = c.most_common(1)[0]
        if top_c >= 6 and len(top_n) <= 12:
            return True
    return False


def _try_live_weather(req: https_fn.Request):
    """Live Open-Meteo only — never static weather RAG."""
    raw, query = _parse_chat_body(req)
    if not query:
        return None
    try:
        from factory.weather_service import is_weather_query, build_weather_chat_response
    except Exception as e:
        print(f"weather import failed: {e}", flush=True)
        return None
    if not is_weather_query(query):
        return None
    try:
        payload = build_weather_chat_response(
            query,
            lat=raw.get("lat"),
            lon=raw.get("lon"),
            city=raw.get("city"),
            profile_city=raw.get("profile_city") or raw.get("city"),
        )
        return _json_ok(payload, "open-meteo-live", req)
    except Exception as e:
        print(f"weather live path error: {e}", flush=True)
        return None


def _try_product_skill_anchors(req: https_fn.Request):
    """Phase F skill cards (stemmer/irrigation/IPM/SRI/FAW/…) — no torch weights."""
    _raw, query = _parse_chat_body(req)
    if not query:
        return None
    intent = _edge_intent(query)
    if intent in ("weather", "identity", "greeting"):
        return None
    try:
        from factory.product_anchors import skill_chat_payload

        hit = skill_chat_payload(query)
        if hit is not None:
            return _json_ok(hit, "phase-f-skill-anchor", req)
    except Exception as e:
        print(f"product_anchors failed: {e}", flush=True)
    return None


def _try_agri_scripted(req: https_fn.Request):
    """High-precision scripted agri cards (sugarcane clay, etc.)."""
    _raw, query = _parse_chat_body(req)
    if not query:
        return None
    intent = _edge_intent(query)
    if intent in ("weather", "identity", "greeting"):
        return None
    hit = _agri_knowledge_engine(query)
    if hit is not None:
        return _json_ok(hit, "agri-expert-engine", req)
    return None


def _try_flagship_rag(req: https_fn.Request):
    """
    Scheme / agri / general JSON RAG (no vector DB).
    Skips weather (handled by live API) and identity/greeting (server caches).
    """
    raw, query = _parse_chat_body(req)
    if not query:
        return None
    intent = _edge_intent(query)
    if intent in ("weather", "identity", "greeting"):
        return None

    try:
        from factory.rag.flagship_rag import rag_chat_response
    except Exception as e:
        print(f"rag import failed: {e}", flush=True)
        return None

    route = "auto"
    min_score = 1.5
    if intent == "scheme":
        route, min_score = "scheme", 1.2
    elif intent == "agri":
        route, min_score = "agri", 1.5
    elif intent == "general":
        route, min_score = "general", 1.8

    try:
        hit = rag_chat_response(query, route=route, min_score=min_score)
        if hit:
            return _json_ok(hit, f"flagship-rag-{hit.get('mode', route)}", req)
    except Exception as e:
        print(f"rag path error: {e}", flush=True)

    try:
        hit = rag_chat_response(query, route="auto", min_score=0.8)
        if hit:
            return _json_ok(hit, "flagship-rag-soft", req)
    except Exception as e:
        print(f"rag soft path error: {e}", flush=True)

    return None


def _try_python_neural_infer(req: https_fn.Request):
    """Optional proxy to krushi-infer — LAST RESORT only (cost + quality).

    Default: only when client sends force_infer=true OR env NEURAL_DEFAULT=1.
    Rejects degenerate generations and returns None so caller can fall back.
    """
    infer_url = os.environ.get("PYTHON_INFER_URL", "").rstrip("/")
    if not infer_url:
        return None
    raw, query = _parse_chat_body(req)
    if not query:
        return None
    intent = _edge_intent(query)
    force_infer = bool(raw.get("force_infer")) if isinstance(raw, dict) else False
    neural_default = str(os.environ.get("NEURAL_DEFAULT", "0")).lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    if not force_infer and not neural_default:
        return None
    if intent not in ("agri", "scheme", "general") and not force_infer:
        return None

    internal_key = os.environ.get("INTERNAL_KEY") or ""
    if not internal_key or "changeme" in internal_key:
        print("neural proxy skipped: INTERNAL_KEY missing/placeholder", flush=True)
        return None

    headers = {
        "Content-Type": "application/json",
        "X-Internal-Key": internal_key,
    }
    max_tokens = 200
    if isinstance(raw, dict) and raw.get("max_tokens"):
        try:
            max_tokens = max(64, min(384, int(raw.get("max_tokens"))))
        except Exception:
            max_tokens = 200
    payload = {
        "query": query,
        "max_tokens": max_tokens,
        "force_neural": True,
    }
    if isinstance(raw, dict) and isinstance(raw.get("history"), list):
        payload["history"] = raw["history"]

    try:
        import urllib.request

        req_data = json.dumps(payload).encode("utf-8")
        url = f"{infer_url}/infer"
        http_req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        with urllib.request.urlopen(http_req, timeout=45) as resp:
            if resp.status != 200:
                return None
            body = json.loads(resp.read().decode("utf-8"))
            ans = _answer_text_from_payload(body)
            if _is_degenerate_neural_answer(ans):
                print(
                    f"neural degenerate rejected (len={len(ans)}): {ans[:80]!r}",
                    flush=True,
                )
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
        print(f"python neural infer proxy failed (falling back): {e}", flush=True)

    return None


options.set_global_options(region="asia-south1")


@https_fn.on_request(
    memory=options.MemoryOption.GB_1,
    cpu=1,
    timeout_sec=60,
    concurrency=20,  # cost: less parallel burst than 50
    max_instances=3,
    min_instances=0,
    region="asia-south1",
)
def api(req: https_fn.Request) -> https_fn.Response:
    # Debug endpoint locked down (admin secret required)
    if req.path in ["/debug", "/api/debug"]:
        admin = os.environ.get("ADMIN_SECRET") or ""
        got = req.headers.get("X-Admin-Secret") or ""
        if not admin or got != admin:
            return _json_ok({"error": "forbidden"}, "debug-forbidden", req, status=403)
        return _json_ok(
            {
                "req_path": req.path,
                "neural_default": os.environ.get("NEURAL_DEFAULT", "0"),
                "has_infer_url": bool(os.environ.get("PYTHON_INFER_URL")),
                "region": "asia-south1",
            },
            "debug-ok",
            req,
        )

    if req.path in [
        "/",
        "/health",
        "/healthz",
        "/api/health",
        "/api/healthz",
        "/_ah/health",
        "/_stcore/health",
    ]:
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

    # Rate limit chat POSTs (cost / abuse protection)
    if req.method == "POST" and (req.path or "").startswith("/api/"):
        if _rate_limited(req):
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

    # Reject empty / non-chat POSTs early (cost)
    if req.method == "POST" and (req.path or "").rstrip("/").endswith("chat"):
        raw0, q0 = _parse_chat_body(req)
        if not q0:
            return _json_ok(
                {"error": "empty_query", "answer": "कृपया प्रश्न लिहा.", "answer_clean": "कृपया प्रश्न लिहा."},
                "empty-query",
                req,
                status=400,
            )

    # 1) Live Open-Meteo weather
    wx = _try_live_weather(req)
    if wx is not None:
        return wx

    # 2) Identity / greeting edge cache
    ig = _try_identity_greeting(req)
    if ig is not None:
        # re-wrap with CORS from this request
        if ig.status_code == 200:
            try:
                data = json.loads(ig.get_data(as_text=True) or "{}")
                return _json_ok(data, ig.headers.get("X-Chat-Path") or "identity-edge-cache", req)
            except Exception:
                pass
        return ig

    # 3) Phase F skill anchors FIRST (quality + cost)
    skill = _try_product_skill_anchors(req)
    if skill is not None:
        return skill

    # 4) Scripted agri cards (sugarcane clay, bio, cost, …)
    scripted = _try_agri_scripted(req)
    if scripted is not None:
        return scripted

    # 5) Flagship JSON RAG (skip when admin force_infer — intentional neural test only)
    raw_for_force, _ = _parse_chat_body(req)
    admin_force = bool(isinstance(raw_for_force, dict) and raw_for_force.get("force_infer"))
    if not admin_force:
        rag = _try_flagship_rag(req)
        if rag is not None:
            return rag

    # 6) Neural LAST (admin force_infer or NEURAL_DEFAULT=1) + quality gate
    neural = _try_python_neural_infer(req)
    if neural is not None:
        return neural

    # 7) Safe fallback — never factory.server on edge (OOM / missing weights)
    raw_q = ""
    try:
        _, raw_q = _parse_chat_body(req)
        raw_q = raw_q or ""
    except Exception:
        pass
    return _json_ok(_safe_fallback_payload(raw_q, "no_edge_match"), "edge-safe-fallback", req)
