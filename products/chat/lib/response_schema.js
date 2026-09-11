/**
 * Canonical chat response composer.
 *
 * Model and fast-path producers may keep returning their established payloads;
 * this boundary turns them into one versioned, presentation-ready contract.
 * The legacy fields are retained so older clients and saved sessions continue
 * to work during the migration.
 */

"use strict";

const RESPONSE_SCHEMA_VERSION = "2.0";

const DISEASE_TERMS = [
  "disease", "pest", "blight", "mosaic", "virus", "fungus", "bollworm", "whitefly",
  "रोग", "कीड", "अळी", "करपा", "मोझॅक", "माशी", "कुज", "डाग", "ठिपका",
  "रोकथाम", "बीमारी", "कीट", "मक्खी", "इलाज", "उपचार", "कीटनाशक", "फफूंद",
];
const FERTILIZER_TERMS = [
  "fertilizer", "fertigation", "nutrient", "npk", "urea", "dap", "mop",
  "खत", "अन्नद्रव्य", "युरिया", "सल्फर", "सूक्ष्म अन्नद्रव्य", "खाद", "उर्वरक", "पोषण",
];
const IRRIGATION_TERMS = ["irrigation", "water", "drip", "सिंचन", "पाणी", "ठिबक", "सिंचाई", "पानी"];
const MARKET_TERMS = [
  "market", "mandi", "apmc", "bhav", "बाजारभाव", "मंडी भाव", "बाजार भाव", "मंडी", "बाजार दर",
];

const CROP_NAMES = [
  ["cotton", "कापूस", "कपास"], ["soybean", "सोयाबीन"], ["tomato", "टोमॅटो", "टमाटर"],
  ["chilli", "मिरची", "मिर्च"], ["onion", "कांदा", "प्याज"], ["sugarcane", "ऊस", "गन्ना"],
  ["pomegranate", "डाळिंब", "अनार"], ["grape", "द्राक्ष", "अंगूर"], ["banana", "केळी", "केला"],
  ["ginger", "आले", "अदरक"], ["gram", "हरभरा", "चना"], ["maize", "मका", "मक्का"],
  ["wheat", "गहू", "गेहूं"], ["tur", "तूर", "अरहर"], ["groundnut", "भुईमूग", "मूंगफली"],
  ["turmeric", "हळद", "हल्दी"], ["garlic", "लसूण", "लहसुन"], ["mango", "आंबा", "आम"],
  ["custard", "सीताफळ", "सीताफल"], ["citrus", "संत्रा", "संतरा"], ["mosambi", "मोसंबी", "मौसमी"],
];

function text(value, max = 6000) {
  return typeof value === "string" ? value.trim().slice(0, max) : "";
}

function stripLeadingIcon(value) {
  return text(value, 240).replace(/^[^\p{L}\p{N}]+/u, "").trim();
}

function detectLanguageInternal(q) {
  const queryStr = String(q || "").trim();
  const devanagariCount = (queryStr.match(/[\u0900-\u097F]/g) || []).length;
  if (devanagariCount === 0) return "en";
  const hindiWords = ["है", "हैं", "का", "की", "के", "में", "से", "पर", "कैसे", "क्या", "किसने", "बनाया", "होता", "होती", "बताओ", "बताइए", "किसान", "फसल", "बीमारी", "कीट", "खाद", "छिड़काव", "सिंचाई", "इलाज", "रोकथाम", "दवा"];
  const marathiWords = ["आहे", "आहेत", "नाही", "नाहीत", "कोणी", "बनवले", "काय", "कसे", "कशी", "पिक", "पिके", "शेतकरी", "ऊस", "कापूस", "सोयाबीन", "डोस", "फवारणी", "आळवणी", "बद्दल", "साठी", "मध्ये", "करावे", "करावी", "करावा", "होतो", "होते", "दिले", "द्यावे", "घ्यावे", "सांगा", "माहिती"];
  const hiScore = hindiWords.filter((w) => queryStr.includes(w)).length;
  const mrScore = marathiWords.filter((w) => queryStr.includes(w)).length;
  if (hiScore > mrScore) return "hi";
  if (mrScore > hiScore) return "mr";
  return "mr";
}

function hasAny(value, terms) {
  const low = text(value).toLowerCase();
  return terms.some((term) => low.includes(term.toLowerCase()));
}

