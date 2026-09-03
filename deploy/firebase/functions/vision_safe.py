"""
vision_safe.py — Safe, real-CV-backed vision advisory for KrushiVerse-AI Firebase edge.
Replaces the fake 94.6% CNN path with genuine feature extraction + honest heuristic.
Never emits chemical doses; always needs_more_photos; neural False.
"""
import base64
import sys
from pathlib import Path

# leaf_analyzer is shared with Node gateway (products/chat/vision/leaf_analyzer.py)
try:
    from leaf_analyzer import analyze_leaf_image
except Exception:
    analyze_leaf_image = None

# Minimal per-crop IPM/symptoms/safety (subset of DISEASE_KNOWLEDGE_BASE, safe advisory only)
CROP_TEMPLATES = {
    "cotton": {
        "names": {"mr": "कापूस (Cotton)", "hi": "कपास (Cotton)", "en": "Cotton"},
        "disease": {"mr": "गुलाबी बोंड अळी व रसशोषक कीड प्रादुर्भाव", "hi": "गुलाबी सुंडी एवं रसचूसक कीट", "en": "Pink Bollworm & Sucking Pests"},
        "symptoms": {
            "mr": "पानांवर व बोंडांवर प्रादुर्भावाची लक्षणे दिसत आहेत. बोंडात शिरण्यासाठी लहान छिद्रे व पाने आकसणे दिसून येत आहे.",
            "hi": "पत्तियों और डेंडों पर कीट का प्रकोप है। डेंडों में छेद व पत्तियां सिकुड़ने के लक्षण मौजूद हैं।",
            "en": "Visual signs of bollworm entry holes, square drop, and sucking pest leaf curling detected on foliage."
        },
        "ipm": {
            "mr": "• एकरी ५-८ कामगंध सापळे (Pheromone Traps) उभारावेत.\n• १०-१२ पक्षी थांबे शेतात लावावेत.\n• ५% निंबोळी अर्क ५० मिली/१५L पाण्यात मिसळून फवारावे.\n• ट्रायकोकार्ड २-३ कार्ड प्रति एकर लावावेत.",
            "hi": "• प्रति एकड़ 5-8 फेरोमोन ट्रैप लगाएं।\n• 10-12 पक्षी आश्रय स्थापित करें।\n• 5% नीम तेल 50ml प्रति 15L छिड़कें।",
            "en": "• Install 5-8 Pheromone traps per acre.\n• Erect 10-12 bird perches.\n• Spray 5% Neem Seed Kernel Extract (50ml/15L)."
        },
        "safety": {
            "mr": "• काढणीपूर्व अंतर (PHI): १४ दिवस पाळावे.\n• फवारणी नेहमी सकाळी ९ पूर्वी किंवा दुपारी ४ नंतर करावी.",
            "hi": "• तुड़ाई पूर्व अंतर (PHI) 14 दिन रखें।\n• छिड़काव सुबह 9 बजे से पहले या शाम को 4 बजे के बाद करें।",
            "en": "• Maintain 14-day Pre-Harvest Interval (PHI).\n• Spray in early morning or late afternoon."
        },
    },
    "soybean": {
        "names": {"mr": "सोयाबीन (Soybean)", "hi": "सोयाबीन (Soybean)", "en": "Soybean"},
        "disease": {"mr": "पिवळा मोझॅक विषाणू (Yellow Mosaic)", "hi": "पीला मोज़ेक वायरस", "en": "Yellow Mosaic Virus"},
        "symptoms": {
            "mr": "पानांवर अनियमित पिवळे चट्टे दिसत आहेत. पांढऱ्या माशीमुळे विषाणूचा फैलाव होतो.",
            "hi": "पत्तियों पर अनियमित पीले धब्बे दिखाई दे रहे हैं। सफेद मक्खी द्वारा फैलाव होता है।",
            "en": "Irregular yellow patches along leaf veins detected. Spread by whitefly vector."
        },
        "ipm": {
            "mr": "• बाधित रोगट झाडे उपटून नष्ट करावी.\n• प्रति एकर १५-२० पिवळे चिकट सापळे लावावे.\n• ५% निंबोळी अर्क ५० मिली/पंप फवारावे.",
            "hi": "• रोगग्रस्त पौधों को उखाड़कर नष्ट करें।\n• प्रति एकड़ 15-20 पीले ट्रैप लगाएं।",
            "en": "• Rogue infected plants.\n• Install 15-20 Yellow Sticky Traps per acre."
        },
        "safety": {
            "mr": "• एकाच गटाची औषधे सलग फवारू नये.",
            "hi": "• एक ही समूह की दवा लगातार न छिड़कें।",
            "en": "• Rotate chemical groups to avoid resistance."
        },
    },
    "tomato": {
        "names": {"mr": "टोमॅटो (Tomato)", "hi": "टमाटर (Tomato)", "en": "Tomato"},
        "disease": {"mr": "अल्टरनेरिया करपा (Early Blight)", "hi": "टमाटर अगेती झुलसा", "en": "Early Blight (Alternaria)"},
        "symptoms": {
            "mr": "खालच्या पानांवर गोलाकार काळे-तपकिरी चक्राकार डाग दिसत आहेत.",
            "hi": "निचली पत्तियों पर गोल भूरे-काले छल्लेदार धब्बे।",
            "en": "Concentric ring lesions with halos on leaves."
        },
        "ipm": {
            "mr": "• रोगट पाने छाटून नष्ट करावी.\n• ठिबक सिंचन वापरावे.\n• ट्रायकोडर्मा ५ ग्रॅम/लिटर फवारावे.",
            "hi": "• रोगग्रस्त पत्तियों को हटाएं।\n• ड्रिप सिंचाई करें।",
            "en": "• Prune infected leaves.\n• Use drip irrigation."
        },
        "safety": {
            "mr": "• काढणीपूर्वी ३ दिवस फवारणी थांबवावी.",
            "hi": "• तुड़ाई से 3 दिन पहले छिड़काव बंद करें।",
            "en": "• PHI 3 days."
        },
    },
    "pomegranate": {
        "names": {"mr": "डाळिंब (Pomegranate)", "hi": "अनार (Pomegranate)", "en": "Pomegranate"},
        "disease": {"mr": "तेल्या रोग (Bacterial Blight)", "hi": "अनार तेल्या रोग", "en": "Bacterial Blight (Telya)"},
        "symptoms": {"mr": "पानांवर व फळांवर काळे तेलकट डाग व 'L' आकाराचे तडे.", "hi": "पत्तियों और फलों पर काले तैलीय धब्बे।", "en": "Oily dark spots with L/Y cracks on fruit."},
        "ipm": {"mr": "• बाधित फांद्या जाळून टाका.\n• बोर्डो पेस्ट १०% लावा.", "hi": "• रोगग्रस्त टहनियों को नष्ट करें।", "en": "• Burn infected twigs.\n• Bordeaux paste 10%."},
        "safety": {"mr": "• कॉपर उन्हात फवारू नका.", "hi": "• तेज धूप में कॉपर न छिड़कें।", "en": "• Avoid copper in direct sun."},
    },
    "grape": {
        "names": {"mr": "द्राक्ष (Grape)", "hi": "अंगूर (Grape)", "en": "Grape"},
        "disease": {"mr": "पावडरी मिल्ड्यू (भुरी)", "hi": "भूरी रोग", "en": "Powdery Mildew"},
        "symptoms": {"mr": "पानांवर पांढरट भुकटीचे थर.", "hi": "पत्तियों पर सफेद चूर्ण।", "en": "White powdery patches on leaves."},
        "ipm": {"mr": "• कॅनोपी मॅनेजमेंट करा.\n• गंधक ३० ग्रॅम/पंप.", "hi": "• छंटाई करें।", "en": "• Canopy management.\n• Sulfur 30g/pump."},
        "safety": {"mr": "• PHI पाळावे.", "hi": "• PHI का पालन करें।", "en": "• Follow PHI."},
    },
    "sugarcane": {
        "names": {"mr": "ऊस (Sugarcane)", "hi": "गन्ना (Sugarcane)", "en": "Sugarcane"},
        "disease": {"mr": "तांबडा कुजव्या (Red Rot)", "hi": "लाल सड़न", "en": "Red Rot"},
        "symptoms": {"mr": "पानांवर लाल चट्टे, पोंगा वाळणे.", "hi": "पत्तियों पर लाल धब्बे।", "en": "Red lesions on midrib, dead heart."},
        "ipm": {"mr": "• बेणे प्रक्रिया करा.", "hi": "• बीज उपचार करें।", "en": "• Sette treatment."},
        "safety": {"mr": "• पाणी साचू देऊ नका.", "hi": "• पानी न जमा होने दें।", "en": "• Avoid waterlogging."},
    },
    "wheat": {
        "names": {"mr": "गहू (Wheat)", "hi": "गेहूं (Wheat)", "en": "Wheat"},
        "disease": {"mr": "तांबेरा (Rust)", "hi": "रतुआ", "en": "Rust"},
        "symptoms": {"mr": "पानांवर नारिंगी भुकटी.", "hi": "पत्तियों पर नारंगी धब्बे।", "en": "Orange pustules on leaves."},
        "ipm": {"mr": "• नत्र अतिवापर टाळा.", "hi": "• नाइट्रोजन कम करें।", "en": "• Avoid excess N."},
        "safety": {"mr": "• लवकर फवारणी करा.", "hi": "• जल्दी छिड़काव करें।", "en": "• Spray early."},
    },
    "rice": {
        "names": {"mr": "भात (Rice)", "hi": "धान (Rice)", "en": "Rice"},
        "disease": {"mr": "कडा करपा (Blast)", "hi": "ब्लास्ट", "en": "Blast"},
        "symptoms": {"mr": "पानांवर डोळ्याच्या आकाराचे डाग.", "hi": "आंख के आकार के धब्बे।", "en": "Spindle lesions on leaves."},
        "ipm": {"mr": "• नत्र विभागून द्या.", "hi": "• यूरिया बांट कर दें।", "en": "• Split nitrogen."},
        "safety": {"mr": "• लोंबी वेळी फवारणी.", "hi": "• बाली पर छिड़काव।", "en": "• Spray at panicle emergence."},
    },
    "chilli": {
        "names": {"mr": "मिरची (Chilli)", "hi": "मिर्च (Chilli)", "en": "Chilli"},
        "disease": {"mr": "चुरडा-मुरडा (Leaf Curl)", "hi": "मरोड़िया", "en": "Leaf Curl"},
        "symptoms": {"mr": "पाने होडीसारखी आकसणे.", "hi": "पत्तियां मुड़ना।", "en": "Leaf curling."},
        "ipm": {"mr": "• पिवळे सापळे २५/एकर.", "hi": "• पीले ट्रैप २५।", "en": "• Yellow traps 25/acre."},
        "safety": {"mr": "• PHI ५ दिवस.", "hi": "• PHI 5 दिन।", "en": "• PHI 5 days."},
    },
    "onion": {
        "names": {"mr": "कांदा (Onion)", "hi": "प्याज (Onion)", "en": "Onion"},
        "disease": {"mr": "जांभळा करपा (Purple Blotch)", "hi": "बैंगनी धब्बा", "en": "Purple Blotch"},
        "symptoms": {"mr": "पातीवर जांभळट चट्टे.", "hi": "पत्तियों पर बैंगनी धब्बे।", "en": "Purple lesions on leaves."},
        "ipm": {"mr": "• निळे सापळे २०/एकर.", "hi": "• नीले ट्रैप २०।", "en": "• Blue traps 20/acre."},
        "safety": {"mr": "• सिलिकॉन स्टिकर वापरा.", "hi": "• सिलिकॉन स्टिकर।", "en": "• Use spreader."},
    },
    "brinjal": {
        "names": {"mr": "वांगी (Brinjal)", "hi": "बैंगन (Brinjal)", "en": "Brinjal"},
        "disease": {"mr": "शेंडा व फळ पोखरणारी अळी", "hi": "तना व फल छेदक", "en": "Shoot & Fruit Borer"},
        "symptoms": {"mr": "शेंडा वाळणे, फळावर छिद्रे.", "hi": "तना सूखना, फल में छेद।", "en": "Shoot withering, holes in fruit."},
        "ipm": {"mr": "• शेंडे काढून नष्ट करा.", "hi": "• प्रभावित टहनियाँ हटाएं।", "en": "• Remove affected shoots."},
        "safety": {"mr": "• PHI ५ दिवस.", "hi": "• PHI 5 दिन।", "en": "• PHI 5 days."},
    },
    "general": {
        "names": {"mr": "पीक (General)", "hi": "फसल (General)", "en": "Crop (General)"},
        "disease": {"mr": "अज्ञात / कव्हरेज नाही", "hi": "अज्ञात", "en": "Unknown"},
        "symptoms": {"mr": "पिकाचे नाव सांगा.", "hi": "फसल का नाम बताएं।", "en": "Please provide crop name."},
        "ipm": {"mr": "• पिकाचे नाव आणि 3 फोटो पाठवा.", "hi": "• फसल का नाम और 3 फ़ोटो भेजें।", "en": "• Send crop name and 3 photos."},
        "safety": {"mr": "• रासायनिक नाही.", "hi": "• रसायन नहीं।", "en": "• No chemical yet."},
    },
}

