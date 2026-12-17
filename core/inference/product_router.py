"""Phase A product intent router for KrushiVerse AI.

Policy (product surface):
  - weather      → realtime API only (never neural invented temps)
  - greeting     → deterministic brand router (~10% train surface)
  - thanks       → deterministic router
  - identity     → deterministic brand router (DipTech / Dipak Harane)
  - agri         → local neural checkpoint ONLY (force_neural)
  - scheme       → treated as agri domain for neural (facts may use RAG later)
  - other        → polite out-of-domain router (no fake agri)

This module is the single source of truth for route decisions used by
StandaloneModelGenerator, AgriChatService, mini_bridge, and factory server.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal, Optional

ProductIntent = Literal[
    "weather",
    "greeting",
    "thanks",
    "identity",
    "agri",
    "scheme",
    "other",
]

RouteKind = Literal[
    "realtime_weather",
    "brand_router",
    "neural_agri",
    "out_of_domain",
]

_GREET_RE = re.compile(
    r"^\s*(?:hi|hello|hey|yo|sup|नमस्कार|नमस्ते|शुभ\s*प्रभात|good\s*morning|good\s*evening|हॅलो|हाय)\b",
    re.I,
)
_THANKS_RE = re.compile(r"\b(?:thanks|thank\s*you|धन्यवाद|आभारी\s*आहे|thankyou)\b", re.I)
_IDENTITY_RE = re.compile(
    r"(?:"
    r"who\s+(?:developed|built|created|made)\s*(?:you|u)?|"
    r"(?:you|u)\s+(?:developed|built|created|made)|"
    r"who\s+are\s+you|your\s+name|about\s+(?:you|company|ai\s*krushi)|"
    r"founder|ceo|creator|developer|dipak|harane|diptech|"
    r"दीपक|हरणे|कोणी\s*बनवले|संस्थापक|तुम्हाला\s*कोणी|तुझे\s*नाव|तुझं\s*नाव|"
    r"identity|who\s+made"
    r")",
    re.I,
)

# Pure weather signals (NO bare city names — city alone is not weather)
_WEATHER_CORE_RE = re.compile(
    r"(?:"
    r"\bweather\b|\bforecast\b|\bclimate\b|\brain\b|\btemperature\b|\bhumidity\b|"
    r"हवामान|पाऊस|तापमान|आर्द्रता|वातावरण|हवामान\s*अंदाज|पावसाचा\s*अंदाज|आठवड्याचा\s*हवामान|आठवडा\s*हवामान|"
    r"पावसाची|पाऊस\s*किती|weekly\s*weather|monsoon|मान्सून|गारा|ढग|"
    r"मौसम|बारिश|पूर्वानुमान|गर्मी|ठंड|बरसात|वर्षा|ओले|बादल"
    r")",
    re.I,
)

_AGRI_DOSE_RE = re.compile(
    r"(?:"
    r"डोस|फवारणी|खत|रोग|कीड|अळी|dose|spray|fertilizer|"
    r"बियाणे|पेरणी|सिंचन|निंबोळी|HaNPV|ट्रायकोडर्मा|योजना|अनुदान|"
    r"खाद|छिड़काव|दवा|दवाई|सिंचाई|इलाज|रोकथाम|उपचार|कीटनाशक|इल्ली|कीट|बीमारी"
    r")",
    re.I,
)

_AGRI_CORE_RE = re.compile(
    r"(?:"
    r"पिक|पीक|शेती|कृषी|krushi|kheti|फसल|किसान|खेती|"
    r"खत|fertiliz|युरिया|urea|DAP|NPK|खाद|"
    r"पाणी|सिंचन|irrigat|ठिबक|drip|सिंचाई|पानी|"
    r"कीड|किड|अळी|pest|रोग|disease|कीट|इल्ली|सफेद मक्खी|बीमारी|"
    r"बियाणे|seed|पेरणी|sowing|लागवड|बुवाई|"
    r"काढणी|harvest|साठवण|मंडी|mandi|बाजार|market|"
    r"योजना|scheme|अनुदान|subsidy|विमा|PMFBY|"
    r"कापूस|cotton|कपास|सोयाबीन|soybean|कांदा|onion|प्याज|गहू|wheat|गेहूं|"
    r"भात|rice|धान|चावल|तीळ|sesame|मूग|ऊस|sugarcane|गन्ना|द्राक्ष|grapes|अंगूर|"
    r"टोमॅटो|tomato|टमाटर|डाळिंब|pomegranate|अनार|मका|maize|मक्का|ज्वारी|jowar|"
    r"बाजरी|सूर्यफूल|आले|अदरक|हळद|हल्दी|केळी|केला|मिरची|मिर्च|आंबा|आम|भुईमूग|मूंगफली|चना|हरभरा|"
    r"किलो|ग्रॅम|मिली|ml|फवार|spray|dose|प्रमाण"
    r")",
    re.I,
)

_SCHEME_RE = re.compile(
    r"(?:scheme|subsidy|yojana|योजना|अनुदान|pm[- ]?kisan|pmfby|नमो|महाडीबीटी)",
    re.I,
)

_FINANCE_ONLY_RE = re.compile(
    r"(?:खर्च|उत्पन्न|सबसिडी|अनुदान|दर|भाव|रक्कम|बजेट|एकरी)",
    re.I,
)


@dataclass(frozen=True)
class RouteDecision:
    intent: ProductIntent
    route: RouteKind
    confidence: float
    force_neural: bool
    use_realtime_weather: bool
    use_brand_router: bool
    reason: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "route": self.route,
            "confidence": self.confidence,
            "force_neural": self.force_neural,
            "use_realtime_weather": self.use_realtime_weather,
            "use_brand_router": self.use_brand_router,
            "reason": self.reason,
        }


def is_pure_weather_query(query: str) -> bool:
    """True only for live weather asks — not agri dose, storage, or pest-risk queries."""
    q = (query or "").strip()
    if not q:
        return False
    ql = q.lower()
    if any(k in ql for k in ("साठवणूक", "साठवण", "चाळ", "storage", "cold room", "curing")):
        return False
    if not _WEATHER_CORE_RE.search(q):
        return False
    # Finance / subsidy without explicit weather → not weather
    if _FINANCE_ONLY_RE.search(q) and not any(
        k in ql for k in ("हवामान", "weather", "पाऊस", "तापमान", "forecast", "मौसम", "बारिश")
    ):
        return False
    # Pest-risk conditional or spray/dose primary without live forecast framing → agri
    if _AGRI_DOSE_RE.search(q) or any(k in ql for k in ("तुडतुडे", "वाढेल का", "उपाय")):
        pure = any(
            k in ql
            for k in ("हवामान अंदाज", "पाऊस अंदाज", "weather forecast", "weekly weather", "आठवड", "पाऊस किती", "पूर्वानुमान")
        )
        if not pure:
            return False
    return True


def classify_product_intent(query: str) -> ProductIntent:
    """Classify user query into product intents (Phase A policy)."""
    t = (query or "").strip()
    if not t:
        return "other"

    has_agri = bool(_AGRI_CORE_RE.search(t) or _AGRI_DOSE_RE.search(t))

    if not has_agri and not _WEATHER_CORE_RE.search(t):
        if _GREET_RE.search(t) and (len(t.split()) <= 4 or len(t) <= 12):
            return "greeting"
        if _THANKS_RE.search(t) and len(t.split()) <= 4:
            return "thanks"
        if _IDENTITY_RE.search(t):
            return "identity"

    if is_pure_weather_query(t):
        return "weather"
    if _SCHEME_RE.search(t) and not _AGRI_DOSE_RE.search(t):
        # scheme alone → still agri-domain knowledge; mark scheme for telemetry
        return "scheme"
    if has_agri or _SCHEME_RE.search(t):
        return "agri"
    # Short English smalltalk without agri → other
    if len(t.split()) <= 6 and not re.search(r"[\u0900-\u097F]{4,}", t):
        return "other"
    # Default Marathi/Hindi farmer questions often omit explicit crop words — treat as agri
    if re.search(r"[\u0900-\u097F]{4,}", t):
        return "agri"
    return "other"


def decide_route(query: str) -> RouteDecision:
    """Return routing decision for product chat surfaces."""
    intent = classify_product_intent(query)

    if intent == "weather":
        return RouteDecision(
            intent=intent,
            route="realtime_weather",
            confidence=0.95,
            force_neural=False,
            use_realtime_weather=True,
            use_brand_router=False,
            reason="weather_live_api_only",
        )
    if intent in ("greeting", "thanks", "identity"):
        return RouteDecision(
            intent=intent,
            route="brand_router",
            confidence=0.92 if intent != "thanks" else 0.90,
            force_neural=False,
            use_realtime_weather=False,
            use_brand_router=True,
            reason=f"brand_router_{intent}",
        )
    if intent in ("agri", "scheme"):
        return RouteDecision(
            intent="agri" if intent == "agri" else "scheme",
            route="neural_agri",
            confidence=0.88 if intent == "agri" else 0.86,
            force_neural=True,
            use_realtime_weather=False,
            use_brand_router=False,
            reason="agri_domain_neural_only",
        )
    return RouteDecision(
        intent="other",
        route="out_of_domain",
        confidence=0.75,
        force_neural=False,
        use_realtime_weather=False,
        use_brand_router=True,
        reason="out_of_domain_router",
    )


def apply_product_route(
    generator: Any,
    query: str,
    *,
    max_tokens: int = 250,
    temperature: float = 0.25,
    top_k: int = 30,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    city: Optional[str] = None,
    profile_city: Optional[str] = None,
    force_override: Optional[bool] = None,
    language: Optional[str] = None,
    rag_context: Optional[str] = None,
    session_id: Optional[str] = None,
) -> dict[str, Any]:
    """Execute Phase A routing against StandaloneModelGenerator (+ weather service).

    force_override:
      - True  → always neural (eval harness only)
      - False → always allow routers
      - None  → follow product policy
    """
    decision = decide_route(query)
    from core.inference.language_policy import resolve_response_language
    language = resolve_response_language(query, language)

    # Eval / debug override
    if force_override is True:
        res = generator.generate_chat_response(
            query,
            max_tokens=max_tokens,
            temperature=temperature,
            top_k=top_k,
            force_neural=True,
            language=language,
            **({"rag_context": rag_context} if rag_context else {}),
        )
        res["product_route"] = {
            **decision.as_dict(),
            "route": "neural_agri",
            "reason": "force_override_neural",
            "override": True,
        }
        return res

    if decision.use_realtime_weather:
        try:
            from factory.weather_service import build_weather_chat_response

            wx = build_weather_chat_response(
                query,
                lat=lat,
                lon=lon,
                city=city,
                profile_city=profile_city,
                language=language,
            )
            answer = (
                wx.get("answer")
                or wx.get("answer_clean")
                or (wx.get("premium") or {}).get("direct_answer")
                or ""
            )
            return {
                "query": query,
                "answer": answer,
                "think": "Phase A: realtime weather via Open-Meteo (no neural).",
                "formatted_response": f"<answer>\n{answer}\n</answer>",
                "latency_ms": int(wx.get("latency_ms") or 0),
                "device": "api",
                "gen_tokens": 0,
                "mode": "product_router:realtime_weather",
                "intent": "weather",
                "neural_used": False,
                "checkpoint_loaded": getattr(generator, "ckpt_loaded", ""),
                "product_route": decision.as_dict(),
                "weather_payload": wx,
            }
        except Exception as exc:
            # Soft fail — never invent weather with neural
            fallback = {"mr": "हवामान सेवा सध्या उपलब्ध नाही. कृपया शहरासह पुन्हा विचारा.",
                        "hi": "मौसम सेवा अभी उपलब्ध नहीं है। कृपया शहर के साथ फिर पूछें।",
                        "en": "Weather service is currently unavailable. Please try again with your city."}[language]
            return {
                "query": query,
                "answer": fallback,
                "think": f"Weather API error: {exc}",
                "formatted_response": f"<answer>\n{fallback}\n</answer>",
                "latency_ms": 15,
                "device": "api",
                "gen_tokens": 0,
                "mode": "product_router:weather_error",
                "intent": "weather",
                "neural_used": False,
                "checkpoint_loaded": getattr(generator, "ckpt_loaded", ""),
                "product_route": {**decision.as_dict(), "reason": f"weather_error:{exc}"},
            }

    if decision.route == "neural_agri":
        eff_rag_ctx = rag_context
        rag_meta: dict[str, Any] = {}
        if eff_rag_ctx is None:
            try:
                from core.inference.grounded_rag import build_grounded_context

                sess_prof: dict[str, Any] = {}
                if profile_city or city:
                    sess_prof["location"] = profile_city or city
                if session_id:
                    try:
                        from products.farmer.llm.memory_store import user_memory_store

                        mem = user_memory_store.get_or_create_session(session_id)
                        sess_prof = {
                            "location": profile_city or city or mem.location,
                            "acres": mem.acres,
                            "crops": list(mem.primary_crops),
                            "last_vision_diagnosis": mem.last_vision_diagnosis,
                        }
                        prof_txt = user_memory_store.build_memory_context_prompt(session_id)
                    except Exception:
                        prof_txt = ""
                else:
                    prof_txt = ""
                pref_l = language if language in ("en", "hi", "mr") else None
                rag_meta = build_grounded_context(
                    query,
                    top_k=3,
                    prefer_lang=pref_l,
                    log_gaps=True,
                    session_profile=sess_prof or None,
                )
                built_ctx = rag_meta.get("context_text") or ""
                if built_ctx and prof_txt:
                    eff_rag_ctx = f"{built_ctx}\n{prof_txt}"
                elif built_ctx:
                    eff_rag_ctx = built_ctx
                elif prof_txt:
                    eff_rag_ctx = prof_txt
            except Exception:
                eff_rag_ctx = rag_context

        res = generator.generate_chat_response(
            query,
            max_tokens=max_tokens,
            temperature=temperature,
            top_k=top_k,
            force_neural=True,
            language=language,
            **({"rag_context": eff_rag_ctx} if eff_rag_ctx else {}),
        )
        res["product_route"] = decision.as_dict()
        res["mode"] = res.get("mode") or ("rag_neural_agri" if eff_rag_ctx else "neural_agri")
        res["intent"] = decision.intent
        if rag_meta:
            res["citations"] = rag_meta.get("citations") or []
            res["tools_used"] = rag_meta.get("tools_used") or []
            res["low_confidence"] = bool(rag_meta.get("low_confidence"))
        if session_id:
            try:
                from products.farmer.llm.memory_store import user_memory_store

                user_memory_store.update_session(
                    session_id,
                    query=query,
                    location=profile_city or city,
                    response_summary=str(res.get("answer") or "")[:220],
                )
            except Exception:
                pass
        return res

    # brand_router / out_of_domain → use generator router path (force_neural=False)
    res = generator.generate_chat_response(
        query,
        max_tokens=min(max_tokens, 80),
        temperature=temperature,
        top_k=top_k,
        force_neural=False,
        language=language,
    )
    # If generator still went neural on identity, that's ok; tag product route
    res["product_route"] = decision.as_dict()
    if not res.get("mode", "").startswith("chat_router") and decision.use_brand_router:
        # Prefer explicit router_response for brand intents
        from core.inference.standalone_generator import router_response

        rr = router_response(query, decision.intent if decision.intent != "other" else "other", language=language)
        res["answer"] = rr["answer"]
        res["think"] = rr["think"]
        res["neural_used"] = False
        res["gen_tokens"] = 0
        res["mode"] = f"product_router:brand_{decision.intent}"
    return res
