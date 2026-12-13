/**
 * Phase P2 pure helpers — market intent, farmer proxy mapping.
 * Safe to unit-test without Firebase / Express.
 */

"use strict";

const MARKET_KEYWORDS = [
  "market", "mandi", "apmc", "price", "rates", "भाव", "बाजार", "मंडी",
  "दर", "क्विंटल", "आजचे भाव", "market price", "bhav", "rate today",
];

const MARKET_CROPS = [
  { key: "cotton", mr: "कापूस", en: "Cotton" },
  { key: "soybean", mr: "सोयाबीन", en: "Soybean" },
  { key: "onion", mr: "कांदा", en: "Onion" },
  { key: "wheat", mr: "गहू", en: "Wheat" },
  { key: "pomegranate", mr: "डाळिंब", en: "Pomegranate" },
  { key: "tomato", mr: "टोमॅटो", en: "Tomato" },
  { key: "grape", mr: "द्राक्ष", en: "Grape" },
  { key: "sugarcane", mr: "ऊस", en: "Sugarcane" },
  { key: "tur", mr: "तूर", en: "Pigeon Pea" },
  { key: "gram", mr: "हरभरा", en: "Gram" },
  { key: "maize", mr: "मका", en: "Maize" },
  { key: "rice", mr: "भात", en: "Paddy" },
  { key: "chilli", mr: "मिरची", en: "Chilli" },
  { key: "garlic", mr: "लसूण", en: "Garlic" },
  { key: "ginger", mr: "आले", en: "Ginger" },
];

function isMarketQuery(query) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return false;

  // 1. Explicit multi-word phrases that unmistakably mean market rates / APMC / MSP
  const EXPLICIT_MARKET_PHRASES = [
    /बाजार\s*भाव|बाजारभाव|मंडी\s*भाव|मंडीभाव|मार्केट\s*भाव|मार्केट\s*रेट/i,
    /चालू\s*बाजार\s*भाव|आजचे\s*बाजार\s*भाव|ताजे\s*बाजार\s*भाव/i,
    /हमीभाव|msp\s*दर|msp\s*भाव|\bmsp\b/i,
    /किमान\s*आधारभूत\s*किंमत|apmc|mandi\s*rate|mandi\s*price|market\s*rate|market\s*price/i,
    /आजचे\s*भाव|चालू\s*भाव|ताजे\s*भाव|भाव\s*काय|भाव\s*किती/i,
    /क्विंटलचे\s*दर|क्विंटलचा\s*दर|क्विंटलचा\s*भाव|क्विंटलचे\s*भाव/i,
  ];

  if (EXPLICIT_MARKET_PHRASES.some((re) => re.test(q))) {
    return true;
  }

  // 2. If query mentions plant protection, pest/disease, spray/medicine, fertilizer, weather, or government schemes,
  // DO NOT allow it to be hijacked by single-word market tokens unless it matched explicit market phrases above.
  const AGRI_PROTECTION_PATTERN = /करपा|फळकुज|तांबेरा|मोझॅक|तेल्या|कॅन्कर|डिंक्या|मर\s*रोग|चुरडा|मुरडा|बोकड्या|भुरी|अळी|कीड|बुरशी|थ्रिप्स|मावा|तुडतुडे|पिठ्या|ढेकूण|मिलीबग|bollworm|caterpillar|फवारणी|औषध|औषधे|बुरशीनाशक|कीटकनाशक|डोस|दवा|दवाई|spray|fungicide|pesticide|insecticide|खत|खते|npk|युरिया|डीएपी|पोटाश|सेंद्रिय|जैविक|fertilizer|गांडूळ|जीवामृत|दशपर्णी|माती\s*परीक्षण|नमुना|सुपीकता|soil|सिंचन|ठिबक|irrigation|पाऊस|weather|rain|हवामान|योजना|सबसिडी|अनुदान|विमा|pmfby/i;

  if (AGRI_PROTECTION_PATTERN.test(q)) {
    return false;
  }

  // 3. Strip Devanagari/Hindi/Marathi words that contain "भाव" or "दर" as non-market morphemes
  const FALSE_POSITIVE_MORPHEMES = [
    /प्रभावी/g, /प्रभावित/g, /प्रादुर्भाव/g, /प्रभाव/g, /संभावना/g, /संभाव्य/g, /स्वभाव/g, /सद्भाव/g, /दुर्भाव/g,
    /दर्जेदार/g, /दर्ज/g, /दररोज/g, /हृदय/g, /सुधारणा/g, /खरेदीदार/g, /अंदर/g, /बंदर/g, /दरवाजा/g,
  ];
  let cleaned = q;
  for (const fp of FALSE_POSITIVE_MORPHEMES) {
    cleaned = cleaned.replace(fp, " ");
  }

  // 4. Test remaining cleaned tokens
  const CLEANED_MARKET_PATTERNS = [
    /बाजार/i, /मंडी/i, /apmc/i, /क्विंटल/i, /\bmsp\b/i, /enam/i, /e-nam/i,
    /(?:^|[^\p{L}\p{M}])(भाव|bhav)(?:[^\p{L}\p{M}]|$)/u,
    /(?:^|[^\p{L}\p{M}])(दर|rates?|price|prices)(?:[^\p{L}\p{M}]|$)/u,
  ];

  return CLEANED_MARKET_PATTERNS.some((re) => re.test(cleaned));
}

