# Firebase Functions Gen 2 - AI Krushi Mitra v8.2.0 - Fixed for Maharashtra
from firebase_functions import https_fn, options
from firebase_admin import initialize_app
import json
import sys
from pathlib import Path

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

# Global cache - survives warm invocations
_client = None


def get_client():
    global _client
    if _client is None:
        from factory.server import app
        from fastapi.testclient import TestClient
        # raise_server_exceptions=False prevents health check crash
        _client = TestClient(app, raise_server_exceptions=False)
    return _client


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
        "पिक", "खत", "कीड", "रोग", "फवारणी", "कापूस", "सोयाबीन", "ऊस", "कांदा",
        "crop", "soil", "fertilizer", "spray", "dose", "bollworm", "बोंड",
    )
    if any(k in q for k in agri):
        return "agri"
    return "general"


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
        return _json_ok(_identity_payload(), "identity-edge-cache")
    if intent == "greeting":
        return _json_ok(_greeting_payload(), "greeting-edge-cache")
    return None


def _safe_fallback_payload(query: str, err: str = "") -> dict:
    answer = (
        "माफ करा — पूर्ण neural मॉडेल या क्षणी उपलब्ध नाही. "
        "हवामान, योजना, पिक/कीड डोस किंवा «who developed you» विचारा — "
        "हे जलद मार्गाने उत्तर मिळतात."
    )
    if err:
        answer += f"\n(tech: {err[:80]})"
    return {
        "answer": answer,
        "answer_clean": answer,
        "premium": {
            "title": "⚡ Fast paths available",
            "direct_answer": answer,
            "type": "general",
            "sections": [
                {
                    "title": "Try",
                    "content": "• who developed you\n• नमो शेतकरी योजना\n• कापूस बोंड अळी डोस\n• या आठवड्याचा हवामान अंदाज",
                    "color": "blue",
                    "icon": "💡",
                }
            ],
            "reference": "Edge fallback (neural offline)",
            "raw_clean": answer,
            "meta": {
                "intent": "general",
                "confidence": 0.5,
                "latency_ms": 10,
                "latency_class": "fast",
                "cache_hit": False,
                "device": "edge-fallback",
                "mode": "edge_fallback",
                "neural": False,
                "model_name": "edge-fallback",
            },
        },
        "latency_ms": 10,
        "mode": "edge_fallback",
        "think": f"factory.server unavailable: {err[:120]}",
    }


def _json_ok(payload: dict, path_header: str) -> https_fn.Response:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return https_fn.Response(
        body,
        status=200,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Access-Control-Allow-Origin": "*",
            "X-Chat-Path": path_header,
            "X-Region": "asia-south1",
        },
    )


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
        return _json_ok(payload, "open-meteo-live")
    except Exception as e:
        print(f"weather live path error: {e}", flush=True)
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
    min_score = 2.5
    if intent == "scheme":
        route, min_score = "scheme", 2.0
    elif intent == "agri":
        route, min_score = "agri", 2.8
    elif intent == "general":
        route, min_score = "general", 3.2

    try:
        hit = rag_chat_response(query, route=route, min_score=min_score)
        if hit:
            return _json_ok(hit, f"flagship-rag-{hit.get('mode', route)}")
    except Exception as e:
        print(f"rag path error: {e}", flush=True)
    return None


options.set_global_options(region="asia-south1")


@https_fn.on_request(
    memory=options.MemoryOption.GB_1,
    cpu=1,
    timeout_sec=30,
    concurrency=50,
    max_instances=3,
    min_instances=0,
    region="asia-south1",
)
def api(req: https_fn.Request) -> https_fn.Response:
    if req.path in ["/debug", "/api/debug"]:
        client = get_client()
        from factory.server import app

        routes = [getattr(r, "path", str(r)) for r in app.routes]
        return https_fn.Response(
            json.dumps(
                {
                    "req_path": req.path,
                    "req_url": getattr(req, "url", ""),
                    "routes": routes,
                }
            ).encode(),
            status=200,
            headers={"Content-Type": "application/json"},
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
            headers={"Content-Type": "application/json"},
        )

    if req.method == "OPTIONS":
        return https_fn.Response(
            b"",
            status=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Requested-With, X-App-Check",
                "Access-Control-Max-Age": "86400",
            },
        )

    # 1) Live Open-Meteo weather (never static RAG)
    wx = _try_live_weather(req)
    if wx is not None:
        return wx

    # 2) Identity / greeting edge cache (do NOT require factory.server)
    ig = _try_identity_greeting(req)
    if ig is not None:
        return ig

    # 3) Flagship JSON RAG for scheme/agri/general (speed path)
    rag = _try_flagship_rag(req)
    if rag is not None:
        return rag

    # 4) Optional full factory.server (may be absent on slim edge package)
    path = req.path or "/"
    qs = req.query_string.decode() if req.query_string else ""
    if qs:
        path = f"{path}?{qs}"

    hop_by_hop = {
        "host",
        "content-length",
        "content-encoding",
        "transfer-encoding",
        "connection",
    }
    headers = {k: v for k, v in req.headers.items() if k.lower() not in hop_by_hop}
    body = req.get_data() or None
    if req.method == "GET":
        body = None

    try:
        client = get_client()
        res = client.request(req.method, path, headers=headers, content=body)
        # If backend itself returns 5xx, convert to friendly JSON for chat UI
        if res.status_code >= 500:
            raw_q = ""
            try:
                raw_q = str((json.loads(body or b"{}") or {}).get("query") or "")
            except Exception:
                pass
            return _json_ok(
                _safe_fallback_payload(raw_q, f"upstream {res.status_code}"),
                "edge-fallback-5xx",
            )
        resp_headers = {k: v for k, v in res.headers.items() if k.lower() not in hop_by_hop}
        resp_headers["Access-Control-Allow-Origin"] = "*"
        resp_headers["X-Region"] = "asia-south1"
        return https_fn.Response(res.content, status=res.status_code, headers=resp_headers)
    except Exception as e:
        print(f"API error {req.path}: {e}", flush=True)
        raw_q = ""
        try:
            _, raw_q = _parse_chat_body(req)
            raw_q = raw_q or ""
        except Exception:
            pass
        # Never bubble Flask/Werkzeug 500 HTML to the chat UI
        return _json_ok(_safe_fallback_payload(raw_q, str(e)), "edge-fallback-exception")