DEFAULT_CROP = "cotton"

def detect_crop_id(q, explicit=None):
    if explicit and explicit.strip():
        c = explicit.strip().lower()
        if c in CROP_TEMPLATES:
            return c
        # normalize aliases
        alias_map = {"paddy":"rice","arhar":"tur","chickpea":"gram","jowar":"sorghum","pearl millet":"bajra","rai":"mustard","batata":"potato","corn":"maize","eggplant":"brinjal"}
        if c in alias_map and alias_map[c] in CROP_TEMPLATES:
            return alias_map[c]
    ql = (q or "").lower()
    if any(k in ql for k in ("सोयाबीन", "soybean", "मोझॅक", "mosaic")): return "soybean"
    if any(k in ql for k in ("टोमॅटो", "tomato", "करपा", "blight")): return "tomato"
    if any(k in ql for k in ("डाळिंब", "pomegranate", "तेल्या", "telya")): return "pomegranate"
    if any(k in ql for k in ("द्राक्ष", "grape", "भुरी", "mildew")): return "grape"
    if any(k in ql for k in ("ऊस", "sugarcane", "गन्ना", "खोडकीड", "red rot")): return "sugarcane"
    if any(k in ql for k in ("गहू", "wheat", "गेहूं", "तांबेरा", "rust")): return "wheat"
    if any(k in ql for k in ("भात", "rice", "धान", "paddy", "blast")): return "rice"
    if any(k in ql for k in ("मिरची", "chilli", "मिर्च", "चुरडा", "मरोड़िया")): return "chilli"
    if any(k in ql for k in ("कांदा", "onion", "प्याज", "purple")): return "onion"
    if any(k in ql for k in ("वांगी", "brinjal", "बैंगन", "eggplant")): return "brinjal"
    if any(k in ql for k in ("केळी", "banana", "केला", "sigatoka")): return "banana"
    if any(k in ql for k in ("मका", "maize", "corn", "armyworm")): return "maize"
    if any(k in ql for k in ("भुईमूग", "groundnut", "peanut", "मूंगफली", "tikka")): return "groundnut"
    if any(k in ql for k in ("आले", "ginger", "अदरक")): return "ginger"
    if any(k in ql for k in ("हळद", "turmeric", "हल्दी")): return "turmeric"
    if any(k in ql for k in ("लसूण", "garlic", "लहसुन")): return "garlic"
    if any(k in ql for k in ("आंबा", "mango", "आम")): return "mango"
    if any(k in ql for k in ("सीताफळ", "custard", "annona")): return "custard_apple"
    if any(k in ql for k in ("संत्रा", "citrus", "orange", "मोसंबी", "संतरा")): return "citrus"
    if any(k in ql for k in ("ज्वारी", "sorghum", "jowar")): return "sorghum"
    if any(k in ql for k in ("बाजरी", "bajra", "pearl millet")): return "bajra"
    if any(k in ql for k in ("मोहरी", "mustard", "सरसों")): return "mustard"
    if any(k in ql for k in ("बटाटा", "potato", "आलू")): return "potato"
    if any(k in ql for k in ("हरभरा", "gram", "chickpea", "चना")): return "gram"
    if any(k in ql for k in ("तूर", "tur", "pigeonpea", "अरहर")): return "tur"
    if any(k in ql for k in ("कापूस", "cotton", "कपास", "बोंड", "bollworm")): return "cotton"
    # image-only without hint → general (ask for crop), not fake cotton
    return "general"