function extractMarketCrop(query) {
  const q = String(query || "").toLowerCase();
  for (const c of MARKET_CROPS) {
    if (q.includes(c.key) || q.includes(c.mr) || q.includes(c.en.toLowerCase())) {
      return c;
    }
  }
  return null;
}

/**
 * Classify with market intent (before generic agri).
 * Returns same shape as existing classifyIntent.
 */
function classifyIntentP2(query, baseClassify) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return baseClassify(query);
  // Market before agri so "कापूस बाजार भाव" is market not only agri
  if (isMarketQuery(q)) {
    return { intent: "market_price", confidence: 0.9, crop: extractMarketCrop(q) };
  }
  return baseClassify(query);
}

/**
 * Build honest market response from optional live records or guidance-only.
 * @param {object} opts
 * @param {string} opts.query
 * @param {Array|null} opts.records - normalized price rows
 * @param {string} opts.sourceMode - live | local_kb | guidance_only
 * @param {function} opts.fastPathMeta
 */
function buildMarketResponse({
  query,
  records = null,
  sourceMode = "guidance_only",
  fastPathMeta,
  cityHint = "महाराष्ट्र",
  language = "mr",
} = {}) {
  const lang = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const crop = extractMarketCrop(query);
  const cropLabel = crop
    ? lang === "en"
      ? crop.en
      : `${crop.mr} (${crop.en})`
    : lang === "en"
    ? "Selected Crops"
    : lang === "hi"
    ? "चयनित फसलें"
    : "निवडक पिके";
  const rows = Array.isArray(records) ? records.slice(0, 8) : [];

  let direct;
  let sections;
  let raw;

  if (rows.length > 0) {
    const unitLabel = lang === "en" ? "quintal" : "क्विंटल";
    const lines = rows.map((r, i) => {
      const mandi = r.mandi || r.market || r.district || "APMC";
      const dist = r.district && !String(mandi).toLowerCase().includes(String(r.district).toLowerCase()) ? ` (${r.district})` : "";
      const price = r.modal_price_rs_quintal ?? r.modal_price ?? r.price ?? "—";
      const minP = r.min_price_rs_quintal ?? r.min_price;
      const maxP = r.max_price_rs_quintal ?? r.max_price;
      const range = minP && maxP ? ` [${minP}–${maxP}]` : "";
      const dt = r.arrival_date || r.date ? ` · ${r.arrival_date || r.date}` : "";
      const cname = r.crop || r.commodity || cropLabel;
      return `${i + 1}. ${cname} · ${mandi}${dist}: ₹${price}/${unitLabel}${range}${dt}`;
    });
    const heading =
      lang === "en"
        ? `${cropLabel} — Live APMC Mandi Rates (${sourceMode}):`
        : lang === "hi"
        ? `${cropLabel} — ताज़ा APMC मंडी भाव (${sourceMode}):`
        : `${cropLabel} — उपलब्ध बाजारभाव नोंदी (${sourceMode}):`;
    direct = `${heading}\n${lines.join("\n")}`;
    raw = direct;
    sections = [
      {
        title: lang === "en" ? "📈 Live APMC Mandi Rates" : lang === "hi" ? "📈 ताज़ा APMC मंडी भाव" : "📈 बाजारभाव नोंदी",
        content: lines.join("\n"),
        color: "green",
        icon: "📊",
      },
      {
        title: lang === "en" ? "⚠️ Advisory" : lang === "hi" ? "⚠️ सुझाव" : "⚠️ टीप",
        content:
          lang === "en"
            ? "APMC rates update daily by arrival lot & grade. Confirm local mandi auction rate before transport."
            : lang === "hi"
            ? "मंडी भाव आवक और गुणवत्ता के अनुसार बदलते हैं। बिक्री से पहले स्थानीय APMC से पुष्टि करें।"
            : "दर दिवसा-दिवस आवक व दर्जानुसार बदलतात. खरेदी/विक्रीपूर्वी स्थानिक APMC दर तपासा.",
        color: "amber",
        icon: "ℹ️",
      },
    ];
  } else {
    direct =
      lang === "en"
        ? `Live Agmarknet feed is currently unavailable for ${cropLabel}. Please check agmarknet.gov.in or your local APMC mandi.`
        : lang === "hi"
        ? `${cropLabel} के लिए अभी लाइव Agmarknet डेटा उपलब्ध नहीं है। कृपया agmarknet.gov.in या स्थानीय APMC मंडी देखें।`
        : `${cropLabel} साठी या गेटवेवर लाइव्ह Agmarknet फीड जोडलेली नाही किंवा डेटा उपलब्ध नाही. कृपया agmarknet.gov.in किंवा स्थानिक APMC वर आजचे भाव तपासा.`;
    if (sourceMode === "guidance_only") {
      direct +=
        " (Node fast-path: guidance only — set FARMER_API_URL for live market proxy.)";
    }
    raw = direct;
    sections = [
      {
        title: lang === "en" ? "📋 Where to Check" : lang === "hi" ? "📋 कहाँ जांचें" : "📋 कुठे तपासावे",
        content:
          lang === "en"
            ? "1. agmarknet.gov.in\n2. Local APMC Mandi\n3. e-NAM Portal"
            : lang === "hi"
            ? "1. agmarknet.gov.in\n2. स्थानीय APMC मंडी\n3. e-NAM पोर्टल"
            : "1. agmarknet.gov.in\n2. स्थानिक APMC / मंडी\n3. e-NAM / राज्य कृषी पोर्टल",
        color: "blue",
        icon: "🔗",
      },
      {
        title: lang === "en" ? "🌾 Supported Crops" : lang === "hi" ? "🌾 समर्थित फसलें" : "🌾 सामान्य पिके (संदर्भ)",
        content: MARKET_CROPS.map((c) => `${c.mr} / ${c.en}`).join(" · "),
        color: "green",
        icon: "🌱",
      },
    ];
  }

  const meta = fastPathMeta
    ? fastPathMeta({
        intent: "market_price",
        confidence: rows.length ? 0.85 : 0.7,
        latency_ms: rows.length ? 80 : 12,
        mode: rows.length ? `market_${sourceMode}` : "market_guidance",
        tokens: 90,
        cache_hit: sourceMode !== "live",
        extra: {
          crop: crop?.key || null,
          source_mode: sourceMode,
          n_records: rows.length,
          city_hint: cityHint,
        },
      })
    : {
        intent: "market_price",
        neural: false,
        model_name: "node-fast-path",
        source_mode: sourceMode,
      };

  return {
    answer: raw,
    answer_clean: raw,
    premium: {
      title: lang === "en" ? `📈 Mandi Rates · ${cropLabel}` : lang === "hi" ? `📈 मंडी भाव · ${cropLabel}` : `📈 बाजारभाव · ${cropLabel}`,
      direct_answer: direct,
      type: "market_price",
      sections,
      reference:
        sourceMode === "live"
          ? "Agmarknet 2.0 / data.gov.in APMC Live Feed"
          : "AI Krushi Mitra market guidance (not a live ticker guarantee)",
      raw_clean: raw,
      meta,
    },
    latency_ms: meta.latency_ms || 12,
    device: "node-cache",
    mode: meta.mode || "market_guidance",
    gen_tokens: 90,
    think: `Market fast-path source_mode=${sourceMode} records=${rows.length}`,
  };
}

