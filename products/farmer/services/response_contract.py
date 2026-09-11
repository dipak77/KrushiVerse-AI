"""Phase 7 Wave D — unified farmer chat response contract.

Every product chat path should return this shape so clients see one clear
contract: answer + model version + citations + safety + latency.
"""

from __future__ import annotations

import time
import uuid
from typing import Any


RESPONSE_SCHEMA_VERSION = "2.0"

_DISEASE_TERMS = ("disease", "pest", "blight", "mosaic", "रोग", "कीड", "अळी", "करपा", "मोझॅक")
_FERTILIZER_TERMS = ("fertilizer", "fertigation", "nutrient", "npk", "खत", "अन्नद्रव्य", "युरिया")
_WEATHER_TERMS = ("weather", "rain", "forecast", "हवामान", "पाऊस")
_MARKET_TERMS = ("market", "mandi", "price", "rate", "bhav", "भाव", "बाजार", "मंडी", "दाम", "कीमत")
_SCHEME_TERMS = ("scheme", "subsidy", "yojana", "योजना", "अनुदान")


SAFETY_FOOTER_MR = (
    "\n\n---\n"
    "⚠️ **सुरक्षा सूचना:** फवारणी किंवा खत मात्रा लेबल व स्थानिक कृषी तज्ञांनुसार तपासा. "
    "PPE (मास्क, हातमोजे) वापरा. ही प्रणाली सामान्य कृषी सल्ला देते — वैयक्तिक प्रिस्क्रिप्शन नाही."
)

SAFETY_FOOTER_EN = (
    "\n\n---\n"
    "⚠️ **Safety:** Follow label rates and local agri-expert advice. Use PPE. "
    "This system provides agronomic advisory and scientific reference — verify with local authorities."
)

MARKET_FOOTER_HI = (
    "\n\n---\n"
    "📌 **मंडी भाव सूचना:** यह दरें Agmarknet / APMC के नवीनतम उपलब्ध रिकॉर्ड के अनुसार हैं। "
    "दैनिक आवक और गुणवत्ता के अनुसार वास्तविक मंडी भाव में उतार-चढ़ाव संभव है। "
    "अंतिम विक्रय से पूर्व स्थानीय मंडी समिति से दर अवश्य सत्यापित करें।"
)

MARKET_FOOTER_MR = (
    "\n\n---\n"
    "📌 **बाजारभाव सूचना:** हे दर Agmarknet / APMC च्या नवीनतम उपलब्ध नोंदींनुसार आहेत. "
    "दैनंदिन आवक व प्रतवारीनुसार प्रत्यक्ष बाजारभावात बदल होऊ शकतो. "
    "अंतिम व्यवहारापूर्वी स्थानिक बाजार समितीशी संपर्क साधावा."
)

MARKET_FOOTER_EN = (
    "\n\n---\n"
    "📌 **Market Rates Notice:** Prices shown reflect the latest available records from Agmarknet / APMC. "
    "Actual rates may vary based on daily arrivals and quality grading. "
    "Please verify with your local mandi committee before trade."
)


def resolve_model_variant() -> dict[str, Any]:
    """Live registry production pointer."""
    out = {
        "model_family": "kv-agri-18m",
        "model_variant": "kv-agri-18m@production",
        "production_version": None,
        "checkpoint": None,
        "builder": "factory",
    }
    try:
        from factory.registry import production_version, resolve_checkpoint

        ver = production_version()
        res = resolve_checkpoint(version="production", stage="sft")
        out["production_version"] = ver
        out["model_variant"] = res.get("model_variant") or f"kv-agri-18m@{ver}"
        out["checkpoint"] = res.get("checkpoint_repo_relative") or res.get("checkpoint")
    except Exception as exc:
        out["registry_error"] = str(exc)
    return out