function splitItems(content, limit = 10) {
  const value = text(content);
  if (!value) return [];
  return value
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*(?:[•*-]|\d+[.)])\s*/, "").trim())
    .filter(Boolean)
    .slice(0, limit)
    .map((detail, index) => ({ id: `item_${index + 1}`, detail }));
}

function stableId(prefix, value) {
  const safe = text(value, 120).replace(/[^a-zA-Z0-9_-]/g, "").slice(0, 80);
  return `${prefix}_${safe || Date.now().toString(36)}`;
}

function inferResponseKind(response = {}, query = "", intent = "") {
  const premium = response.premium || {};
  const canonicalKinds = new Set(["crop_disease", "fertilizer", "irrigation", "crop_advisory", "weather", "market", "scheme", "identity", "greeting", "general"]);
  if (canonicalKinds.has(response.kind)) return response.kind;
  if (response.is_vision_diagnosis || response.mode === "ai_vision_diagnosis" || response.intent_kind === "ai_vision_diagnosis") return "crop_disease";
  const type = String(premium.type || intent || response.intent || "").toLowerCase();
  const haystack = `${query} ${premium.title || ""} ${premium.direct_answer || ""}`;
  const images = premium.images || response.images;
  const hasImages = Array.isArray(images) && images.length > 0;
  const onlyHealthy = hasImages && images.every((img) => (img.stage || "").includes("healthy"));

  if (type.includes("weather")) return "weather";
  if (type.includes("market")) return "market";
  if (type.includes("scheme")) return "scheme";
  if (type.includes("identity")) return "identity";
  if (type.includes("greeting")) return "greeting";
  // Education before disease: irrigation/fertilizer queries with only healthy images must NOT become crop_disease
  if (hasAny(haystack, IRRIGATION_TERMS) && (onlyHealthy || !hasAny(haystack, DISEASE_TERMS))) return "irrigation";
  if (hasAny(haystack, FERTILIZER_TERMS) && !hasAny(haystack, DISEASE_TERMS)) return "fertilizer";
  if ((hasImages && !onlyHealthy) || hasAny(haystack, DISEASE_TERMS)) return "crop_disease";
  if (hasAny(haystack, MARKET_TERMS)) return "market";
  if (type.includes("irrigation")) return "irrigation";
  if (type.includes("fertilizer")) return "fertilizer";
  if (type.includes("agri") || intent === "agri_advisory") return "crop_advisory";
  return "general";
}

function inferCrop(query, response = {}) {
  const explicit = text(response.crop || response.premium?.meta?.crop, 80);
  if (explicit) return explicit;
  const low = text(query).toLowerCase();
  const matched = [];
  for (const names of CROP_NAMES) {
    if (names.some((name) => low.includes(name))) matched.push(names[1]);
  }
  if (matched.length > 0) return matched.join(", ");
  return null;
}

function confidenceBlock(response, kind, language) {
  const meta = response.premium?.meta || {};
  const raw = Number(meta.confidence ?? response.confidence);
  const score = Number.isFinite(raw) ? Math.max(0, Math.min(1, raw)) : null;
  const grounded = response.grounded === true || response.grounding_passed === true;
  const level = score == null ? (grounded ? "high" : "guidance") : score >= 0.85 ? "high" : score >= 0.7 ? "moderate" : "low";
  return {
    level,
    score,
    basis: kind === "weather" && response.premium?.meta?.forecast?.days?.length ? "live_data" : grounded ? "source_grounding" : "response_route",
    note: undefined,
  };
}

function normalizeImage(image, index) {
  if (!image || typeof image !== "object") return null;
  const stageMap = {
    symptom: "established_symptom",
    reference: "diagnostic_reference",
    healthy_reference: "healthy_reference",
    initial: "early_symptom",
    moderate: "established_symptom",
    severe: "severe_symptom",
    early_symptom: "early_symptom",
    established_symptom: "established_symptom",
    severe_symptom: "severe_symptom",
    diagnostic_reference: "diagnostic_reference",
    recovery_reference: "recovery_reference",
  };
  const sourceStage = text(image.stage, 40);
  const stage = stageMap[sourceStage] || sourceStage || "diagnostic_reference";
  const credit = text(image.credit, 240);
  const isIllustration = /illustrative|illustration|krushiverse/i.test(credit) || /\.svg(?:\?|$)/i.test(text(image.url, 500));
  return {
    id: text(image.id, 80) || `visual_${index + 1}`,
    url: text(image.url, 500),
    title: text(image.title, 220) || "Crop reference",
    stage,
    caption: text(image.caption, 800),
    symptoms: text(image.symptoms, 800),
    credit,
    tag: text(image.tag, 120),
    evidence: isIllustration ? "illustration" : "field_photo",
  };
}