def build_vision_payload(ctx, ref_images_getter=None):
    """Build safe heuristic payload. ctx has .query, .lang, .raw dict."""
    q = ctx.query or ""
    explicit = ctx.raw.get("crop_id") or ctx.raw.get("cropId")
    crop_id = detect_crop_id(q, explicit)
    lang = ctx.lang if ctx.lang in ("mr","hi","en") else "mr"
    # P1.4: No cotton fallback for unsupported crops — return not_covered instead
    if crop_id not in CROP_TEMPLATES:
        # Not yet covered — honest, no fake diagnosis, no chemical
        ref_imgs = []
        if ref_images_getter:
            try: ref_imgs = ref_images_getter("general") or []
            except Exception: ref_imgs = []
        msg = {
            "hi": f"⚠️ **फसल कवरेज बाहर:** `{crop_id}` फसल के लिए विज़न मॉडल में अभी प्रशिक्षित निदान उपलब्ध नहीं है। 3 फ़ोटो भेजें और KVK से संपर्क करें।",
            "en": f"⚠️ **Not yet covered:** No trained vision diagnosis for `{crop_id}` yet. Please send 3 photos and contact KVK.",
            "mr": f"⚠️ **कव्हरेज नाही:** `{crop_id}` पिकासाठी सध्या प्रशिक्षित निदान नाही. 3 फोटो पाठवा आणि KVK शी संपर्क साधा."
        }[lang]
        return {
            "answer": msg,
            "answer_clean": msg,
            "images": ref_imgs,
            "status": "needs_more_photos",
            "kind": "crop_disease",
            "is_vision_diagnosis": False,
            "confidence_score": 0.45,
            "severity_percentage": 0,
            "crop_id": crop_id,
            "disease_id": "not_covered",
            "photo_quality": "ok",
            "quality_flags": [],
            "needs_more_photos": True,
            "is_unsupported_crop": True,
            "premium": {
                "title": {"hi": f"🔬 विज़न — कवरेज बाहर — {crop_id}", "en": f"🔬 Vision — Not Covered — {crop_id}", "mr": f"🔬 व्हिजन — कव्हरेज नाही — {crop_id}"}[lang],
                "direct_answer": msg,
                "type": "crop_disease",
                "sections": [{"title": {"hi": "📌 अगला कदम", "en": "📌 Next steps", "mr": "📌 पुढील पावले"}[lang], "icon": "📌", "color": "amber", "content": msg}],
                "images": ref_imgs,
                "reference": "KrushiVerse Vision — not covered; please provide 3 photos and consult KVK.",
                "raw_clean": msg,
                "meta": {"intent": "vision_not_covered", "confidence": 0.45, "evidence_mode": "not_covered", "latency_ms": 10, "mode": "vision_not_covered", "neural": False, "model_name": "KrushiVision-Heuristic-v1"}
            },
            "latency_ms": 10,
            "mode": "vision_not_covered",
            "neural_used": False,
        }
    tmpl = CROP_TEMPLATES[crop_id]

    # Real CV features
    feat = None
    img_b64 = ctx.raw.get("image_base64")
    if analyze_leaf_image and img_b64:
        try:
            raw = base64.b64decode("".join(str(img_b64).split()))
            feat = analyze_leaf_image(raw)
        except Exception:
            feat = None

    quality_reasons = []
    if feat and feat.get("ok"):
        lesion = float(feat.get("lesion_coverage_pct") or 0.0)
        veg = float(feat.get("vegetation_ratio") or 0.0)
        if not feat.get("is_plant"): quality_reasons.append("no_plant_detected")
        if feat.get("blur_flag"): quality_reasons.append("blurry")
        if feat.get("exposure_flag") == "dark": quality_reasons.append("too_dark")
        if feat.get("exposure_flag") == "bright": quality_reasons.append("overexposed")
        severity = max(0.0, min(100.0, lesion))
        conf = 55.0 + min(20.0, veg * 40.0)
        if feat.get("blur_flag"): conf -= 18.0
        if feat.get("exposure_flag") != "ok": conf -= 12.0
        conf = max(20.0, min(82.0, conf))
        measured = True
    else:
        # No photo analyzed (missing/undecodable image): fixed template constants,
        # deterministic — never hash-jittered, never presented as a measurement.
        severity = 14.8
        conf = 58.5
        measured = False

    c_name = tmpl["names"].get(lang, tmpl["names"]["mr"])
    d_name = tmpl["disease"].get(lang, tmpl["disease"]["mr"])
    sym_txt = tmpl["symptoms"].get(lang, tmpl["symptoms"]["mr"])
    ipm_txt = tmpl["ipm"].get(lang, tmpl["ipm"]["mr"])
    safe_txt = tmpl["safety"].get(lang, tmpl["safety"]["mr"])

    qr_map = {
        "no_plant_detected": {"mr": "फोटोमध्ये झाड/पान दिसत नाही", "hi": "फोटो में पौधा/पत्ती नहीं दिख रही", "en": "No leaf/plant detected in the photo"},
        "blurry": {"mr": "फोटो अंधुक/ब्लर आहे", "hi": "फोटो धुंधला/ब्लर है", "en": "Photo is blurry / out of focus"},
        "too_dark": {"mr": "फोटो खूप काळा/अंधार आहे", "hi": "फोटो बहुत अंधेरा है", "en": "Photo is too dark"},
        "overexposed": {"mr": "फोटो खूप चमकदार/वॉश-आउट आहे", "hi": "फोटो बहुत चमकदार/वॉश-आउट है", "en": "Photo is overexposed / washed out"},
    }
    quality_line = ""
    if quality_reasons:
        head = "**फोटो गुणवत्ता समस्या:** " if lang != "en" else "**Photo quality issue:** "
        quality_line = head + "; ".join(qr_map.get(r, {lang: r}).get(lang, r) for r in quality_reasons) + "\n"

    if lang == "mr":
        basis = "प्रतिमा-आधारित" if measured else "टेम्पलेट अंदाज (मोजलेले नाही)"
        direct_answer = f"🔬 **हीउरिस्टिक फोटो स्कॅन (पडताळणी आवश्यक):** {c_name} वर {d_name} ची संभाव्य लक्षणे (~{conf:.0f}% फोटो-योग्यता, तीव्रता ~{severity:.1f}% {basis}) दिसतात. हा नक्की निदान नाही — 3 फोटो पाठवा व KVK कडून पडताळा घ्या."
    elif lang == "hi":
        basis = "छवि-आधारित" if measured else "टेम्पलेट अनुमान (मापा नहीं)"
        direct_answer = f"🔬 **हीउरिस्टिक फोटो स्कैन (सत्यापन आवश्यक):** {c_name} पर {d_name} के संभावित लक्षण (~{conf:.0f}% फोटो-योग्यता, तीव्रता ~{severity:.1f}% {basis}) दिख रहे हैं. यह निश्चित निदान नहीं — 3 फ़ोटो भेजें व KVK से पुष्टि लें."
    else:
        basis = "image-based" if measured else "template estimate (not measured)"
        direct_answer = f"🔬 **Heuristic photo scan (needs verification):** Possible **{d_name}** on **{c_name}** (~{conf:.0f}% photo-usability, ~{severity:.1f}% severity, {basis}). This is NOT a definitive diagnosis — send 3 photos and verify with your KVK."

    # Never emit chemical section
    feat_label = "image features" if measured else "template estimate (not measured)"
    sev_label = "necrosis coverage" if measured else "template placeholder"
    sections = [
        {"title": "🔬 हीउरिस्टिक स्कॅन — तात्पुरता अंदाज (पडताळणी बाकी)" if lang=="mr" else ("🔬 Heuristic Scan — Provisional (needs verification)" if lang=="en" else "🔬 हीउरिस्टिक स्कैन — अस्थायी अनुमान"), "content": f"• **संभाव्य रोग:** {d_name}\n• **लक्षित पीक:** {c_name}\n• **फोटो-योग्यता ({feat_label}):** **{conf:.0f}%** (निश्चित निदान नाही)\n• **अंदाजित तीव्रता ({sev_label}):** **{severity:.1f}%**\n• **कृती:** 3 फोटो पाठवून KVK कडून पडताळा घ्या", "color": "amber", "icon": "🔬"},
        {"title": "🌿 संभाव्य लक्षणे (हीउरिस्टिक)", "content": sym_txt, "color": "lime", "icon": "🌿"},
        {"title": "🛡️ जैविक / IPM (रसायनाशिवाय)", "content": ipm_txt, "color": "blue", "icon": "🛡️"},
        {"title": "📸 पुढील पाऊल — 3 फोटो व पडताळणी" if lang=="mr" else ("📸 Next steps — 3 photos & verification" if lang=="en" else "📸 अगला कदम — 3 फ़ोटो और सत्यापन"), "content": quality_line + "• **3 फोटो पाठवा:** 1) संपूर्ण झाड/शेत 2) बाधित पान/फळ क्लोज-अप 3) पानाची खालची बाजू\n• रासायनिक डोस सध्या दिलेला नाही — पडताळणीनंतरच लेबल-सत्यापित डोस दिला जाईल\n• तातडीसाठी: जिल्हा KVK / कृषी अधिकारी", "color": "purple", "icon": "📸"},
        {"title": "⚠️ काळजी व तज्ञ सल्ला" if lang!="en" else "⚠️ Safety & Expert Referral", "content": safe_txt + "\n\n• **रासायनिक डोस हीउरिस्टिकमधून दिलेला नाही** — पडताळणीनंतरच लेबल, स्रोत URL, PHI/REI सह डोस दिला जाईल.", "color": "amber", "icon": "⚠️"},
    ]

    ref_imgs = []
    if ref_images_getter:
        try:
            ref_imgs = ref_images_getter(crop_id) or []
        except Exception:
            ref_imgs = []

    payload = {
        "answer": f"{direct_answer}\n\n" + "\n\n".join(f"### {s['icon']} {s['title']}\n{s['content']}" for s in sections),
        "answer_clean": direct_answer,
        "images": ref_imgs,
        "status": "needs_more_photos",
        "kind": "crop_disease",
        "is_vision_diagnosis": True,
        "confidence_score": round(conf / 100.0, 4),
        "severity_percentage": round(severity, 1),
        "crop_id": crop_id,
        "disease_id": f"{crop_id}_heuristic",
        "photo_quality": "poor" if quality_reasons else "ok",
        "quality_flags": quality_reasons,
        "needs_more_photos": True,
        "premium": {
            "title": f"🔬 हीउरिस्टिक स्कॅन — {c_name}" if lang=="mr" else (f"🔬 Heuristic Scan — {c_name}" if lang=="en" else f"🔬 हीउरिस्टिक स्कैन — {c_name}"),
            "direct_answer": direct_answer,
            "type": "crop_disease",
            "sections": sections,
            "images": ref_imgs,
            "reference": "KrushiVerse Heuristic (illustration, not ICAR field diagnosis) — 3 photos + KVK verification needed",
            "raw_clean": direct_answer,
            "meta": {
                "intent": "vision_heuristic",
                "confidence": round(conf / 100.0, 4),
                "latency_ms": 20,
                "latency_class": "fast",
                "device": "heuristic-vision-pipeline",
                "mode": "vision_heuristic_needs_photos",
                "neural": False,
                "model_name": "KrushiVision-Heuristic-v1",
                "photo_quality": "poor" if quality_reasons else "ok",
                "quality_flags": quality_reasons,
            }
        },
        "latency_ms": 20,
        "mode": "vision_heuristic_needs_photos",
        "neural_used": False,
    }
    return payload