def ensure_safety_footer(answer: str, language: str = "mr", kind: str | None = None) -> str:
    text = (answer or "").rstrip()
    if not text:
        return text
    # Avoid double footer
    if any(marker in text for marker in ("सुरक्षा सूचना", "**Safety:**", "Safety:**", "मंडी भाव सूचना", "बाजारभाव सूचना", "Market Rates Notice")):
        return text
    lang = (language or "mr").lower()
    if kind == "market":
        return text + (MARKET_FOOTER_HI if lang in ("hi", "hindi") else MARKET_FOOTER_MR if lang in ("mr", "marathi") else MARKET_FOOTER_EN)
    if kind in ("weather", "scheme", "greeting", "identity", "general"):
        return text
    footer = "\n\n---\n⚠️ **सुरक्षा सूचना:** लेबल पर दी गई मात्रा और स्थानीय कृषि विशेषज्ञ की सलाह का पालन करें। सुरक्षा उपकरण पहनें। यह सामान्य कृषि मार्गदर्शन है।" if lang in ("hi", "hindi") else SAFETY_FOOTER_MR if lang in ("mr", "marathi") else SAFETY_FOOTER_EN
    return text + footer


def normalize_citations(citations: list | None, *, query: str = "", limit: int = 6) -> list[dict[str, Any]]:
    """Strictly rerank and filter citations against the user's query.

    Prioritizes top-matching research and official sources (Ranker-1) and filters out
    off-topic pest/disease SOPs when the query asks about cultivars/drought/schemes.
    """
    if not citations:
        return []

    import re
    q_lower = (query or "").lower().strip()
    q_words = [w for w in re.findall(r"[\w\u0900-\u097F]+", q_lower) if len(w) >= 3]

    is_var_q = any(k in q_lower for k in ("variety", "varieties", "hybrid", "drought", "tolerant", "tolerance", "research", "findings", "cultivar", "seed", "वाण", "किस्म", "दुष्काळ", "हवामान"))
    is_dis_q = any(k in q_lower for k in ("disease", "pest", "spot", "blight", "virus", "bollworm", "thrips", "mite", "रोग", "कीड", "अळी", "करपा", "बोंडअळी"))

    candidates: list[dict[str, Any]] = []
    for c in citations:
        if not isinstance(c, dict):
            continue
        title = (c.get("title") or c.get("source") or c.get("origin") or "").strip()
        if not title:
            title = str(c.get("url") or "Source")

        title_lower = title.lower()
        url = c.get("url") or ""

        # Filter out irrelevant disease/pest documents when user asked for varieties/drought
        if is_var_q and not is_dis_q:
            bad_pest_terms = ("bollworm", "leaf reddening", "reddening", "mosaic virus", "mosaic", "blight", "pest", "fungal", "thrips", "mites", "vector", "spray", "pesticide", "compatibility", "रोग", "कीड", "अळी", "करपा")
            if any(bt in title_lower for bt in bad_pest_terms):
                continue

        # Base score
        try:
            score = float(c.get("score") or c.get("fusion_score") or 1.0)
        except (ValueError, TypeError):
            score = 1.0

        # Query keyword relevance boost
        overlap = sum(1 for w in q_words if w in title_lower)
        score += overlap * 4.0

        # Authoritative research / live web result boost
        if url.startswith("http"):
            score += 3.0
            if any(dom in url for dom in ("frontiersin.org", "mdpi.com", "icar.org.in", "springer.com", "nature.com", "sciencedirect.com", "gov.in")):
                score += 5.0

        candidates.append({
            **c,
            "title": title,
            "source": c.get("source") or "",
            "origin": c.get("origin") or "",
            "url": url,
            "score": round(score, 3),
        })

    # Sort descending by relevance score (Ranker-1 top match first)
    candidates.sort(key=lambda x: x["score"], reverse=True)

    # Deduplicate by title
    seen = set()
    out: list[dict[str, Any]] = []
    for c in candidates:
        norm_t = re.sub(r"[^\w]+", "", c["title"].lower())
        if norm_t not in seen:
            seen.add(norm_t)
            out.append(c)
        if len(out) >= limit:
            break

    return out