function diseaseStageModule(images, language) {
  const visuals = (images || []).map(normalizeImage).filter((image) => image && image.url);
  if (!visuals.length) return null;
  const isEn = language === "en";
  const isHi = language === "hi";

  const byState = (state) => visuals.find((v) => v.stage === state);
  const healthy = byState("healthy_reference");
  const early = byState("early_symptom");
  const established = byState("established_symptom");
  const severe = byState("severe_symptom");

  const stages = [
    {
      id: "healthy_baseline",
      label: isEn ? "Healthy baseline" : isHi ? "स्वस्थ संदर्भ" : "निरोगी संदर्भ",
      sequence: 1,
      state: "healthy_reference",
      evidence: healthy?.evidence || "guidance_only",
      image: healthy || undefined,
      signs: healthy?.symptoms ? [healthy.symptoms] : [isEn ? "Compare colour, new growth, and uniformity with unaffected plants." : isHi ? "स्वस्थ पौधों से रंग, नई वृद्धि और एकरूपता की तुलना करें।" : "निरोगी झाडांशी रंग, नवीन वाढ आणि एकसमानता तुलना करा."],
    },
    {
      id: "early_warning",
      label: isEn ? "Early warning" : isHi ? "शुरुआती लक्षण (Initial 5-10%)" : "सुरुवातीची चिन्हे (Initial 5-10%)",
      sequence: 2,
      state: "early_symptom",
      evidence: early?.evidence || "guidance_only",
      image: early || undefined,
      signs: early?.symptoms ? [early.symptoms] : isEn
        ? ["Inspect newly affected leaves and mark the first plants showing change.", "Photograph the same plants again after 24-48 hours."]
        : isHi
        ? ["नई प्रभावित पत्तियों की जांच करें और प्रभावित पौधों को चिह्नित करें।", "उन्हीं पौधों की 24-48 घंटों के बाद दोबारा फोटो लें।"]
        : ["नव्याने बाधित पाने तपासा आणि सुरुवातीची झाडे खूण करून ठेवा.", "त्याच झाडांचे २४-४८ तासांनी पुन्हा फोटो घ्या."],
    },
    {
      id: "visible_symptoms",
      label: isEn ? "Visible symptoms" : isHi ? "स्पष्ट लक्षण (Moderate 20-40%)" : "स्पष्ट लक्षणे (Moderate 20-40%)",
      sequence: 3,
      state: "established_symptom",
      evidence: established?.evidence || "guidance_only",
      image: established || undefined,
      signs: established?.symptoms ? [established.symptoms] : [isEn ? "Compare the affected plant with a healthy plant from the same field." : isHi ? "प्रभावित पौधे की उसी खेत के स्वस्थ पौधे से तुलना करें।" : "बाधित झाडाची त्याच शेतातील निरोगी झाडाशी तुलना करा."],
    },
    {
      id: "severe_or_spreading",
      label: isEn ? "Severe or spreading" : isHi ? "तीव्र या फैलते लक्षण (Severe >60%)" : "तीव्र किंवा पसरत असलेली लक्षणे (Severe >60%)",
      sequence: 4,
      state: "severe_symptom",
      evidence: severe?.evidence || "guidance_only",
      image: severe || undefined,
      signs: severe?.symptoms ? [severe.symptoms] : [isEn ? "Escalate when symptoms spread quickly, affect new growth, or appear across multiple field sections." : isHi ? "लक्षण तेजी से फैलने पर कृषि विशेषज्ञ से संपर्क करें।" : "लक्षणे वेगाने पसरल्यास, नवीन वाढ बाधित झाल्यास किंवा अनेक भागांत दिसल्यास तज्ञांकडे जा."],
    },
  ];

  return {
    id: "disease_progression",
    type: "stage_gallery",
    title: isEn ? "Crop health progression" : isHi ? "फसल स्वास्थ्य चरणवार प्रगति" : "पीक आरोग्याचा टप्प्यानुसार मागोवा",
    summary: isEn ? "Use images as comparison references. Only stages backed by an asset show an image." : isHi ? "तस्वीरें तुलना संदर्भ के रूप में उपयोग करें। केवल उपलब्ध साक्ष्य वाले चरण ही चित्र दिखाएंगे।" : "चित्रे तुलना-संदर्भ म्हणून वापरा. उपलब्ध पुरावा असलेल्या टप्प्यालाच चित्र दाखवले आहे.",
    stages: stages.filter((s) => s.image),
  };
}