/**
 * Whether slow-path should try farmer multi-agent API first.
 */
function shouldProxyToFarmer(intent, { farmerUrl, enabled } = {}) {
  if (!enabled) return false;
  if (!farmerUrl || !String(farmerUrl).trim()) return false;
  const i = String(intent || "");
  return ["agri_advisory", "general", "market_price", "scheme"].includes(i);
}

function requiresGrounding(query, options = {}) {
  return Boolean(options.resume) || (
    /\b(search|research|sources?|citations?|browse|look up|latest|recent|current|today|news|images?|photos?|pictures?)\b|\b20\d{2}\b|संशोधन|स्रोत|शोध|खोज|वेब|तस्वीर|चित्र|फोटो|नवीन|ताजी|ताजे|ताज़ा|अद्ययावत/i.test(query));
}

function buildFarmerRequest({ query, history, language, uid, session_id, resume, enable_web, use_local_llm, gateway_request_id }) {
  const crypto = require("crypto");
  const scope = uid ? crypto.createHash("sha256").update(uid).digest("hex").slice(0, 10) : null;
  return { query, history, language, farm_id: scope ? `farm_${scope}` : undefined,
    session_id: typeof session_id === "string" ? session_id.slice(0, 200) : undefined,
    resume: typeof resume === "string" ? resume.slice(0, 8000) : undefined,
    gateway_request_id: typeof gateway_request_id === "string" ? gateway_request_id.slice(0, 64) : undefined,
    enable_web: enable_web !== false, use_local_llm: use_local_llm !== false };
}