def infer_response_kind(query: str, active_agents: list[str] | None = None) -> str:
    """Infer the presentation kind, independent of model wording."""
    low = (query or "").lower()
    if any(term in low for term in _DISEASE_TERMS):
        return "crop_disease"
    if any(term in low for term in _FERTILIZER_TERMS):
        return "fertilizer"
    if any(term in low for term in _WEATHER_TERMS):
        return "weather"
    if any(term in low for term in _MARKET_TERMS):
        return "market"
    if any(term in low for term in _SCHEME_TERMS):
        return "scheme"
    agents = " ".join(active_agents or []).lower()
    if ("disease" in agents or "vision" in agents) and any(term in low for term in _DISEASE_TERMS):
        return "crop_disease"
    if "fertilizer" in agents:
        return "fertilizer"
    if "weather" in agents:
        return "weather"
    if "market" in agents:
        return "market"
    if "government" in agents:
        return "scheme"
    return "crop_advisory" if active_agents else "general"


def _response_modules(kind: str, agent_outputs: dict[str, Any] | None = None, language: str = "en") -> list[dict[str, Any]]:
    outputs = agent_outputs or {}
    if language == "hi":
        if kind == "market":
            return [{"id": "market_advisory", "type": "market_guidance", "title": "मंडी व्यापार सलाह", "items": [
                {"id": "m1", "detail": "दर दैनिक आवक व गुणवत्ता (FAQ मानक) के अनुसार तय होते हैं। बोली लगाने से पहले स्थानीय मंडी से दर सत्यापित करें।"},
                {"id": "m2", "detail": "फसल में नमी का स्तर मानक सीमा (10-12%) के भीतर रखें ताकि बेहतर व अधिकतम भाव मिल सके।"},
            ]}]
        if kind == "crop_disease":
            return [{"id": "next_actions", "type": "action_plan", "title": "आगे क्या करें", "items": [
                {"id": "inspect", "detail": "प्रभावित और स्वस्थ पौधों की तुलना करें। फसल की आयु, लक्षणों का फैलाव और पहले इस्तेमाल किए गए उत्पाद लिखें।"},
                {"id": "confirm", "detail": "कीटनाशक इस्तेमाल करने से पहले स्थानीय कृषि विशेषज्ञ से समस्या की पुष्टि कराएं।"},
                {"id": "monitor", "detail": "नई वृद्धि पर लक्षण आने या फैलाव बढ़ने पर कृषि विशेषज्ञ से संपर्क करें।"},
            ]}]
        if kind == "fertilizer":
            return [{"id": "fertilizer_inputs", "type": "input_requirements", "title": "सटीक मात्रा के लिए आवश्यक जानकारी", "items": [
                {"id": f"input_{i}", "detail": value} for i, value in enumerate(
                    ("फसल और किस्म", "वृद्धि अवस्था", "क्षेत्रफल और इकाई", "मृदा परीक्षण के N-P-K और pH मान", "सिंचाई विधि"), 1)
            ]}]
        return []
    is_english = (language or "").lower() == "en"
    if kind == "market":
        return [{
            "id": "market_advisory",
            "type": "market_guidance",
            "title": "Mandi Trading Advisory" if is_english else "बाजारभाव व व्यापार सल्ला",
            "items": [
                {"id": "m1", "detail": "Prices fluctuate based on daily arrivals and FAQ quality standards. Confirm with local APMC before final sale." if is_english else "दर दैनंदिन आवक व प्रतवारीनुसार (FAQ) बदलू शकतात. अंतिम व्यवहारापूर्वी स्थानिक APMC शी संपर्क साधावा."},
                {"id": "m2", "detail": "Ensure crop moisture content is within optimal limits (10-12%) to secure higher modal rates." if is_english else "मालातील आर्द्रता (मॉइश्चर) योग्य प्रमाणात (१०-१२%) ठेवल्यास चांगला कमाल भाव मिळतो."},
            ]
        }]
    if kind == "crop_disease":
        return [
            {
                "id": "next_actions",
                "type": "action_plan",
                "title": "What to do next" if is_english else "पुढे काय करावे",
                "items": [
                    {"id": "action_1", "timing": "Now" if is_english else "आत्ता", "detail": "Compare affected and healthy plants; record crop age, spread, recent weather and products already applied." if is_english else "बाधित आणि निरोगी झाडांची तुलना करा; पीक वय, प्रसार, अलीकडील हवामान व वापरलेली उत्पादने नोंदवा."},
                    {"id": "action_2", "timing": "Within 24 hours" if is_english else "२४ तासांत", "detail": "Confirm the suspected problem with a local crop expert before using a pesticide." if is_english else "कीटकनाशक वापरण्यापूर्वी स्थानिक पीक तज्ञाकडून संशयित समस्येची खात्री करा."},
                    {"id": "action_3", "timing": "After 48-72 hours" if is_english else "४८-७२ तासांनी", "detail": "Recheck marked plants and escalate when new growth is affected or spread continues." if is_english else "खूण केलेली झाडे पुन्हा तपासा; नवीन वाढ बाधित होत असल्यास किंवा प्रसार सुरू असल्यास तज्ञांकडे जा."},
                ],
            },
            {
                "id": "disease_progression",
                "type": "stage_gallery",
                "title": "Crop health progression" if is_english else "पीक आरोग्याचा टप्प्यानुसार मागोवा",
                "summary": "No stage image is attached unless the service has a verified visual asset." if is_english else "सेवेकडे सत्यापित दृश्य पुरावा असल्याशिवाय त्या टप्प्याला चित्र जोडले जात नाही.",
                "stages": [
                    {"id": "healthy", "label": "Healthy baseline" if is_english else "निरोगी संदर्भ", "sequence": 1, "state": "healthy_reference", "evidence": "guidance_only", "signs": ["Compare with unaffected plants from the same field." if is_english else "त्याच शेतातील निरोगी झाडांशी तुलना करा."]},
                    {"id": "early", "label": "Early warning" if is_english else "सुरुवातीची चिन्हे", "sequence": 2, "state": "early_symptom", "evidence": "guidance_only", "signs": ["Mark the first affected plants and photograph new growth." if is_english else "सुरुवातीची बाधित झाडे खूण करा आणि नवीन वाढीचे फोटो घ्या."]},
                    {"id": "established", "label": "Visible symptoms" if is_english else "स्पष्ट लक्षणे", "sequence": 3, "state": "established_symptom", "evidence": "guidance_only", "signs": ["Record symptom pattern and the percentage of affected plants." if is_english else "लक्षणांचा नमुना आणि बाधित झाडांची टक्केवारी नोंदवा."]},
                    {"id": "severe", "label": "Severe or spreading" if is_english else "तीव्र किंवा पसरत असलेली लक्षणे", "sequence": 4, "state": "severe_symptom", "evidence": "guidance_only", "signs": ["Escalate when incidence rises quickly or symptoms reach new growth." if is_english else "प्रादुर्भाव वेगाने वाढल्यास किंवा नवीन वाढीवर लक्षणे आल्यास तज्ञांकडे जा."]},
                ],
            },
            {
                "id": "nutrition_support",
                "type": "nutrition_plan",
                "title": "Nutrition during crop stress" if is_english else "पीक ताणातील अन्नद्रव्य व्यवस्थापन",
                "summary": "Fertilizer does not cure an infection or pest attack." if is_english else "खतामुळे रोग किंवा कीड बरी होत नाही.",
                "items": [
                    {"id": "nutrition_1", "timing": "Now" if is_english else "आत्ता", "detail": "Avoid an unplanned high-nitrogen dose." if is_english else "नियोजन नसलेला जास्त नत्राचा डोस टाळा."},
                    {"id": "nutrition_2", "timing": "After confirmation" if is_english else "खात्रीनंतर", "detail": "Continue only the crop-stage plan supported by soil-test or local university guidance." if is_english else "माती परीक्षण किंवा स्थानिक विद्यापीठ शिफारशीवर आधारित पीक-अवस्थेची योजनाच सुरू ठेवा."},
                    {"id": "nutrition_3", "timing": "Monitoring" if is_english else "निरीक्षण", "detail": "Judge recovery from healthy new growth and reduced spread." if is_english else "निरोगी नवीन वाढ आणि कमी झालेला प्रसार यावर सुधारणा मोजा."},
                ],
            },
        ]
    if kind == "fertilizer":
        items: list[dict[str, Any]] = []
        fertilizer = outputs.get("fertilizer")
        if isinstance(fertilizer, dict):
            bags = fertilizer.get("recommended_fertilizer_bags")
            if isinstance(bags, dict):
                items = [
                    {"id": f"fertilizer_{idx}", "label": str(name).replace("_", " "), "value": str(value), "detail": "Calculated from the current farm profile inputs."}
                    for idx, (name, value) in enumerate(bags.items(), 1)
                ]
        modules: list[dict[str, Any]] = [
            {
                "id": "fertilizer_inputs",
                "type": "input_requirements",
                "title": "Inputs needed for an exact dose" if is_english else "अचूक मात्रेसाठी आवश्यक माहिती",
                "items": [
                    {"id": f"input_{idx}", "detail": detail}
                    for idx, detail in enumerate(("Crop and variety", "Growth stage", "Area and unit", "Soil-test N-P-K and pH", "Irrigation method") if is_english else ("पीक आणि वाण", "वाढीची अवस्था", "क्षेत्र आणि एकक", "माती परीक्षणातील N-P-K आणि pH", "सिंचन पद्धत"), 1)
                ],
            }
        ]
        if items:
            modules.append({"id": "fertilizer_plan", "type": "nutrition_plan", "title": "Calculated fertilizer plan" if is_english else "गणना केलेली खत योजना", "items": items})
        return modules
    return []