function classifyTreatmentSection(section) {
  const value = `${section?.title || ""} ${section?.content || ""}`;
  if (hasAny(value, ["chemical", "insecticide", "fungicide", "रासायनिक", "कीटकनाशक", "बुरशीनाशक", "फवारणी डोस"])) return "chemical";
  if (hasAny(value, ["biological", "organic", "ipm", "जैविक", "सेंद्रिय", "एकात्मिक"])) return "cultural_biological";
  if (hasAny(value, ["safety", "caution", "दक्षता", "काळजी", "सुरक्षा", "महत्त्वाचे नियम"])) return "safety";
  return "management";
}

function legacySectionModules(sections, kind, language) {
  const safeSections = Array.isArray(sections) ? sections.slice(0, 10) : [];
  const isEn = language === "en";
  const isHi = language === "hi";

  if (kind === "crop_disease") {
    const treatmentItems = [];
    const safetyItems = [];
    safeSections.forEach((section, sectionIndex) => {
      const category = classifyTreatmentSection(section);
      splitItems(section.content).forEach((item, itemIndex) => {
        const payload = {
          ...item,
          id: `treatment_${sectionIndex + 1}_${itemIndex + 1}`,
          label: stripLeadingIcon(section.title) || (category === "chemical" ? "Chemical Option" : "Cultural / IPM"),
          category,
        };
        if (category === "safety") safetyItems.push(payload);
        else treatmentItems.push(payload);
      });
    });
    const modules = [];
    if (treatmentItems.length) modules.push({
      id: "treatment_options",
      type: "treatment_options",
      title: isEn ? "Management options" : isHi ? "प्रबंधन के विकल्प" : "व्यवस्थापनाचे पर्याय",
      summary: isEn ? "Start with field sanitation and monitoring. Use a pesticide only when the crop, target and formulation match the label." : isHi ? "खेत की स्वच्छता और निगरानी से शुरुआत करें। लेबल पर अनुशंसित होने पर ही कीटनाशक का प्रयोग करें।" : "शेत स्वच्छता व निरीक्षणापासून सुरुवात करा. पीक, लक्ष्य आणि फॉर्म्युलेशन लेबलशी जुळल्यावरच कीटकनाशक वापरा.",
      items: treatmentItems.slice(0, 14),
    });
    modules.push({
      id: "nutrition_support",
      type: "nutrition_plan",
      title: isEn ? "Nutrition during crop stress" : isHi ? "फसल तनाव के दौरान पोषण प्रबंधन" : "पीक ताणातील अन्नद्रव्य व्यवस्थापन",
      summary: isEn ? "Fertilizer does not cure an infection or pest attack. Keep nutrition supportive and based on crop stage and soil status." : isHi ? "उर्वरक संक्रमण या कीट को ठीक नहीं करता। पोषण को फसल अवस्था के अनुसार संतुलित रखें।" : "खतामुळे रोग किंवा कीड बरी होत नाही. अन्नद्रव्य नियोजन पीक अवस्था आणि मातीच्या स्थितीनुसार पूरक ठेवा.",
      items: [
        { id: "nutrition_1", timing: isEn ? "Now" : isHi ? "अभी" : "आत्ता", detail: isEn ? "Avoid an unplanned high-nitrogen dose; lush growth can worsen some pest and disease pressure." : isHi ? "अत्यधिक नाइट्रोजन का प्रयोग न करें; अत्यधिक कोमल वृद्धि कीटों को बढ़ा सकती है।" : "नियोजन नसलेला जास्त नत्राचा डोस टाळा; कोवळी वाढ काही रोग-कीड दबाव वाढवू शकते." },
        { id: "nutrition_2", timing: isEn ? "After diagnosis" : isHi ? "निदान के बाद" : "निदानानंतर", detail: isEn ? "Continue only the crop-stage fertilizer schedule supported by a soil test or local university recommendation." : isHi ? "मिट्टी परीक्षण या विश्वविद्यालय की सिफारिश के आधार पर ही उर्वरक दें।" : "माती परीक्षण किंवा स्थानिक विद्यापीठ शिफारशीवर आधारित पीक-अवस्थेचे खत वेळापत्रकच सुरू ठेवा." },
        { id: "nutrition_3", timing: isEn ? "Recovery check" : isHi ? "सुधार जांच" : "सुधारणा तपासणी", detail: isEn ? "Judge recovery from healthy new growth and reduced spread, not from old damaged leaves becoming green again." : isHi ? "पुरानी पत्तियों के हरे होने की बजाय नई स्वस्थ वृद्धि से सुधार का आकलन करें।" : "जुनी खराब पाने पुन्हा हिरवी होण्याऐवजी निरोगी नवीन वाढ आणि कमी झालेला प्रसार यावर सुधारणा मोजा." },
      ],
    });
    if (safetyItems.length) modules.push({ id: "field_safety", type: "checklist", title: isEn ? "Safety and field checks" : isHi ? "सुरक्षा और खेत की जांच" : "सुरक्षा आणि शेत तपासणी", items: safetyItems.slice(0, 8) });
    return modules;
  }

  if (kind === "fertilizer") {
    const recommendationItems = [];
    const safeguardItems = [];
    safeSections.forEach((section, sectionIndex) => {
      const isSafety = classifyTreatmentSection(section) === "safety";
      splitItems(section.content).forEach((item, itemIndex) => (isSafety ? safeguardItems : recommendationItems).push({
        ...item,
        id: `fertilizer_${sectionIndex + 1}_${itemIndex + 1}`,
        label: stripLeadingIcon(section.title) || "Recommendation",
      }));
    });
    const modules = [{
      id: "fertilizer_inputs",
      type: "input_requirements",
      title: isEn ? "Inputs needed for an exact dose" : isHi ? "सटीक मात्रा के लिए आवश्यक जानकारी" : "अचूक मात्रेसाठी आवश्यक माहिती",
      items: (isEn ? ["Crop and variety", "Growth stage or days after sowing", "Area and unit", "Soil-test N-P-K and pH", "Irrigation method"] : isHi ? ["फसल और किस्म", "वृद्धि चरण या बुवाई के दिन", "क्षेत्रफल और इकाई", "मिट्टी परीक्षण N-P-K और pH", "सिंचाई विधि"] : ["पीक आणि वाण", "वाढीची अवस्था किंवा पेरणीनंतरचे दिवस", "क्षेत्र आणि एकक", "माती परीक्षणातील N-P-K आणि pH", "सिंचन पद्धत"]).map((detail, index) => ({ id: `input_${index + 1}`, detail })),
    }];
    if (recommendationItems.length) modules.push({ id: "fertilizer_plan", type: "nutrition_plan", title: isEn ? "Stage-aware nutrition plan" : isHi ? "चरणवार पोषण योजना" : "टप्प्यानुसार अन्नद्रव्य योजना", items: recommendationItems.slice(0, 14) });
    if (safeguardItems.length) modules.push({ id: "fertilizer_safety", type: "checklist", title: isEn ? "Application safeguards" : isHi ? "उपयोग सावधानियां" : "वापरातील काळजी", items: safeguardItems.slice(0, 8) });
    return modules;
  }

  return safeSections.map((section, index) => ({
    id: `section_${index + 1}`,
    type: kind === "scheme" ? "eligibility_steps" : kind === "weather" ? "forecast" : kind === "market" ? "market_data" : "key_points",
    title: stripLeadingIcon(section.title) || "Details",
    tone: section.color || "neutral",
    items: splitItems(section.content),
  })).filter((module) => module.items.length);
}

