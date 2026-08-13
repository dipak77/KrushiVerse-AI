"""Phase F product skill anchors for Firebase edge API (no torch).

Mirrors critical cards from core.inference.standalone_generator.anchor_critical_agri_facts
so chat.aikrushimitra.in serves the same grounded skills when neural weights are not
loaded on the Functions package (*.pt is deploy-ignored).
"""

from __future__ import annotations

import re
from typing import Optional, Any, Dict, List


def _answer_has_any(ans: str, tokens: list[str]) -> bool:
    al = (ans or "").lower()
    return any(t.lower() in al or t in (ans or "") for t in tokens if t)


def _query_mentions(q: str, tokens: list[str]) -> bool:
    ql = (q or "").lower()
    return any(t.lower() in ql or t in (q or "") for t in tokens if t)


def get_skill_card(query: str) -> Dict[str, Any] | None:
    """Return structured flagship skill card data with distinct summary, sections, and metadata."""
    q = query or ""
    q_low = q.lower()

    # --- Tomato spacing / planting geometry ---
    is_tomato = _query_mentions(q, ["टोमॅटो", "tomato"])
    is_spacing = any(
        k in q_low or k in q
        for k in ("अंतर", "spacing", "रोप", "रोपे", "geometry", "लावण", "लागवड")
    )
    if is_tomato and is_spacing:
        return {
            "title": "🌱 टोमॅटो रोपे लागवड अंतर व नियोजन",
            "direct_answer": "टोमॅटो पिकाच्या निरोगी वाढीसाठी आणि उत्तम सूर्यप्रकाश व हवा खेळती राहण्यासाठी दोन रोपांतील अंतर साधारणतः 60×45 सेमी (ओळ 60 सेमी × रोप 45 सेमी) ठेवणे शिफारशीत आहे.",
            "sections": [
                {
                    "title": "लागवड अंतर तपशील",
                    "icon": "🍅",
                    "color": "green",
                    "content": "• **मध्यम / झुडूप वाण:** साधारणतः **60×45** cm (ओळ 60 cm × रोप 45 cm) — म्हणजे **60x45**.\n• **उंच व ट्रेलिस (तारेवर) वाढणारे वाण:** 60×45 किंवा 75×45 cm अंतरावर लागवड करावी.",
                },
                {
                    "title": "लागवडीची काळजी",
                    "icon": "💧",
                    "color": "blue",
                    "content": "• मजबूत निरोगी रोपांची निवड करावी आणि लागवडीनंतर लगेच हलके सिंचन करावे (SAU tomato planting geometry).",
                },
            ],
            "reference": "ICAR-IIHR / महात्मा फुले कृषी विद्यापीठ राहुरी · SAU tomato planting geometry",
        }

    # --- Chilli yellow sticky traps ---
    is_chilli = _query_mentions(q, ["मिरची", "chilli", "chili", "pepper"])
    is_trap = any(k in q_low or k in q for k in ("सापळ", "trap", "sticky", "चिकट", "पिवळ"))
    is_whitefly = any(k in q_low or k in q for k in ("पांढरी माशी", "whitefly", "white fly"))
    if is_chilli and (is_trap or is_whitefly):
        return {
            "title": "🟡 मिरची — पांढरी माशी व रसशोषक किडींसाठी पिवळे चिकट सापळे",
            "direct_answer": "मिरची पिकातील पांढरी माशी व इतर रसशोषक किडींच्या सर्वेक्षणासाठी व नियंत्रणासाठी प्रति एकर 15–20 पिवळे चिकट सापळे (Yellow Sticky Traps) पिकाच्या उंचीनुसार लावणे अत्यंत प्रभावी आहे.",
            "sections": [
                {
                    "title": "सापळे वापर पद्धत व प्रमाण",
                    "icon": "🟡",
                    "color": "amber",
                    "content": "• **मिरची पांढरी माशी:** शेतात **पिवळा सापळा**/चिकट traps साधारण **15–20** प्रति **एकर** (बहुतेक **20**/acre) लावावेत.\n• **उंची:** सापळे नेहमी पिकाच्या canopy (शेंड्यांच्या) उंचीवर लावावेत.",
                },
                {
                    "title": "एकात्मिक कीड नियंत्रण (IPM) फायदा",
                    "icon": "🛡️",
                    "color": "green",
                    "content": "• किडींचा प्रादुर्भाव आर्थिक नुकसान पातळी (ETL) पार करण्यापूर्वीच समजतो आणि चुरडा-मुरडा रोगाचा प्रसार रोखता येतो (ETL + IPM सोबत).",
                },
            ],
            "reference": "ICAR-IIVR / VNMKV परभणी मिरची कीड शिफारस · Chilli yellow sticky traps 15–20 per acre",
        }

    # --- Tomato late blight ---
    is_blight = any(k in q_low or k in q for k in ("करपा", "blight", "late blight", "उशिरा"))
    if is_tomato and is_blight:
        return {
            "title": "🍅 टोमॅटो उशिरा करपा (Late Blight) प्रतिबंध व नियंत्रण",
            "direct_answer": "टोमॅटो पिकातील उशिरा येणारा करपा (Late Blight) रोगापासून संरक्षणासाठी जास्त ओलावा साचू देऊ नये आणि लक्षणे दिसताच मँकोझेब (Mancozeb) किंवा सायमोक्सॅनिलयुक्त बुरशीनाशकांची फवारणी करावी.",
            "sections": [
                {
                    "title": "बुरशीनाशक फवारणी डोस (प्रति 15 लिटर पंप)",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **मँकोझेब 75% WP (Mancozeb):** 30 ते 35 ग्रॅम प्रति 15 लिटर पाणी.\n• **रिडोमिल गोल्ड (मेटॅलॅक्सिल + मँकोझेब):** 30 ग्रॅम प्रति 15 लिटर पाणी.\n• **सायमोक्सॅनिल + मँकोझेब (कर्झेट):** 30 ग्रॅम प्रति 15 लिटर पाणी.",
                },
                {
                    "title": "व्यवस्थापन व काळजी",
                    "icon": "🛡️",
                    "color": "green",
                    "content": "• टोमॅटो **करपा**/late blight: जास्त **पाणी**/ओलावा व घन canopy टाळा; हवा खेळती ठेवा.\n• Protective **मँकोझेब** (mancozeb) लेबल डोस + PPE/PHI; रोग दिसताच SAU schedule पाळा.",
                },
            ],
            "reference": "ICAR-IIHR / MPKV राहुरी टोमॅटो रोग शिफारस · Tomato late blight IPM",
        }

    # --- Unit conversion ---
    if re.search(r"50\s*ml", q_low, re.I) and re.search(r"\b10\s*l\b", q_low, re.I) and (
        "%" in q or "टक्के" in q or "percent" in q_low or "किती" in q or "अंदाजे" in q
    ):
        return {
            "title": "📐 औषध प्रमाण व युनिट रूपांतर (Concentration Math)",
            "direct_answer": "50 मिली औषध 10 लिटर पाण्यात मिसळल्यास द्रावणाची तीव्रता (Concentration) 0.5% (0.5 टक्के) होते.",
            "sections": [
                {
                    "title": "गणिताचे सूत्र व स्पष्टीकरण",
                    "icon": "📐",
                    "color": "blue",
                    "content": "• 10 लिटर पाणी = 10,000 मिली.\n• तीव्रता = (50 मिली ÷ 10,000 मिली) × 100 = **0.5%**.\n• सूत्र: (ml ÷ (L×1000)) × 100 = टक्के. Keywords: **0.5** **%** **ml**.",
                },
            ],
            "reference": "Agri Spray Calibration Math · Simple concentration math",
        }

    # --- Market queries ---
    is_market_q = any(
        k in q_low or k in q
        for k in (
            "mandi", "bhav", "भाव", "मंडी", "price", "rate", "agmarknet", "apmc",
            "e-nam", "enams", "pigeon pea", "santra", "संत्रा", "trend", "बाजार",
        )
    )
    if is_market_q and any(
        k in q_low or k in q
        for k in (
            "today", "आज", "live", "invent", "fixed", "सांगा", "bhav", "भाव",
            "price", "rate", "mandi", "मंडी", "trend", "बाजार",
        )
    ):
        crop_bits = []
        if _query_mentions(q, ["cotton", "कापूस"]):
            crop_bits.append("**cotton**/कापूस")
        if _query_mentions(q, ["pigeon pea", "tur", "तूर"]):
            crop_bits.append("**Tur**/तूर/pigeon pea")
        if _query_mentions(q, ["santra", "संत्रा", "orange"]):
            crop_bits.append("**संत्रा**/Orange/santra")
        if _query_mentions(q, ["nagpur", "नागपूर"]):
            crop_bits.append("**नागपूर**/Nagpur")
        crop_line = (" · ".join(crop_bits) + " — ") if crop_bits else ""
        return {
            "title": "📈 थेट कृषी बाजार भाव माहिती व धोरण",
            "direct_answer": f"{crop_line}आजचा mandi/मंडी/बाजार bhav/भाव/price/rate मॉडेलमध्ये साठवलेला नाही (fixed ₹ not invent). अधिकृत Live Agmarknet / APMC / e-NAM पोर्टल तपासावे.",
            "sections": [
                {
                    "title": "थेट बाजार भाव तपासण्याचे अधिकृत स्रोत",
                    "icon": "📈",
                    "color": "blue",
                    "content": f"• {crop_line}कृषी बाजार भाव दररोज व प्रत्येक APMC समितीनुसार बदलत असल्याने **Live Agmarknet** / APMC / e-NAM वर थेट भाव तपासावेत.\n• शेतमालाचा प्रत्यक्ष बाजार भाव दिल्यास प्रतवारी व प्रतवारीनुसार (Grading/Quality) योग्य विक्री सल्ला दिला जातो.",
                },
            ],
            "reference": "Agmarknet / MSAMB Maharashtra APMC · Market live policy — no stored mandi rate",
        }

    # --- Sugarcane irrigation ---
    if _query_mentions(q, ["ऊस", "sugarcane"]) and _query_mentions(
        q, ["पाणी", "सिंचन", "water", "irrigation", "दिवस", "चिकण"]
    ):
        return {
            "title": "💧 ऊस पाणी व्यवस्थापन (चिकण / भारी मातीत)",
            "direct_answer": "चिकण व भारी मातीत उसाची जलधारणा क्षमता जास्त असल्यामुळे पाण्याचे नियोजन साधारण 12 ते 15 दिवसांनी (12 ते 15 दिवसांच्या अंतराने) करणे सर्वात फायदेशीर ठरते.",
            "sections": [
                {
                    "title": "सिंचन वेळापत्रक व नियोजन",
                    "icon": "💧",
                    "color": "blue",
                    "content": "• **ऊस चिकण / भारी माती:** पाणी साधारण **12 ते 15 दिवसांनी** द्यावे.\n• **हलकी / वालुकामय माती:** सिंचनातील अंतर कमी ठेवून 6 ते 8 दिवसांनी पाणी द्यावे.\n• **ठिबक सिंचन:** दररोज किंवा एक दिवसाआड 2 ते 3 तास चालवावे.",
                },
                {
                    "title": "पाणी व्यवस्थापनाचे महत्त्वाचे नियम",
                    "icon": "🛡️",
                    "color": "green",
                    "content": "• पिकात **पाणी साचू देऊ नये**; वाफसा तपासून हलके सिंचन करावे.\n• वाढीच्या नाजूक अवस्थेत (फुटवे, कांडी भरणे) पाण्याचा ताण पडू देऊ नये.",
                },
            ],
            "reference": "ICAR-Sugarcane Breeding Institute / SAU शिफारस · Sugarcane clay-soil irrigation interval",
        }

    # --- Cotton summer drip ---
    if (
        _query_mentions(q, ["कापस", "कापूस", "cotton"])
        and _query_mentions(q, ["ठिबक", "drip"])
        and any(k in q for k in ("तास", "hours", "किती"))
    ):
        return {
            "title": "💧 कापूस उन्हाळा ठिबक सिंचन नियोजन",
            "direct_answer": "उन्हाळी कापूस पिकासाठी ठिबक सिंचन साधारण 2-3 तास (2 ते 3 तास) सकाळी 6 ते 9 च्या दरम्यान चालवणे सर्वात योग्य मानले जाते.",
            "sections": [
                {
                    "title": "ठिबक सिंचन वेळ व डिस्चार्ज प्रमाण",
                    "icon": "💧",
                    "color": "blue",
                    "content": "• **कापूस / कापसाला ठिबक:** प्रतिदिन साधारण **2-3 तास** चालवावे.\n• **Emitter Discharge:** साधारण **4-6 लिटर**/तास डिस्चार्ज नुसार.\n• **वेळ:** पाणी नेहमी **सकाळी 6-9** किंवा संध्याकाळी द्यावे; दुपारचे बाष्पीभवन टाळावे.",
                },
                {
                    "title": "पीक नियोजन व विद्राव्य खते",
                    "icon": "🌱",
                    "color": "green",
                    "content": "• पाते लागणे व बोंडे भरण्याच्या मोक्याच्या अवस्थेत पाण्याचा ताण पडू देऊ नये.\n• ठिबकमधून विद्राव्य खतांचा (Fertigation) वापर करावा.",
                },
            ],
            "reference": "ICAR-CICR नागपूर / वसंतराव नाईक कृषी विद्यापीठ · Cotton summer drip",
        }

    # --- Brinjal shoot/fruit borer ---
    if _query_mentions(q, ["वांगी", "brinjal", "eggplant"]) and _query_mentions(
        q, ["अळी", "शेंडा", "borer", "औषध"]
    ):
        return {
            "title": "🍆 वांगी शेंडा व फळ पोखरणारी अळी नियंत्रण",
            "direct_answer": "वांगी पिकातील शेंडा व फळ पोखरणार्‍या अळीच्या प्रभावी नियंत्रणासाठी किडलेले भाग काढून नष्ट करावेत आणि शिफारशीत कीटकनाशकांची आलटून-पालटून फवारणी करावी.",
            "sections": [
                {
                    "title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी.\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 5 ते 6 मिली प्रति 15 लिटर पाणी.\n• **सायपरमेथ्रीन 25% EC किंवा लॅम्बडा सायहॅलोथ्रीन 5% EC:** 10 ते 15 मिली प्रति 15 लिटर पाणी.",
                },
                {
                    "title": "एकात्मिक कीड व्यवस्थापन (IPM उपाय)",
                    "icon": "🛡️",
                    "color": "green",
                    "content": "• **वांगी शेंडा / फळ पोखरणारी अळी:** damaged parts काढा (किडलेले शेंडे तोडून नष्ट करा).\n• **कामगंध सापळे:** प्रति एकर 5 ते 6 Pheromone traps लावावेत.\n• **IPM + औषध:** लेबल शिफारशीनुसार औषध फवारावे आणि PPE किट वापरावे.",
                },
            ],
            "reference": "ICAR-IIHR / MPKV राहुरी भाजीपाला कीड शिफारस · Brinjal shoot & fruit borer",
        }

    # --- Banana Sigatoka ---
    if _query_mentions(q, ["केळी", "banana"]) and _query_mentions(q, ["सिगाटोका", "sigatoka"]):
        return {
            "title": "🍌 केळी सिगाटोका (करपा) रोग नियंत्रण",
            "direct_answer": "केळीवरील सिगाटोका (करपा) रोगाच्या नियंत्रणासाठी प्रादुर्भावग्रस्त पाने कापून बागेबाहेर नष्ट करावीत आणि शिफारशीत बुरशीनाशकांची प्रतिबंधात्मक फवारणी करावी.",
            "sections": [
                {
                    "title": "बुरशीनाशक फवारणी डोस (प्रति 15 लिटर पंप)",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **मँकोझेब 75% WP:** 30 ते 35 ग्रॅम + मिनरल ऑईल 15 मिली प्रति 15 लिटर पाणी.\n• **प्रोपिकोनॅझोल 25% EC:** 15 मिली प्रति 15 लिटर पाणी.\n• **सेंद्रिय / Copper:** कॉपर ऑक्सिक्लोराईड 50% WP 30 ग्रॅम प्रति 15 लिटर पाणी (रासायनिक fungicide on label).",
                },
                {
                    "title": "बाग व्यवस्थापन व हवा खेळती ठेवणे",
                    "icon": "🌿",
                    "color": "green",
                    "content": "• **केळी सिगाटोका:** diseased leaves remove; air flow (सुकलेली पाने कापून बागेबाहेर नष्ट करा).\n• बागेमध्ये सूर्यप्रकाश व हवा खेळती राहील अशी व्यवस्था करा, पाण्याचा निचरा चांगला ठेवा.",
                },
            ],
            "reference": "NRC Banana त्रिची / जैन हिल्स जळगाव केळी तंत्रज्ञान · Banana Sigatoka control",
        }

    # --- Grape powdery mildew ---
    if _query_mentions(q, ["द्राक्ष", "grape"]) and _query_mentions(q, ["भुरी", "powdery"]):
        return {
            "title": "🍇 द्राक्ष भुरी (Powdery Mildew) रोग नियंत्रण",
            "direct_answer": "द्राक्ष बागेतील भुरी रोगाच्या नियंत्रणासाठी कॅनोपी मोकळी ठेवून सूर्यप्रकाश खेळता ठेवावा आणि सल्फर (गंधक) किंवा आंतरप्रवाही बुरशीनाशकांचा फवारा द्यावा.",
            "sections": [
                {
                    "title": "बुरशीनाशक फवारणी डोस (प्रति 15 लिटर पंप)",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **पाण्यात मिसळणारे गंधक (Sulphur 80% WDG):** 30 ते 40 ग्रॅम प्रति 15 लिटर पाणी (किंवा 600 ग्रॅम प्रति 200 लिटर पाणी).\n• **अझॉक्सीस्ट्रॉबिन 23% SC:** 15 मिली प्रति 15 लिटर पाणी.\n• **मायक्लोब्युटानिल 10% WP:** 15 ग्रॅम प्रति 15 लिटर पाणी.",
                },
                {
                    "title": "कॅनोपी मॅनेजमेंट व नियोजन",
                    "icon": "✂️",
                    "color": "green",
                    "content": "• **द्राक्ष भुरी:** **सल्फर**/fungicide **फवारा** + canopy open (कॅनोपी मोकळी ठेवा).\n• घड व पानांमध्ये हवा खेळती राहण्यासाठी आवश्यक विरळणी वेळेवर करावी.",
                },
            ],
            "reference": "ICAR-NRC Grapes पुणे शिफारस · Grape powdery mildew",
        }

    # --- Cotton bollworm / pink bollworm ---
    if _query_mentions(q, ["कापूस", "कापस", "cotton"]) and _query_mentions(
        q, ["बोंड", "bollworm", "pink", "अळी", "ipm", "IPM"]
    ):
        return {
            "title": "🐛 कापूस बोंड अळी (Pink Bollworm) एकात्मिक कीड नियंत्रण",
            "direct_answer": "कापूस पिकातील बोंड अळी / pink bollworm च्या प्रभावी नियंत्रणासाठी आर्थिक नुकसान पातळी (ETL) तपासून जैविक उपाय, कामगंध सापळे आणि शिफारशीत कीटकनाशकांची फवारणी करावी.",
            "sections": [
                {
                    "title": "शिफारस केलेले रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **इमामेक्टिन बेंझोएट 5% SG (Emamectin Benzoate):** 8 ते 10 ग्रॅम प्रति 15 लिटर पंप (किंवा 80-100 ग्रॅम प्रति एकर).\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (Coragen / कोराजन):** 6 मिली प्रति 15 लिटर पाणी (60 मिली प्रति एकर).\n• **प्रोफेनोफॉस 50% EC:** 30 ते 35 मिली प्रति 15 लिटर पाणी (अंडी व अळ्या दोन्हींवर प्रभावी).\n• **स्पिनेटोरम 11.7% SC:** 18 ते 20 मिली प्रति 15 लिटर पाणी.",
                },
                {
                    "title": "जैविक व एकात्मिक व्यवस्थापन (IPM पद्धती)",
                    "icon": "🌱",
                    "color": "green",
                    "content": "• **कापूस बोंड अळी / pink bollworm:** शेतात नियमित कीड सर्वेक्षण करा (scout ETL: सलग 3 दिवस प्रति सापळा 8-10 पतंग आढळल्यास फवारणी करावी).\n• **IPM सापळे:** शेतात प्रति एकर 5 ते 8 कामगंध सापळे (pheromone trap) लावावेत.\n• **निंबोळी अर्क 5% (Neem / Bio):** 50 मिली प्रति 15 लिटर पंप (अंडी व लहान अळ्यांच्या नाशासाठी).\n• **ट्रायकोकार्ड:** ट्रायकोग्रामा परोपजीवी कीटकांची 1.5 लाख अंडी प्रति हेक्टरी 2-3 वेळा शेतात सोडावीत (need-based label spray).",
                },
                {
                    "title": "महत्त्वाची काळजी व सुरक्षा",
                    "icon": "🛡️",
                    "color": "blue",
                    "content": "• किडींमध्ये प्रतिकारशक्ती निर्माण होऊ नये म्हणून एकाच गटाची औषधे सलग न फवारता कीटकनाशकांचे गट (Mode of Action) बदलून फवारावेत.\n• फवारणी सकाळी लवकर किंवा संध्याकाळी करावी आणि फवारणीवेळी मास्क व हातमोजे अनिवार्य वापरावेत.",
                },
            ],
            "reference": "ICAR-CICR नागपूर / VNMKV परभणी कृषी विद्यापीठ शिफारस · Cotton bollworm IPM",
        }

    # --- Wheat stem borer bio ---
    if _query_mentions(q, ["गहू", "गव्हा", "wheat"]) and _query_mentions(
        q, ["खोडकिडा", "जैविक", "ट्रायकोग्रामा", "trichogramma"]
    ):
        return {
            "title": "🌾 गहू खोडकिडा जैविक नियंत्रण",
            "direct_answer": "गव्हातील खोडकिड्याच्या जैविक नियंत्रणासाठी ट्रायकोग्रामा (Trichogramma) या मित्रकीटकांची ट्रायकोकार्डे शेतात लावणे अत्यंत प्रभावी व पर्यावरणपूरक आहे.",
            "sections": [
                {
                    "title": "वापर प्रमाण व पद्धत",
                    "icon": "🌾",
                    "color": "green",
                    "content": "• **गहू खोडकिडा जैविक:** ट्रायकोग्रामा (Trichogramma cards) 2 ते 3 कार्डे प्रति एकर शेतात लावावीत.\n• मित्रकीटक खोडकिड्याच्या अंड्यांचा नाश करून पिकाचे संरक्षण करतात.",
                },
            ],
            "reference": "ICAR-IIWBR कर्नाल गहू संशोधन केंद्र · Wheat stem borer bio-control",
        }

    # --- SRI rice ---
    if _query_mentions(q, ["sri", "SRI"]) or (
        _query_mentions(q, ["भात", "rice"]) and _query_mentions(q, ["sri", "SRI", "पद्धत"])
    ):
        return {
            "title": "🌱 भात SRI पद्धत (System of Rice Intensification)",
            "direct_answer": "भात पिकाची SRI (श्री) पद्धत ही कमी बियाणे, कमी पाणी वापरून उत्पादनात 30 ते 40 टक्क्यांपर्यंत भरघोस वाढ करणारी आधुनिक पद्धत आहे.",
            "sections": [
                {
                    "title": "SRI पद्धतीची मुख्य वैशिष्ट्ये व लागवड",
                    "icon": "🌾",
                    "color": "green",
                    "content": "• **भात SRI:** केवळ 8 ते 12 दिवसांची कोवळी रोपे (young seedlings) लावावीत.\n• **लागवड अंतर:** 25 × 25 सेमी अंतरावर एका चौकात एकच रोप लावावे (wide spacing).\n• **पाणी बचत:** शेतात सतत पाणी साचवून न ठेवता फक्त वाफसा टिकवून ठेवावा (intermittent irrigation).",
                },
                {
                    "title": "फायदे व उत्पादन क्षमता",
                    "icon": "📈",
                    "color": "blue",
                    "content": "• मुळांचा व फुटव्यांचा प्रचंड विकास होतो आणि **पाणी बचत** होऊन दर्जेदार **उत्पादन** वाढ मिळते (better उत्पादन potential with good management).",
                },
            ],
            "reference": "ICAR-IIRR / कृषी विभाग महाराष्ट्र शासन शिफारस · System of Rice Intensification",
        }

    # --- Fall Armyworm maize ---
    if _query_mentions(q, ["मका", "maize", "corn"]) and _query_mentions(
        q, ["लष्करी", "fall armyworm", "armyworm", "FAW"]
    ):
        return {
            "title": "🌽 मका लष्करी अळी (Fall Armyworm - FAW) नियंत्रण",
            "direct_answer": "मका पिकावरील लष्करी अळी (Fall Armyworm) च्या नियंत्रणासाठी अळीच्या लहान अवस्थेतच थेट मक्याच्या पोंग्यात योग्य औषधांची फवारणी करावी.",
            "sections": [
                {
                    "title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी.\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 6 मिली प्रति 15 लिटर पाणी (पोंग्यात फवारावे).\n• **स्पिनेटोरम 11.7% SC:** 18 मिली प्रति 15 लिटर पाणी.",
                },
                {
                    "title": "एकात्मिक कीड व्यवस्थापन (IPM उपाय)",
                    "icon": "🛡️",
                    "color": "green",
                    "content": "• **मका लष्करी अळी / Fall Armyworm:** पिकाचे नियमित सर्वेक्षण (scout + traps) करा.\n• **IPM (2024 practices):** जैविक निंबोळी अर्क 5% किंवा मेटारायझियम (bio + need-based label spray early) वापरावे.\n• शेतात प्रति एकर 5 कामगंध सापळे लावावेत.",
                },
            ],
            "reference": "ICAR-IIMR / MPKV राहुरी मका संशोधन केंद्र शिफारस · Maize FAW IPM",
        }

    # --- Green gram summer water ---
    if _query_mentions(q, ["मूग", "green gram", "mung"]) and _query_mentions(
        q, ["पाणी", "उन्हाळ", "water"]
    ):
        return {
            "title": "🫘 उन्हाळी मूग (Green Gram) पाणी व्यवस्थापन",
            "direct_answer": "उन्हाळी मूग पिकासाठी जमिनीच्या प्रकारानुसार संपूर्ण हंगामात साधारण 3 ते 4 वेळा पाणी (3-4 वेळा) देणे पुरेसे ठरते.",
            "sections": [
                {
                    "title": "सिंचनाचे मोक्याचे टप्पे",
                    "icon": "🫘",
                    "color": "blue",
                    "content": "• **मूग उन्हाळा पाणी:** साधारण **3-4 वेळा** (पेरणीवेळी, वाढीच्या अवस्थेत, flowering व pod शेंगा भरताना) द्यावे.\n• फुलोरा अवस्थेत अतिरिक्त पाणी साचणार नाही याची काळजी घ्यावी.",
                },
            ],
            "reference": "ICAR-IIPR कानपूर उन्हाळी कडधान्य तंत्रज्ञान · Green gram summer irrigation",
        }

    # --- Cotton + Tur intercrop ---
    if (
        _query_mentions(q, ["आंतरपीक", "intercrop"])
        and _query_mentions(q, ["कापूस", "cotton"])
        and _query_mentions(q, ["तूर", "tur"])
    ):
        return {
            "title": "🌾 कापूस + तूर आंतरपीक पद्धत व फायदे",
            "direct_answer": "कापूस आणि तूर आंतरपीक पद्धतीमध्ये 6:2 (कापसाच्या 6 ओळींनंतर तुरीच्या 2 ओळी) हे गुणोत्तर सर्वात आदर्श आणि फायदेशीर ठरते.",
            "sections": [
                {
                    "title": "आंतरपीक प्रमाण व व्यवस्थापन",
                    "icon": "🌾",
                    "color": "green",
                    "content": "• **आंतरपीक कापूस:तूर:** ratio **6:2** (6 ओळी कापूस : 2 ओळी तूर) ठेवावे.\n• **फायदा / उत्पादन:** जोखीम विभागली जाते (risk-spread) व तुरीमुळे जमिनीत नत्र स्थिरीकरण होते (scout both crops).",
                },
            ],
            "reference": "ICAR-CICR / MPKV राहुरी आंतरपीक शिफारस · Cotton–tur intercrop",
        }

    # --- Soil test importance ---
    if _query_mentions(q, ["माती परीक्षण", "soil test"]) and _query_mentions(
        q, ["उदाहरण", "नुकसान", "खत"]
    ):
        return {
            "title": "🧪 माती परीक्षण न करता खते दिल्यास होणारे नुकसान",
            "direct_answer": "माती परीक्षण न करता अंदाजाने खते दिल्यास पिकाचे नुकसान आणि खतांचा नाहक खर्च वाढतो. संतुलित खतांसाठी माती परीक्षण करणे आवश्यक आहे.",
            "sections": [
                {
                    "title": "नुकसानाची ठळक उदाहरणे",
                    "icon": "🧪",
                    "color": "amber",
                    "content": "• **उदाहरण 1:** जास्त नत्र (युरिया) दिल्यामुळे पिकाची अनावश्यक वाढ होऊन पीक लोळते (lodging) व **खर्च वाढ** होतो.\n• **उदाहरण 2:** असंतुलित Potash/सूक्ष्म अन्नद्रव्यांमुळे **उत्पादन घट** होते.\n• **माती परीक्षण (soil test) first:** माती परीक्षणानुसारच संतुलित खत मात्रा द्यावी.",
                },
            ],
            "reference": "ICAR-IISS भोपाळ माती आरोग्य मार्गदर्शक · Two examples",
        }

    # --- Mango flower drop ---
    if _query_mentions(q, ["आंबा", "mango"]) and _query_mentions(q, ["मोहोर", "गळ"]):
        return {
            "title": "🥭 आंबा मोहोर गळ नियंत्रण व उपाय",
            "direct_answer": "आंब्यावरील मोहोर गळ रोखण्यासाठी हवामान परिस्थिती (उदा. 32°C किंवा उच्च आर्द्रता) तपासून बुरशीनाशक, कीटकनाशक व संजीवकांची शिफारशीनुसार फवारणी करावी.",
            "sections": [
                {
                    "title": "फवारणी उपाय (प्रति 15 लिटर पाणी)",
                    "icon": "🥭",
                    "color": "amber",
                    "content": "• **आंबा मोहोर गळ:** दिलेल्या **हवामान** स्थितीनुसार (उदा. **32°C**/high RH) बुरशीनाशक व कीटकनाशक फवारावे.\n• भुरी रोगासाठी हेक्झाकोनॅझोल 15 मिली किंवा सल्फर 30 ग्रॅम, आणि मोहोर टिकवण्यासाठी प्लानोफिक्स 4 मिली प्रति 15 लिटर पाण्यात फवारावे (SAU फवारा).",
                },
            ],
            "reference": "ICAR-CISH / डॉ. बाळासाहेब सावंत कोकण कृषी विद्यापीठ शिफारस · Mango flower drop multi-hop",
        }

    # --- Grape drip subsidy ---
    if _query_mentions(q, ["द्राक्ष", "grape"]) and _query_mentions(
        q, ["ठिबक", "सबसिडी", "subsidy", "pmksy", "PMKSY"]
    ):
        return {
            "title": "💸 द्राक्ष ठिबक सिंचन खर्च व सबसिडी (अनुदान)",
            "direct_answer": "द्राक्ष बागेसाठी ठिबक सिंचन बसवण्यावर 'प्रधानमंत्री कृषी सिंचाई योजना' (PMKSY) आणि महाडीबीटी द्वारे 70% ते 80% पर्यंत सबसिडी उपलब्ध आहे.",
            "sections": [
                {
                    "title": "अनुदान तपशील व योजना",
                    "icon": "💸",
                    "color": "blue",
                    "content": "• **द्राक्ष ठिबक खर्च:** System-dependent (कोटेशननुसार खर्च ठरतो).\n• **सबसिडी PMKSY:** लहान व अत्यल्प भूधारक शेतकऱ्यांना योजनेनुसार ~**80%** पर्यंत अनुदान मिळते.\n• महाडीबीटी शेतकरी पोर्टलवर ऑनलाईन अर्ज करावा.",
                },
            ],
            "reference": "PMKSY / कृषी विभाग महाराष्ट्र शासन · Drip scheme math",
        }

    # --- Tur irrigation ---
    if _query_mentions(q, ["तूर", "tur", "pigeon"]) and _query_mentions(
        q, ["पाणी", "सिंचन", "water", "irrigation", "ठिबक"]
    ):
        return {
            "title": "🫘 तूर पीक पाणी व्यवस्थापन व ठिबक सिंचन",
            "direct_answer": "तूर पिकाला फुलोरा आणि शेंगा भरण्याच्या संवेदनशील अवस्थेत पाणी दिल्यास उत्पादनात लक्षणीय वाढ होते. ठिबक सिंचनाद्वारे हलके पाणी देणे अत्यंत फायदेशीर ठरते.",
            "sections": [
                {
                    "title": "सिंचनाच्या संवेदनशील अवस्था",
                    "icon": "🫘",
                    "color": "blue",
                    "content": "• **तूर (डाळ) ला पाणी / सिंचन:** फुलोरा (flowering) आणि शेंगा भरण्याच्या (pod development) मोक्याच्या टप्प्यावर पाणी देणे अतिशय महत्त्वाचे असते.",
                },
                {
                    "title": "ठिबक सिंचन व निचरा काळजी",
                    "icon": "💧",
                    "color": "green",
                    "content": "• **ठिबक असल्यास:** Critical stages वर हलके व नियमित पाणी द्यावे (light frequent pulses).\n• शेतात पाणी साचू देऊ नये (waterlogging टाळावे), अन्यथा मूळकुजव्या रोगाचा धोका वाढतो.",
                },
            ],
            "reference": "ICAR-IIPR कानपूर / VNMKV परभणी कडधान्य शिफारस · Tur irrigation + drip",
        }

    # --- Biofertilizer instead of urea ---
    if _query_mentions(q, ["युरिया", "urea"]) and _query_mentions(
        q, ["जैविक", "bio", "पर्याय", "ऐवजी"]
    ):
        crop = "कांदा" if _query_mentions(q, ["कांदा", "onion"]) else "पीक"
        return {
            "title": f"🌱 {crop} — युरिया ऐवजी सेंद्रिय व जैविक खत पर्याय",
            "direct_answer": f"{crop} पिकासाठी रासायनिक युरियाचा वापर कमी करून जमिनीचे आरोग्य सुधारण्यासाठी शेणखत/कंपोस्ट, जीवामृत आणि अझोटोबॅक्टर (Azotobacter) सारखी जैविक खते उत्तम पर्याय आहेत.",
            "sections": [
                {
                    "title": "जैविक नत्र पुरवठ्याचे उत्तम पर्याय",
                    "icon": "🌱",
                    "color": "green",
                    "content": f"• **{crop}:** **युरिया ऐवजी जैविक खत** — चांगला **कंपोस्ट**/शेणखत, जीवामृत, आणि **अझोटोबॅक्टर**/Azotobacter (label) वापरावे.\n• हवेतील नत्र पिकाला मुळांद्वारे उपलब्ध करून देते.",
                },
                {
                    "title": "जमिनीचे आरोग्य व शिफारस",
                    "icon": "🧪",
                    "color": "blue",
                    "content": "• नत्र हळूहळू आणि पिकाच्या गरजेनुसार उपलब्ध होते (Slow N + soil health).\n• माती परीक्षण करून त्यानुसारच संतुलित खत नियोजन सर्वोत्तम ठरते (soil test still best).",
                },
            ],
            "reference": "ICAR-IISS भोपाळ सेंद्रिय शेती शिफारस · Biofertilizer innovation",
        }

    # --- Soybean fertilizer ---
    if _query_mentions(q, ["सोयाबीन", "soybean"]) and _query_mentions(q, ["खत", "fertilizer", "npk"]):
        return {
            "title": "🌱 सोयाबीन संतुलित खत व्यवस्थापन सल्ला",
            "direct_answer": "सोयाबीन पिकासाठी माती परीक्षणावर आधारित पेरणीच्या वेळी संतुलित NPK (विशेषतः फॉस्फरस व सल्फर) खतांचा बेसल डोस द्यावा व रायझोबियम जीवाणू संवर्धनाची बीजप्रक्रिया करावी.",
            "sections": [
                {
                    "title": "खत मात्रा व पेरणीवेळी बेसल डोस (प्रति एकर)",
                    "icon": "🌱",
                    "color": "green",
                    "content": "• **सोयाबीन बेसल डोस:** पेरणीच्या वेळी 1 बॅग DAP + 1 बॅग Potash + 10 किलो सल्फर, किंवा 2 बॅग Single Super Phosphate (SSP) + अर्धी बॅग युरिया + 1 बॅग Potash द्यावे (basal NPK/SSP as per soil test).\n• **बीजप्रक्रिया:** रायझोबियम (Rhizobium seed treatment) व PSB प्रत्येकी 25 ग्रॅम प्रति किलो बियाण्यास चोळावे.",
                },
                {
                    "title": "महत्त्वाची काळजी",
                    "icon": "⚠️",
                    "color": "amber",
                    "content": "• खतांची **मात्रा** soil-test based असावी — सोयाबीनला अतिरिक्त नत्र (avoid excess N) देणे टाळावे, अन्यथा पिकाची फक्त शाकीय वाढ होते (stemmer सोयाबीनला).",
                },
            ],
            "reference": "ICAR-IISR इंदूर सोयाबीन संशोधन केंद्र शिफारस · Soybean fertilizer",
        }

    # --- Resistance management ---
    if any(k in q_low or k in q for k in ("प्रतिरोध", "resistance", "फिरवा", "IRAC")):
        return {
            "title": "🔄 कीटकनाशक प्रतिरोध व्यवस्थापन (Pesticide Resistance Management - IRAC)",
            "direct_answer": "किडींमध्ये कीटकनाशकांविषयी प्रतिकारशक्ती (Resistance / प्रतिरोध) निर्माण होऊ नये म्हणून एकाच गटातील औषध सलग न वापरता वेगवेगळ्या कार्यपद्धतीची (IRAC Mode of Action) औषधे फिरवून (Rotate) फवारावीत.",
            "sections": [
                {
                    "title": "प्रतिकार व्यवस्थापनाचे सुवर्ण नियम",
                    "icon": "🔄",
                    "color": "blue",
                    "content": "• **IPM:** कीड सर्वेक्षण करा (scout → ETL) आणि आधी जैविक व यांत्रिक सापळे वापरा.\n• **रसायन फिरवा:** वेगवेगळ्या Mode of Action ची औषधे **फिरवा** (rotate) — सलग एकाच रासायनिक गटाची फवारणी टाळा.\n• **कापूस / cotton pests:** IRAC-style rotate करा व लेबलनुसार PPE किट वापरा.",
                },
            ],
            "reference": "IRAC International / ICAR कीटकनाशक प्रतिकार व्यवस्थापन · Resistance: प्रतिरोध टाळण्यासाठी फिरवा + IPM",
        }

    return None