def _suggestions(kind: str, language: str) -> list[dict[str, str]]:
    if language == "hi":
        return [{"id": f"suggestion_{i}", "label": label, "query": label, "kind": "follow_up"}
                for i, label in enumerate(("कदम-दर-कदम योजना दें", "कौन सी जानकारी कम है?", "संबंधित स्रोत दिखाएं"), 1)]
    is_english = (language or "").lower() == "en"
    options = {
        "crop_disease": (
            ["What photos are needed to confirm this?", "Build a 7-day monitoring plan", "Which treatments need label verification?"]
            if is_english else
            ["निदान निश्चित करण्यासाठी कोणते फोटो हवेत?", "७ दिवसांचे निरीक्षण नियोजन द्या", "कोणते उपचार लेबलवर तपासायचे?"]
        ),
        "fertilizer": (
            ["Calculate this for my acreage", "Use my soil-test values", "Create a stage-wise fertigation schedule"]
            if is_english else
            ["माझ्या क्षेत्रासाठी मात्रा मोजा", "माती परीक्षणानुसार योजना बदला", "टप्प्यानुसार फर्टिगेशन वेळापत्रक द्या"]
        ),
    }
    labels = options.get(kind) or (["Give me a step-by-step plan", "What information is missing?", "Show supporting sources"] if is_english else ["टप्प्याटप्प्याने योजना द्या", "कोणती माहिती अपुरी आहे?", "आधार स्रोत दाखवा"])
    return [{"id": f"suggestion_{idx}", "label": label, "query": label, "kind": "follow_up"} for idx, label in enumerate(labels, 1)]