function actionPlanModule(kind, language) {
  if (kind !== "crop_disease") return null;
  const isEn = language === "en";
  const isHi = language === "hi";
  return {
    id: "next_actions",
    type: "action_plan",
    title: isEn ? "What to do next" : isHi ? "आगे क्या करें" : "पुढे काय करावे",
    items: [
      { id: "action_1", timing: isEn ? "Now" : isHi ? "अभी" : "आत्ता", detail: isEn ? "Inspect both affected and healthy plants; record crop age, affected area, recent rain and products already applied." : isHi ? "प्रभावित और स्वस्थ दोनों पौधों की जांच करें; फसल की आयु, प्रभावित क्षेत्र और पहले किए गए छिड़काव को नोट करें।" : "बाधित व निरोगी दोन्ही झाडे तपासा; पीक वय, बाधित क्षेत्र, अलीकडील पाऊस आणि वापरलेली उत्पादने नोंदवा." },
      { id: "action_2", timing: isEn ? "Within 24 hours" : isHi ? "24 घंटों में" : "२४ तासांत", detail: isEn ? "Isolate or remove badly affected material only when the suspected problem and local recommendation support it." : isHi ? "गंभीर रूप से प्रभावित पौधों को अलग करें या नष्ट करें।" : "संशयित समस्या आणि स्थानिक शिफारस योग्य असल्यासच तीव्र बाधित भाग वेगळा करा किंवा काढा." },
      { id: "action_3", timing: isEn ? "After 48-72 hours" : isHi ? "48-72 घंटों बाद" : "४८-७२ तासांनी", detail: isEn ? "Recheck spread on marked plants. Escalate if new growth is affected or incidence continues to rise." : isHi ? "चिह्नित पौधों पर फैलाव की पुन: जांच करें। यदि नई पत्तियां प्रभावित हों तो विशेषज्ञ से सलाह लें।" : "खूण केलेल्या झाडांवरील प्रसार पुन्हा तपासा. नवीन वाढ बाधित होत असल्यास किंवा प्रादुर्भाव वाढत असल्यास तज्ञांकडे जा." },
    ],
  };
}