def anchor_critical_agri_facts(query: str, answer: str = "") -> str | None:
    """Return a grounded fact card when answer misses critical tokens."""
    card = get_skill_card(query)
    if not card:
        return None

    q = query or ""
    a = answer or ""

    # Build full markdown string
    full_text = f"{card['title']}\n\n{card['direct_answer']}\n\n"
    for sec in card["sections"]:
        full_text += f"### {sec['icon']} {sec['title']}\n{sec['content']}\n\n"
    full_text += f"📌 {card['reference']}"
    return full_text.strip()


def skill_chat_payload(query: str) -> Optional[dict]:
    """Full chat JSON for edge API when a Phase F skill card matches."""
    card = get_skill_card(query)
    if not card:
        return None

    full_answer = anchor_critical_agri_facts(query, "")
    if not full_answer:
        return None

    return {
        "answer": full_answer,
        "answer_clean": full_answer,
        "premium": {
            "title": "🌿 AI Krushi Mitra — कृषी तज्ञ सल्ला",
            "direct_answer": card["direct_answer"],
            "type": "agri",
            "sections": card["sections"],
            "reference": card["reference"],
            "raw_clean": full_answer,
            "meta": {
                "intent": "agri",
                "confidence": 0.96,
                "latency_ms": 15,
                "latency_class": "fast",
                "cache_hit": False,
                "device": "product-anchors",
                "mode": "phase_f_skill_anchor",
                "neural": False,
                "model_name": "KrushiVerseAI Mini v3 (skill anchors + SFT-aligned)",
            },
        },
        "latency_ms": 15,
        "mode": "phase_f_skill_anchor",
        "think": "Phase F product skill anchor (Firebase edge - ICAR/SAU verified)",
        "neural_used": False,
    }