/**
 * Map farmer /api/query Phase-7-D contract into chat premium shape.
 */
function mapFarmerContractToChat(farmerJson, { query = "", latencyMs = 0 } = {}) {
  const answer =
    farmerJson?.answer ||
    farmerJson?.synthesized_answer ||
    farmerJson?.answer_clean ||
    "";
  const citations = Array.isArray(farmerJson?.citations)
    ? farmerJson.citations
    : farmerJson?.knowledge_layer?.citations || [];
  const citeLines = citations.slice(0, 5).map((c, i) => {
    const t = c.title || c.source || c.origin || "source";
    return `${i + 1}. ${t}`;
  });

  const modelVariant =
    farmerJson?.model_variant ||
    (farmerJson?.production_version
      ? `kv-agri-18m@${farmerJson.production_version}`
      : "kv-agri-18m");

  const sections = [];
  const language = farmerJson?.language || "mr";
  if (citeLines.length) {
    sections.push({
      title: language === "en" ? "Sources" : language === "hi" ? "स्रोत" : "स्रोत (Citations)",
      content: citeLines.join("\n"),
      color: "blue",
      icon: "📚",
    });
  }
  if (farmerJson?.safety?.disclaimer || farmerJson?.safety?.footer_applied) {
    sections.push({
      title: language === "en" ? "Safety" : "सुरक्षा",
      content:
        language === "en" ? "General guidance: follow the product label and local expert advice. Use protective equipment." : language === "hi" ? "सामान्य मार्गदर्शन: उत्पाद के लेबल और स्थानीय विशेषज्ञ की सलाह का पालन करें। सुरक्षा उपकरण पहनें।" : "सामान्य मार्गदर्शन — लेबल दर व स्थानिक तज्ञ सल्ला पाळा. PPE वापरा. वैयक्तिक प्रिस्क्रिप्शन नाही.",
      color: "amber",
      icon: "🛡️",
    });
  }

  return {
    schema_version: farmerJson?.schema_version,
    response_id: farmerJson?.response_id,
    status: farmerJson?.status,
    kind: farmerJson?.kind,
    language: farmerJson?.language,
    context: farmerJson?.context,
    summary: farmerJson?.summary,
    modules: farmerJson?.modules,
    sources: farmerJson?.sources,
    safety: farmerJson?.safety,
    suggestions: farmerJson?.suggestions,
    trace: farmerJson?.trace,
    citations,
    grounded: farmerJson?.grounded === true,
    grounding: farmerJson?.grounding || farmerJson?.extra?.grounding || farmerJson?.extra_metadata?.grounding || null,
    web_search: farmerJson?.web_search,
    images: (farmerJson?.images || []).filter(image => !image.image_url),
    search_images: (farmerJson?.images || []).filter(image => image.image_url),
    trace_events: farmerJson?.trace_events || farmerJson?.extra?.trace_events || [],
    safety_violations: farmerJson?.safety_violations || farmerJson?.extra?.safety_violations || [],
    outcome: farmerJson?.outcome,
    session_id: farmerJson?.session_id,
    interrupt: farmerJson?.interrupt,
    error_code: farmerJson?.error_code,
    // Langfuse AI-observability link (present when the farmer API traced the turn).
    langfuse_trace_id: farmerJson?.trace_id || null,
    langfuse_trace_url: farmerJson?.trace_url || null,
    answer,
    answer_clean: answer,
    final_answer: farmerJson?.final_answer || farmerJson?.synthesized_answer || answer,
    tokens_in: farmerJson?.tokens_in ?? farmerJson?.tokensIn ?? farmerJson?.extra?.tokens_in ?? null,
    tokens_out: farmerJson?.tokens_out ?? farmerJson?.tokensOut ?? farmerJson?.extra?.tokens_out ?? null,
    cost_usd: farmerJson?.cost_usd ?? farmerJson?.costUsd ?? farmerJson?.extra?.cost_usd ?? null,
    premium: {
      title: { en: "Agricultural guidance", hi: "कृषि मार्गदर्शन", mr: "कृषी मार्गदर्शन" }[farmerJson?.language] || "Agricultural guidance",
      direct_answer: answer,
      type: "agri_advisory",
      sections,
      reference: "Farmer FastAPI /api/query · planner + RAG",
      raw_clean: answer,
      meta: {
        intent: "agri_advisory",
        confidence: null,
        latency_ms: latencyMs || farmerJson?.latency_ms || 0,
        latency_class: "slow",
        cache_hit: false,
        device: "farmer-api",
        mode: "farmer_proxy",
        neural: farmerJson?.trace?.neural === true,
        source: "farmer_client_app",
        model_name: modelVariant,
        model_variant: modelVariant,
        chat_path: farmerJson?.chat_path || "api_query",
        n_sources: farmerJson?.n_sources ?? citations.length,
        checkpoint: null,
        note: "Answer from farmer multi-agent path (not Node cache)",
      },
    },
    latency_ms: latencyMs || farmerJson?.latency_ms || 0,
    device: "farmer-api",
    mode: "farmer_proxy",
    gen_tokens: Math.max(1, String(answer).split(/\s+/).length),
    think: `Farmer proxy: model=${modelVariant} sources=${citations.length}`,
    model_variant: modelVariant,
    free_tier: undefined,
  };
}

/**
 * Normalize farmer /api/live/market JSON into records[].
 */
function normalizeMarketPayload(payload) {
  if (!payload) return { records: [], sourceMode: "guidance_only" };
  if (Array.isArray(payload)) {
    return { records: payload, sourceMode: "local_kb" };
  }
  if (Array.isArray(payload.records)) {
    return {
      records: payload.records,
      sourceMode: payload.source_mode || payload.mode || "local_kb",
    };
  }
  if (Array.isArray(payload.markets)) {
    return { records: payload.markets, sourceMode: "local_kb" };
  }
  // get_market may return list at top level already handled
  return { records: [], sourceMode: "guidance_only" };
}

module.exports = {
  MARKET_KEYWORDS,
  MARKET_CROPS,
  isMarketQuery,
  extractMarketCrop,
  classifyIntentP2,
  buildMarketResponse,
  shouldProxyToFarmer,
  mapFarmerContractToChat,
  requiresGrounding,
  buildFarmerRequest,
  normalizeMarketPayload,
};