function normalizeSources(response = {}) {
  const raw = Array.isArray(response.sources) ? response.sources : Array.isArray(response.citations) ? response.citations : [];
  const sources = raw.slice(0, 8).map((source, index) => ({
    id: text(source?.id, 80) || `source_${index + 1}`,
    title: text(source?.title || source?.source || source?.origin, 240) || `Source ${index + 1}`,
    publisher: text(source?.publisher || source?.origin || source?.source, 160),
    url: text(source?.url, 2000),
    excerpt: text(source?.excerpt || source?.content || source?.snippet, 600),
    fetched_at: text(source?.fetched_at, 80),
    source_id: text(source?.source_id, 80),
    score: Number.isFinite(Number(source?.score)) ? Number(source.score) : null,
    evidence_level: text(source?.evidence_level, 40) || "reference",
  }));
  return sources.slice(0, 8);
}

function localizedSuggestions(kind, crop, language, { isVision = false } = {}) {
  const cropLabel = crop || (language === "en" ? "this crop" : language === "hi" ? "इस फसल का" : "या पिकाचे");
  const english = {
    crop_disease: isVision
      ? ["What photos are needed to confirm this?", `Build a 7-day monitoring plan for ${cropLabel}`, "Which treatments require label verification?"]
      : ["What is the first IPM step I should take?", `Build a 7-day monitoring plan for ${cropLabel}`, "Which treatments require label verification?"],
    fertilizer: ["Calculate this for my acreage", "Adjust this using my soil-test values", "Create a stage-wise fertigation schedule"],
    weather: ["Show the safest spray window", "Should I irrigate this week?", "Summarize rain risk by day"],
    market: ["Compare nearby markets", "What costs should I deduct before selling?", "Show the source and data time"],
    scheme: ["Check my eligibility", "List the required documents", "Show the official application steps"],
    default: ["Give me a step-by-step plan", "What information would improve this answer?", "Show the supporting sources"],
  };
  const hindi = {
    crop_disease: ["सटीक पहचान के लिए क्या सावधानियां जरूरी हैं?", `${cropLabel} 7 दिनों की निगरानी योजना दें`, "किन उपचारों के लिए लेबल जांच आवश्यक है?"],
    fertilizer: ["मेरे खेत के क्षेत्रफल के लिए मात्रा बताएं", "मृदा परीक्षण रिपोर्ट के अनुसार योजना बदलें", "अवस्था अनुसार ड्रिप/फर्टिगेशन समय सारिणी दें"],
    weather: ["छिड़काव के लिए सुरक्षित समय बताएं", "क्या इस सप्ताह सिंचाई करनी चाहिए?", "दिनवार बारिश का जोखिम बताएं"],
    market: ["आसपास की मंडियों के भाव की तुलना करें", "बिक्री से पहले कौन से खर्च घटाएं?", "डेटा स्रोत और समय दिखाएं"],
    scheme: ["मेरी पात्रता की जांच करें", "आवश्यक दस्तावेजों की सूची दें", "आधिकारिक आवेदन प्रक्रिया दिखाएं"],
    default: ["कदम-दर-कदम कार्य योजना दें", "अधिक सटीक उत्तर के लिए क्या जानकारी चाहिए?", "आधार स्रोत दिखाएं"],
  };
  const marathi = {
    crop_disease: ["निदान निश्चित करण्यासाठी कोणती काळजी हवी?", `${cropLabel} ७ दिवसांचे निरीक्षण नियोजन द्या`, "कोणते उपचार लेबलवर तपासणे आवश्यक आहे?"],
    fertilizer: ["माझ्या क्षेत्रासाठी मात्रा मोजा", "माती परीक्षणानुसार योजना बदला", "टप्प्यानुसार फर्टिगेशन वेळापत्रक द्या"],
    weather: ["फवारणीसाठी सुरक्षित वेळ सांगा", "या आठवड्यात सिंचन करावे का?", "दिवसानुसार पावसाचा धोका सांगा"],
    market: ["जवळच्या बाजारांची तुलना करा", "विक्रीपूर्वी कोणते खर्च वजा करावेत?", "डेटा स्रोत आणि वेळ दाखवा"],
    scheme: ["माझी पात्रता तपासा", "आवश्यक कागदपत्रे सांगा", "अधिकृत अर्ज प्रक्रिया दाखवा"],
    default: ["टप्प्याटप्प्याने कृती योजना द्या", "अधिक अचूक उत्तरासाठी कोणती माहिती हवी?", "आधार स्रोत दाखवा"],
  };
  const set = language === "en" ? english : language === "hi" ? hindi : marathi;
  return (set[kind] || set.default).map((label, index) => ({ id: `suggestion_${index + 1}`, label, query: label, kind: "follow_up" }));
}