def _strip_embedded_source_links(text: str) -> str:
    """Ensure links appear strictly in the sources section, NOT scattered in the response text body."""
    if not text:
        return ""
    import re
    # Strip trailing Web sources block
    t = re.sub(r"\n*🌐\s*\*\*Web sources.*?(?=\n\n---\n|$)", "", text, flags=re.DOTALL)
    # Strip trailing Sources block
    t = re.sub(r"\n*\*\*Sources:\*\*.*?(?=\n\n---\n|$)", "", t, flags=re.DOTALL)
    t = re.sub(r"\n*\*\*स्रोत / Sources:\*\*.*?(?=\n\n---\n|$)", "", t, flags=re.DOTALL)
    # Strip any lines starting with 📌 Sources or 📌 सल्ला स्रोत
    t = re.sub(r"\n*📌\s*\*\*.*?(?=\n|$)", "", t)
    # Strip raw "Source: ICAR..." or "Sources: [1]..." citations dumped into body
    t = re.sub(r"\n*Sources?:\s*(\[\d+\]|[^\n]+).*", "", t)
    # Strip markdown links [Title](https://...) -> Title
    t = re.sub(r"\[([^\]]+)\]\(https?://[^\)]+\)", r"\1", t)
    # Strip parenthesized URLs (https://...)
    t = re.sub(r"\s*\(https?://[^\)]+\)", "", t)
    # Strip any bare remaining URLs
    t = re.sub(r"https?://\S+", "", t)
    return t.strip()