function safetyBlock(kind, response = {}, language = "en") {
  const existing = response.safety && typeof response.safety === "object" ? response.safety : {};
  const notices = Array.isArray(existing.notices) ? existing.notices.map((notice) => text(notice, 500)).filter(Boolean) : [];
  let level = text(existing.level, 30) || "standard";
  if (["crop_disease", "fertilizer"].includes(kind)) {
    level = "caution";
    notices.push(
      language === "en"
        ? "Verify crop, target organism, formulation, dose, pre-harvest interval and local registration on the product label."
        : language === "hi"
        ? "उत्पाद लेबल पर फसल, लक्षित कीट/रोग, फॉर्म्युलेशन, मात्रा, तुड़ाई पूर्व अंतराल (PHI) और स्थानीय पंजीकरण की जांच करें।"
        : "उत्पादन लेबलवर पीक, लक्ष्य कीड/रोग, फॉर्म्युलेशन, मात्रा, काढणीपूर्व अंतर आणि स्थानिक नोंदणी तपासा."
    );
    notices.push(
      language === "en"
        ? "Use PPE and keep people, livestock and water sources away during mixing and application."
        : language === "hi"
        ? "दवा मिलाते और छिड़काव करते समय PPE किट पहनें तथा लोगों, मवेशियों और जल स्रोतों को दूर रखें।"
        : "मिश्रण व वापर करताना PPE वापरा आणि माणसे, पशुधन व जलस्रोत दूर ठेवा."
    );
  }
  if (existing.disclaimer && !["market", "weather", "scheme", "greeting", "identity"].includes(kind)) {
    notices.push(
      language === "en"
        ? "This is general guidance, not an individual prescription."
        : language === "hi"
        ? "यह सामान्य मार्गदर्शन है, व्यक्तिगत नुस्खा नहीं।"
        : "हे सामान्य मार्गदर्शन आहे, वैयक्तिक प्रिस्क्रिप्शन नाही."
    );
  }
  return {
    level,
    notices: [...new Set(notices)],
    escalation: text(existing.escalation, 700) || (kind === "crop_disease"
      ? language === "en"
        ? "Seek a local agriculture officer or plant clinic when symptoms spread rapidly, the crop is near harvest, or the diagnosis is uncertain."
        : language === "hi"
        ? "यदि लक्षण तेजी से फैल रहे हों, फसल कटाई के करीब हो या निदान अनिश्चित हो, तो स्थानीय कृषि अधिकारी या कृषि विज्ञान केंद्र से संपर्क करें।"
        : "लक्षणे वेगाने पसरत असल्यास, पीक काढणीजवळ असल्यास किंवा निदान अनिश्चित असल्यास स्थानिक कृषी अधिकारी किंवा वनस्पती चिकित्सालयाशी संपर्क करा."
      : undefined),
  };
}

function refineChatResponse(response = {}, context = {}) {
  const safeResponse = response && typeof response === "object" ? response : {};
  const { think: _privateReasoning, ...publicResponse } = safeResponse;
  const premium = safeResponse.premium && typeof safeResponse.premium === "object" ? safeResponse.premium : {};
  const query = text(context.query || safeResponse.query || safeResponse.user_query, 2000);
  const language = text(context.language || safeResponse.language, 12) || detectLanguageInternal(query);
  const kind = inferResponseKind(safeResponse, query, context.intent);
  const crop = inferCrop(query, safeResponse);
  const answer = text(safeResponse.answer || safeResponse.answer_clean || premium.direct_answer, 12000);
  const directAnswer = text(premium.direct_answer || safeResponse.answer_clean || answer, 6000);
  const rawTitle = stripLeadingIcon(premium.title);
  let title = rawTitle;
  if (!title || (kind === "market" && (title.includes("मार्गदर्शन") || title.includes("guidance")))) {
    if (kind === "market") {
      title = language === "hi" ? (crop ? `${crop} — मंडी भाव` : "प्रमुख मंडी भाव") : language === "en" ? (crop ? `${crop} — Mandi Rates` : "Mandi Market Rates") : (crop ? `${crop} — बाजारभाव` : "प्रमुख बाजारभाव");
    } else if (kind === "crop_disease") {
      title = "Crop health guidance";
    } else {
      title = rawTitle || "AI Krushi Mitra response";
    }
  }
  const images = premium.images || safeResponse.images || [];
  const existingModules = Array.isArray(safeResponse.modules) ? safeResponse.modules.filter((module) => module && typeof module === "object") : [];
  const modules = [...existingModules];
  if (!existingModules.length) {
    const actionPlan = actionPlanModule(kind, language);
    if (actionPlan) modules.push(actionPlan);
    const stages = (kind === "crop_disease" || (Array.isArray(images) && images.length > 0)) ? diseaseStageModule(images, language) : null;
    if (stages) modules.push(stages);
    modules.push(...legacySectionModules(premium.sections, kind, language));
  }

  const requestId = text(context.requestId || safeResponse.request_id, 120);
  const traceMeta = premium.meta || {};
  return {
    ...publicResponse,
    schema_version: RESPONSE_SCHEMA_VERSION,
    response_id: requestId ? stableId("resp", requestId) : text(safeResponse.response_id, 120) || stableId("resp", ""),
    request_id: requestId || undefined,
    user_query: query || undefined,
    status: safeResponse.status || (answer ? "complete" : "needs_context"),
    kind,
    language,
    context: { crop, location: text(safeResponse.location || traceMeta.city, 120) || null },
    images: Array.isArray(images) ? images : [],
    premium: {
      ...premium,
      images: Array.isArray(images) ? images : [],
    },
    summary: {
      title: text(safeResponse.summary?.title, 240) || title,
      answer: text(safeResponse.summary?.answer, 6000) || directAnswer,
      confidence: safeResponse.summary?.confidence || confidenceBlock(safeResponse, kind, language),
      urgency: text(safeResponse.summary?.urgency, 40) || (kind === "crop_disease" ? "inspect_promptly" : "routine"),
    },
    modules,
    sources: normalizeSources(safeResponse),
    safety: safetyBlock(kind, safeResponse, language),
    suggestions: Array.isArray(safeResponse.suggestions) && safeResponse.suggestions.length
      ? safeResponse.suggestions.slice(0, 6)
      : localizedSuggestions(kind, crop, language, {
        isVision: Boolean(safeResponse.is_vision_diagnosis || safeResponse.needs_more_photos || String(safeResponse.mode || "").includes("vision")),
      }),
    trace: {
      mode: text(safeResponse.trace?.mode || safeResponse.mode || traceMeta.mode, 80),
      model: text(safeResponse.trace?.model || safeResponse.model_variant || traceMeta.model_variant || traceMeta.model_name, 140),
      neural: typeof safeResponse.trace?.neural === "boolean" ? safeResponse.trace.neural : typeof traceMeta.neural === "boolean" ? traceMeta.neural : Boolean(safeResponse.neural_used),
      cached: Boolean(context.cached || safeResponse.trace?.cached || traceMeta.cache_hit),
      latency_ms: Number.isFinite(Number(safeResponse.trace?.latency_ms ?? safeResponse.latency_ms ?? traceMeta.latency_ms)) ? Number(safeResponse.trace?.latency_ms ?? safeResponse.latency_ms ?? traceMeta.latency_ms) : null,
    },
  };
}

module.exports = {
  RESPONSE_SCHEMA_VERSION,
  inferResponseKind,
  refineChatResponse,
};