def build_chat_response(
    *,
    query: str,
    answer: str,
    language: str = "mr",
    farm_id: str | None = None,
    crop: str | None = None,
    location: str | None = None,
    citations: list | None = None,
    chat_path: str = "api_query",
    engine: str | None = None,
    active_agents: list[str] | None = None,
    latency_ms: float | None = None,
    extra: dict[str, Any] | None = None,
    grounded: bool | None = None,
) -> dict[str, Any]:
    kind = infer_response_kind(query, active_agents)
    model = resolve_model_variant()
    cites = normalize_citations(citations, query=query)
    cleaned_answer = _strip_embedded_source_links(answer)
    final = ensure_safety_footer(cleaned_answer, language=language, kind=kind)
    if grounded is None:
        grounded = False  # Sources and tool execution alone do not prove a claim.

    lang_lower = (language or "").lower()
    is_en = lang_lower in ("en", "english")
    is_hi = lang_lower in ("hi", "hindi")

    if kind == "market":
        if is_hi:
            title = f"{crop} — मंडी भाव" if crop else "प्रमुख मंडी भाव"
        elif is_en:
            title = f"{crop} — Mandi Rates" if crop else "Mandi Market Rates"
        else:
            title = f"{crop} — बाजारभाव" if crop else "प्रमुख बाजारभाव"
    elif kind == "weather":
        if is_hi:
            title = f"{crop} मौसम पूर्वानुमान" if crop else "मौसम पूर्वानुमान"
        elif is_en:
            title = f"{crop} Weather Advisory" if crop else "Weather Advisory"
        else:
            title = f"{crop} हवामान अंदाज" if crop else "हवामान अंदाज"
    elif kind == "scheme":
        if is_hi:
            title = f"{crop} सरकारी योजनाएं" if crop else "कृषि योजनाएं"
        elif is_en:
            title = f"{crop} Government Schemes" if crop else "Government Schemes"
        else:
            title = f"{crop} शासकीय योजना" if crop else "शासकीय कृषी योजना माहिती"
    elif is_en:
        title = f"{crop} guidance" if crop else "AI Krushi Mitra response"
    elif is_hi:
        title = f"{crop} कृषि मार्गदर्शन" if crop else "AI Krushi Mitra उत्तर"
    else:
        title = f"{crop} मार्गदर्शन" if crop else "AI Krushi Mitra उत्तर"

    agent_outputs = (extra or {}).get("agent_outputs") if isinstance(extra, dict) else None
    response_id = f"resp_{uuid.uuid4().hex}"

    payload: dict[str, Any] = {
        "schema_version": RESPONSE_SCHEMA_VERSION,
        "response_id": response_id,
        "status": "complete" if final and final.strip() else "needs_context",
        "kind": kind,
        "ok": bool(final and final.strip()),
        "query": query,
        "answer": final,
        "language": language,
        "farm_id": farm_id,
        "crop": crop,
        "location": location,
        "chat_path": chat_path,
        "engine": engine or "planner+rag+local_llm",
        "model_family": model["model_family"],
        "model_variant": model["model_variant"],
        "production_version": model.get("production_version"),
        "model_builder": model.get("builder"),
        "citations": cites,
        "n_sources": len(cites),
        "grounded": grounded,
        "active_agents": active_agents or [],
        "context": {"crop": crop, "location": location},
        "summary": {
            "title": title,
            "answer": answer.strip(),
            "confidence": {
                "level": "supported" if grounded else ("references" if cites else "guidance"),
                "score": None,
                "basis": "source_grounding" if grounded else ("sources_retrieved" if cites else "response_route"),
                "note": ({"en": "Response grounding is not a confirmed laboratory or field diagnosis.", "hi": "स्रोत आधारित उत्तर प्रयोगशाला या खेत में पुष्टि किया हुआ निदान नहीं है।", "mr": "स्रोत आधारित उत्तर म्हणजे प्रयोगशाळा किंवा शेतात खात्री केलेले निदान नाही."}.get(language, "")) if kind == "crop_disease" else None,
            },
            "urgency": "inspect_promptly" if kind == "crop_disease" else "routine",
        },
        "modules": _response_modules(kind, agent_outputs if isinstance(agent_outputs, dict) else None, language),
        "sources": [
            {
                "id": cite.get("source_id") or cite.get("id") or f"source_{idx}",
                "source_id": cite.get("source_id") or cite.get("id"),
                "excerpt": cite.get("excerpt") or cite.get("content") or cite.get("snippet"),
                "fetched_at": cite.get("fetched_at"),
                "title": cite.get("title") or "source",
                "publisher": cite.get("origin") or cite.get("source") or "",
                "url": cite.get("url") or "",
                "score": cite.get("score"),
                "evidence_level": "reference",
            }
            for idx, cite in enumerate(cites, 1)
        ],
        "suggestions": _suggestions(kind, language),
        "latency_ms": round(float(latency_ms), 1) if latency_ms is not None else None,
        "latency_budget_ms": {
            "target_p95": 2500,
            "note": "Text path target; live feeds may add network latency",
        },
        "safety": {
            "footer_applied": True,
            "disclaimer": "general_guidance_not_prescription",
            "level": "caution" if kind in ("crop_disease", "fertilizer") else "standard",
            "notices": (["उत्पाद के पंजीकृत लेबल पर फसल, लक्ष्य, मात्रा और कटाई से पहले का अंतराल जांचें।", "सुरक्षा उपकरण पहनें। लोगों, पशुओं और जल स्रोतों की सुरक्षा करें।"] if language == "hi" else [
                "Verify the crop, target, formulation, dose and pre-harvest interval on the registered product label.",
                "Use PPE and protect people, livestock and water sources during mixing and application.",
            ] if (language or "").lower() == "en" else [
                "नोंदणीकृत उत्पादन लेबलवर पीक, लक्ष्य, फॉर्म्युलेशन, मात्रा आणि काढणीपूर्व अंतर तपासा.",
                "मिश्रण व वापर करताना PPE वापरा आणि माणसे, पशुधन व जलस्रोत सुरक्षित ठेवा.",
            ]) if kind in ("crop_disease", "fertilizer") else [],
            "escalation": ("लक्षण तेजी से फैलने या निदान अनिश्चित होने पर स्थानीय कृषि अधिकारी से संपर्क करें।" if language == "hi" else "Use a local agriculture officer or plant clinic when symptoms spread rapidly or diagnosis is uncertain." if (language or "").lower() == "en" else "लक्षणे वेगाने पसरल्यास किंवा निदान अनिश्चित असल्यास स्थानिक कृषी अधिकारी किंवा वनस्पती चिकित्सालयाशी संपर्क करा.") if kind == "crop_disease" else None,
        },
        "trace": {
            "mode": chat_path,
            "model": model["model_variant"],
            "neural": (engine or "").lower() not in ("template", "cache", "fast_path"),
            "cached": False,
            "latency_ms": round(float(latency_ms), 1) if latency_ms is not None else None,
        },
    }
    if extra:
        # Do not overwrite core contract keys
        for k, v in extra.items():
            if k not in payload:
                payload[k] = v
    return payload


class Timer:
    def __init__(self) -> None:
        self.t0 = time.perf_counter()

    def ms(self) -> float:
        return (time.perf_counter() - self.t0) * 1000.0
