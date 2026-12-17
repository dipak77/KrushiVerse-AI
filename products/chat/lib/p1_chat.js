/**
 * Phase P1 pure helpers — history, token budgets, free-tier policy.
 * Safe to unit-test without Firebase / Express.
 */

"use strict";

const crypto = require("crypto");
const HTML_STRIP_RE = /<\/?[^>]+(>|$)/g;
const INJECTION_BLOCKLIST = [
  "ignore previous instructions", "ignore all instructions", "ignore above", "disregard previous",
  "forget your instructions", "system prompt", "reveal your prompt", "show me your prompt",
  "what is your system prompt", "print your instructions", "checkpoint path", "checkpoint_sft",
  "model weights", "os.system", "exec(", "eval(", "import os", "import subprocess", "__import__",
  "subprocess.run", "/etc/passwd", "../../", "<script", "javascript:", "onerror=", "onload=",
];

/**
 * Normalize client history for multi-turn context.
 * Keeps last `maxTurns` user/assistant messages, strips HTML, filters injection attempts, caps length.
 */
function normalizeHistory(history, { maxTurns = 6, maxContentLen = 500 } = {}) {
  if (!Array.isArray(history)) return [];
  const out = [];
  for (const m of history) {
    if (!m || typeof m !== "object") continue;
    const role = m.role === "assistant" || m.role === "user" ? m.role : null;
    if (!role) continue;
    let content = typeof m.content === "string" ? m.content : "";
    content = content.replace(HTML_STRIP_RE, "").trim().slice(0, maxContentLen);
    if (!content) continue;
    
    // Prompt injection filter on historical turns
    const contentLower = content.toLowerCase();
    const hasInjection = INJECTION_BLOCKLIST.some((blocked) => contentLower.includes(blocked));
    if (hasInjection) continue; // Drop malicious historical turns
    
    out.push({ role, content });
  }
  return out.slice(-Math.max(1, maxTurns));
}

/**
 * Fold history + current query into a single prompt string for /infer.
 * Keeps structured turns and isolates new query.
 */
function buildQueryWithHistory(query, history) {
  const q = String(query || "").trim();
  const turns = normalizeHistory(history);
  if (!turns.length) return q;
  const lines = turns.map((m) => {
    const who = m.role === "user" ? "User" : "Assistant";
    return `${who}: ${m.content.replace(/\n+/g, " ")}`;
  });
  return `Previous conversation:\n${lines.join("\n")}\n\nCurrent question: ${q}`;
}

/**
 * Token budget by intent (P1-3).
 * Caps stay within hardened Python InferRequest le=512.
 */
function maxTokensForIntent(intent) {
  switch (String(intent || "")) {
    case "identity":
    case "greeting":
      return 80;
    case "weather_weekly":
      return 160;
    case "scheme":
      return 280;
    case "market_price":
      return 200;
    case "agri_advisory":
      return 384;
    case "general":
    default:
      return 256;
  }
}

/**
 * Cache key includes conversation and location/model context so a global cache
 * cannot replay another user's city-specific or differently-routed response.
 *
 * F03: every answer-affecting context field participates — crop identity,
 * stage and target pest (previously dropped despite the route supplying
 * them), privacy scope, and knowledge/model/policy versions. The query is
 * hashed in FULL (a 2000-char truncation merged distinct long queries into
 * one key). Client alias spellings (cropId/crop_id, …) canonicalize to one
 * form so identical contexts always share a key.
 */
const CACHE_CONTEXT_VERSION = "v2-language-grounding";
const CACHE_CONTEXT_ALIASES = {
  cropId: "crop_id",
  cropStage: "crop_stage",
  targetPest: "target_pest",
  imageHash: "image_hash",
  profileCity: "profile_city",
};
const CACHE_CONTEXT_FIELDS = [
  "language", "city", "profile_city", "district", "lat", "lon",
  "enable_web", "use_local_llm", "force_neural",
  "has_photo", "has_photo_verified", "image_hash",
  "last_crop_id", "last_pest",
  "crop_id", "crop_stage", "target_pest",
  "uid_hash", "privacy_scope",
  "knowledge_version", "model_version", "policy_version",
];
function chatCacheKey(query, history, context = {}) {
  const q = String(query || "").trim().toLowerCase();
  const turns = normalizeHistory(history);
  const merged = {};
  for (const [rawKey, value] of Object.entries(context || {})) {
    if (value === undefined || value === null) continue;
    const key = CACHE_CONTEXT_ALIASES[rawKey] || rawKey;
    merged[key] = value;
  }
  const safeContext = { v: CACHE_CONTEXT_VERSION };
  for (const key of CACHE_CONTEXT_FIELDS) {
    if (merged[key] !== undefined && merged[key] !== null) {
      safeContext[key] = String(merged[key]).toLowerCase().slice(0, 120);
    }
  }
  return crypto.createHash("sha256").update(JSON.stringify({ q, turns, context: safeContext })).digest("hex");
}

/**
 * Free-tier policy: admins unlimited; others limited per day (in-memory counter).
 */
function evaluateFreeTier(uid, usage, limit, { isAdmin = false } = {}) {
  if (isAdmin) {
    return { allowed: true, usage: usage || 0, limit: null, unlimited: true };
  }
  const lim = Number(limit) || 30;
  const u = Number(usage) || 0;
  if (u >= lim) {
    return {
      allowed: false,
      usage: u,
      limit: lim,
      unlimited: false,
      message: `दैनिक मर्यादा गाठली (${lim} चॅट/दिवस). कृपया उद्या पुन्हा प्रयत्न करा.`,
    };
  }
  return { allowed: true, usage: u, limit: lim, unlimited: false };
}

/**
 * Detect query language: 'mr' (Marathi), 'hi' (Hindi), or 'en' (English).
 */
function detectLanguage(query, preferredLang = null) {
  const pref = String(preferredLang || "").trim().toLowerCase();
  if (["mr", "hi", "en"].includes(pref)) return pref;
  const q = String(query || "").trim().toLowerCase();
  if (!q) return ["mr", "hi", "en"].includes(pref) ? pref : "mr";

  const hasDevanagari = /[\u0900-\u097F]/.test(q);

  if (hasDevanagari) {
    const marathiKeywords = [
      "तुला", "कोणी", "बनवले", "बनवला", "बनवलं", "आहे", "आहेत", "नाही", "नाहीत", "कोण", "काय", "कसे", "कशी",
      "माहिती", "सांगा", "पिक", "पिके", "शेतकरी", "ऊस", "कापूस", "सोयाबीन",
      "डोस", "फवारणी", "आळवणी", "सिंचन", "सापळे", "झाड", "झाडे", "झाडांना",
      "बद्दल", "साठी", "मध्ये", "करावे", "करावी", "करावा", "होतो", "होते", "दिले", "द्यावे", "घ्यावे",
      "पातेगळ", "खोडकीड", "अळीवर", "पिकावर", "पिकात", "वाफ्यात", "नमस्कार", "लागवड", "अंतर", "पाऊस", "हवामान"
    ];
    const hindiKeywords = [
      "तुम्हें", "किसने", "बनाया", "है", "हैं", "था", "थी", "थे", "होगा", "होगी", "होंगे",
      "क्या", "कैसे", "कैसी", "कहा", "बताओ", "बताइए", "किसान", "फसल", "बीमारी", "कीट",
      "खाद", "गन्ना", "कपास", "सिंचाई", "छिड़काव", "इलाज", "रोकथाम", "दवा", "दवाई",
      "बारे में", "के लिए", "में", "का", "की", "के", "से", "पर", "कीजिए", "करना", "चाहिए",
      "होता", "होती", "होते", "नमस्ते", "सुप्रभात", "रोकें", "उपाय", "मौसम", "बारिश", "पूर्वानुमान", "इल्ली"
    ];

    const tokens = q.split(/[\s,?.!;:|()[\]{}<>"']+/).filter(Boolean);
    const tokenSet = new Set(tokens);

    let mrScore = 0;
    for (const kw of marathiKeywords) {
      if (kw.includes(" ")) {
        if (q.includes(kw)) mrScore += 2;
      } else if (tokenSet.has(kw)) {
        mrScore += 1;
      }
    }

    let hiScore = 0;
    for (const kw of hindiKeywords) {
      if (kw.includes(" ")) {
        if (q.includes(kw)) hiScore += 2;
      } else if (tokenSet.has(kw)) {
        hiScore += 1;
      }
    }

    if (hiScore > mrScore) return "hi";
    if (mrScore > hiScore) return "mr";
    return pref === "hi" ? "hi" : "mr";
  }

  // Romanized scripts
  const romanMarathi = [
    "tula", "koni", "banavle", "banavla", "kon", "ahe", "kay", "kase", "mahiti", "sanga",
    "shetkari", "pik", "khat", "rog", "kid", "pani", "kiti", "baddal", "namaskar"
  ];
  const romanHindi = [
    "tumhe", "kisne", "banaya", "hai", "hain", "kya", "kaise", "batao", "bataye",
    "kisan", "fasal", "bimari", "ke bare me", "chahiye", "namaste"
  ];

  const romanTokens = new Set(q.match(/[a-z]+/g) || []);
  const hasRoman = (k) => k.includes(" ") ? (` ${q} `).includes(` ${k} `) : romanTokens.has(k);
  let rMrScore = romanMarathi.filter(hasRoman).length;
  let rHiScore = romanHindi.filter(hasRoman).length;

  if (rMrScore > rHiScore) return "mr";
  if (rHiScore > rMrScore) return "hi";

  return "en";
}

/**
 * Build rich, culturally authentic, localized identity response.
 */
function buildIdentityResponse({ query = "", language = "auto", fastPathMeta = null } = {}) {
  const lang = detectLanguage(query, language);

  let title;
  let directAnswer;
  let rawClean;
  let profile;
  let sections;
  let ref;

  if (lang === "mr") {
    title = "🌿 AI Krushi Mitra — ओळख व माहिती";
    directAnswer =
      "नमस्कार शेतकरी बांधवांनो! मी **AI Krushi Mitra** आहे — महाराष्ट्रातील आणि भारतातील सर्व शेतकरी बांधवांना शेतीविषयक अचूक व आधुनिक सल्ला देण्यासाठी **DipTech AI Pune** द्वारे विकसित केलेला प्रगत AI कृषी सहाय्यक!\n\nमला **DipTech AI Pune** चे संस्थापक आणि मुख्य कार्यकारी अधिकारी (Founder & CEO) **दीपक हरणे (Dipak Harane)** यांनी विकसित केले आहे.";
    rawClean =
      "मी AI Krushi Mitra आहे. मला DipTech AI Pune चे संस्थापक व CEO दीपक हरणे (Dipak Harane) यांनी विकसित केले आहे.";
    ref = "DipTech AI कॉर्पोरेट नोंदणी • पुणे ४११००३";
    profile = {
      name: "दीपक हरणे (Dipak Harane)",
      role: "संस्थापक आणि मुख्य कार्यकारी अधिकारी (Founder & CEO), DipTech AI Pune",
      company: "DipTech AI (पिंपरी-चिंचवड, पुणे - ४११००३, महाराष्ट्र)",
      version: "AI Krushi Mitra v3.4 (KrushiVerseAI kv-agri-18m@3.4.0 · 18.12M Pro / Grounded Hybrid RAG Engine)",
      ecosystem: ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
      vision: "भारतीय शेतकरी बांधवांना त्यांच्या स्थानिक भाषेत जलद, विश्वासार्ह व विनामूल्य कृषी AI मार्गदर्शन पुरवणे.",
    };
    sections = [
      {
        title: "👤 संस्थापक व नेतृत्व",
        content: "• **नाव:** दीपक हरणे (Dipak Harane)\n• **भूमिका:** Founder & CEO, DipTech AI Pune\n• **मुख्यालय:** पिंपरी-चिंचवड, पुणे - ४११००३, महाराष्ट्र",
        color: "green",
        icon: "👤",
      },
      {
        title: "🌿 कृषी AI ध्येय (Mission)",
        content: "• पिकांवरील कीड व रोग नियंत्रण (IPM)\n• खत, पाणी व सूक्ष्म अन्नद्रव्य व्यवस्थापन\n• अचूक हवामान अंदाज व सिंचन सल्ला\n• थेट बाजारभाव व शासकीय योजना मार्गदर्शन",
        color: "blue",
        icon: "🌱",
      },
      {
        title: "🧠 AI तंत्रज्ञान व आर्किटेक्चर",
        content: "• **मॉडेल:** KrushiVerseAI kv-agri-18m@3.4.0 (18.12M Pro)\n• **इंजिन:** ग्राउंडेड हायब्रिड RAG + वर्किंग मेमरी (ICAR व राज्य कृषी विद्यापीठ शिफारशी)\n• **वैशिष्ट्य:** मराठी, हिंदी व इंग्रजी भाषेमध्ये जलद व अचूक प्रतिसाद",
        color: "amber",
        icon: "⚡",
      },
    ];
  } else if (lang === "hi") {
    title = "🌿 AI Krushi Mitra — परिचय और विवरण";
    directAnswer =
      "नमस्ते किसान भाइयों! मैं **AI Krushi Mitra** हूँ — भारतीय किसान भाइयों को खेती और फसलों की सटीक जानकारी प्रदान करने के लिए **DipTech AI Pune** द्वारा विकसित उन्नत कृषि AI सहायक हूँ।\n\nमुझे **DipTech AI Pune** के संस्थापक और मुख्य कार्यकारी अधिकारी (Founder & CEO) **दीपक हरणे (Dipak Harane)** द्वारा विकसित किया गया है।";
    rawClean =
      "मैं AI Krushi Mitra हूँ। मुझे DipTech AI Pune के संस्थापक और CEO दीपक हरणे ने विकसित किया है।";
    ref = "DipTech AI कॉर्पोरेट रिकॉर्ड्स • पुणे 411003";
    profile = {
      name: "दीपक हरणे (Dipak Harane)",
      role: "संस्थापक और सीईओ (Founder & CEO), DipTech AI Pune",
      company: "DipTech AI (पिंपरी-चिंचवड़, पुणे - 411003)",
      version: "AI Krushi Mitra v3.4 (KrushiVerseAI kv-agri-18m@3.4.0 · 18.12M Pro / Grounded Hybrid RAG Engine)",
      ecosystem: ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
      vision: "भारतीय किसानों को अपनी स्थानीय भाषा में त्वरित, सटीक और विश्वसनीय कृषि AI सहायता प्रदान करना।",
    };
    sections = [
      {
        title: "👤 संस्थापक और नेतृत्व",
        content: "• **नाम:** दीपक हरणे (Dipak Harane)\n• **पद:** Founder & CEO, DipTech AI Pune\n• **स्थान:** पिंपरी-चिंचवड़, पुणे - 411003",
        color: "green",
        icon: "👤",
      },
      {
        title: "🌿 कृषि AI मिशन",
        content: "• फसलों में कीट और रोग प्रबंधन\n• संतुलित उर्वरक और सिंचाई परामर्श\n• मौसम पूर्वानुमान और मंडी भाव जानकारी",
        color: "blue",
        icon: "🌱",
      },
      {
        title: "🧠 AI मॉडल और तकनीक",
        content: "• **मॉडल:** KrushiVerseAI kv-agri-18m@3.4.0 (18.12M Pro)\n• **तकनीक:** ग्राउंडेड हाइब्रिड RAG + वर्किंग मेमोरी (ICAR व कृषि विश्वविद्यालय आधारित)\n• **भाषाएं:** मराठी, हिंदी और अंग्रेजी",
        color: "amber",
        icon: "⚡",
      },
    ];
  } else {
    // English
    title = "🏢 AI Krushi Mitra — About & Developer Info";
    directAnswer =
      "Hello! I am **AI Krushi Mitra**, an intelligent agricultural AI assistant developed by **DipTech AI Pune**.\n\nI was created and developed by **Dipak Harane**, Founder & CEO of DipTech AI Pune. My mission is to empower Indian farmers with real-time, scientific crop advisories, integrated pest management (IPM), live weather forecasts, and smart farming guidance in regional languages.";
    rawClean =
      "Hello! I am AI Krushi Mitra, developed by DipTech AI Pune (Founder & CEO Dipak Harane).";
    ref = "DipTech AI Corporate Records • Pune 411003";
    profile = {
      name: "Dipak Harane",
      role: "Founder & CEO, DipTech AI Pune",
      company: "DipTech AI (Pimpri-Chinchwad, Pune - 411003, Maharashtra)",
      version: "AI Krushi Mitra v3.4 (KrushiVerseAI kv-agri-18m@3.4.0 · 18.12M Pro / Grounded Hybrid RAG Engine)",
      ecosystem: ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
      vision: "Empower Indian farmers with fast, reliable, privacy-first AI in regional languages.",
    };
    sections = [
      {
        title: "👤 Founder & Leadership",
        content: "• **Founder & CEO:** Dipak Harane\n• **Organization:** DipTech AI Pune\n• **Location:** Pimpri-Chinchwad, Pune - 411003, Maharashtra",
        color: "green",
        icon: "👤",
      },
      {
        title: "🌿 Agricultural Mission",
        content: "• Integrated Pest & Disease Management (IPM)\n• Scientific Fertilizer & Fertigation Schedules\n• Live Weather Forecasts & Mandi Market Intelligence\n• Government Schemes & Subsidies Guidance",
        color: "blue",
        icon: "🌱",
      },
      {
        title: "🧠 Model Architecture & Ecosystem",
        content: "• **SLM:** KrushiVerseAI kv-agri-18m@3.4.0 (18.12M Pro Fine-tuned Model)\n• **Engine:** Grounded Hybrid RAG + Working Memory (ICAR & SAU Research)\n• **Languages:** Native Marathi, Hindi, and English",
        color: "amber",
        icon: "⚡",
      },
    ];
  }

  const meta = fastPathMeta
    ? fastPathMeta({
        intent: "identity",
        confidence: 0.99,
        latency_ms: 5,
        mode: "identity_cache",
        tokens: 60,
        extra: { language: lang, founder: "Dipak Harane", company: "DipTech AI Pune" },
      })
    : {
        intent: "identity",
        confidence: 0.99,
        latency_ms: 5,
        mode: "identity_cache",
        tokens: 60,
        neural: false,
        model_name: "node-fast-path",
        language: lang,
      };

  return {
    answer: directAnswer,
    answer_clean: rawClean,
    premium: {
      title,
      direct_answer: directAnswer,
      type: "identity",
      profile,
      sections,
      reference: ref,
      raw_clean: rawClean,
      meta,
    },
    latency_ms: 5,
    device: "node-cache",
    mode: "identity_cache",
    gen_tokens: 60,
    think: `Fast-path: localized (${lang}) identity cache — DipTech AI Pune / Dipak Harane`,
  };
}

/**
 * Build rich, localized greeting response.
 */
function buildGreetingResponse({ query = "", language = "auto", fastPathMeta = null } = {}) {
  const lang = detectLanguage(query, language);

  let title;
  let directAnswer;
  let rawClean;
  let sections;
  let ref;

  if (lang === "mr") {
    title = "💬 नमस्कार! AI Krushi Mitra मध्ये आपले स्वागत आहे";
    directAnswer =
      "नमस्कार शेतकरी बंधूंनो! मी **AI Krushi Mitra** आहे. पिकांवरील रोग, खत व्यवस्थापन, हवामान आणि शेतीविषयक माहितीसाठी विचारा.";
    rawClean = "नमस्कार! मी AI Krushi Mitra आहे. शेतीविषयक प्रश्नांसाठी विचारू शकता.";
    ref = "AI Krushi Mitra Help Desk";
    sections = [{
      title: "🌾 मदत कशासाठी हवी आहे?",
      content: "1. पिकांवरील कीड/रोग व फवारणी डोस\n2. खत व सिंचन व्यवस्थापन\n3. साप्ताहिक हवामान अंदाज\n4. बाजारभाव व शासकीय योजना",
      color: "green",
      icon: "💡",
    }];
  } else if (lang === "hi") {
    title = "💬 नमस्ते! AI Krushi Mitra में आपका स्वागत है";
    directAnswer =
      "नमस्ते किसान भाइयों! मैं **AI Krushi Mitra** हूँ। फसलों के रोग, खाद, मौसम और कृषि संबंधी किसी भी जानकारी के लिए पूछें।";
    rawClean = "नमस्ते! मैं AI Krushi Mitra हूँ। कृषि संबंधी प्रश्नों के लिए पूछ सकते हैं।";
    ref = "AI Krushi Mitra Help Desk";
    sections = [{
      title: "🌾 सहायता के प्रमुख विषय",
      content: "1. फसलों के कीट, रोग व छिड़काव खुराक\n2. उर्वरक व सिंचाई प्रबंधन\n3. मौसम पूर्वानुमान\n4. मंडी भाव व सरकारी योजनाएं",
      color: "green",
      icon: "💡",
    }];
  } else {
    title = "💬 Welcome to AI Krushi Mitra";
    directAnswer =
      "Hello! I am **AI Krushi Mitra**, your intelligent agricultural assistant. How can I assist with your crops, weather, fertilizer, or farming queries today?";
    rawClean = "Hello! I am AI Krushi Mitra. Ask me any farming or crop question.";
    ref = "AI Krushi Mitra Help Desk";
    sections = [{
      title: "🌾 Suggested Inquiries",
      content: "1. Crop Pest & Disease Control Doses\n2. Fertilizer & Irrigation Schedules\n3. 7-Day Live Weather Forecast\n4. Mandi Market Prices & Schemes",
      color: "green",
      icon: "💡",
    }];
  }

  const meta = fastPathMeta
    ? fastPathMeta({
        intent: "greeting",
        confidence: 0.95,
        latency_ms: 10,
        mode: "greeting_cache",
        tokens: 40,
        extra: { language: lang },
      })
    : {
        intent: "greeting",
        confidence: 0.95,
        latency_ms: 10,
        mode: "greeting_cache",
        tokens: 40,
        neural: false,
        model_name: "node-fast-path",
        language: lang,
      };

  return {
    answer: directAnswer,
    answer_clean: rawClean,
    premium: {
      title,
      direct_answer: directAnswer,
      type: "greeting",
      sections,
      reference: ref,
      raw_clean: rawClean,
      meta,
    },
    latency_ms: 10,
    device: "node-cache",
    mode: "greeting_cache",
    gen_tokens: 40,
    think: `Fast-path: localized (${lang}) greeting template`,
  };
}

// Multi-turn crop context helpers — v12 Strict (word boundaries + role-aware)
// Delegates to strict extractor, keeps legacy aliases for backward compat
let strictExtractor = null;
try { strictExtractor = require("./crop_context_extractor"); } catch {}

const CROP_ALIASES = [
  ["cotton", ["cotton", "कापूस", "कापस", "कपास"]],
  ["sugarcane", ["sugarcane", "cane", "ऊस", "गन्ना"]],
  ["soybean", ["soybean", "सोयाबीन"]],
  ["onion", ["onion", "कांदा", "प्याज"]],
  ["tomato", ["tomato", "टोमॅटो", "टमाटर"]],
  ["wheat", ["wheat", "गहू", "गेहूं"]],
  ["rice", ["rice", "paddy", "भात", "धान"]],
  ["maize", ["maize", "corn", "मका"]],
  ["chilli", ["chilli", "chili", "मिरची"]],
  ["grape", ["grape", "द्राक्ष", "अंगूर"]],
  ["pomegranate", ["pomegranate", "डाळिंब", "अनार"]],
  ["banana", ["banana", "केळी", "केला"]],
  ["mango", ["mango", "आंबा"]],
  ["citrus", ["citrus", "संत्रा", "मोसंबी", "orange"]],
  ["gram", ["gram", "chickpea", "हरभरा", "चना"]],
  ["tur", ["tur", "pigeonpea", "तूर", "अरहर"]],
];

function extractCropId(query) {
  if (strictExtractor && strictExtractor.extractCropFromUserMessage) {
    const strict = strictExtractor.extractCropFromUserMessage(query);
    if (strict) return strict;
    // Fallback strict also handles word boundaries for legacy
    return null;
  }
  const q = String(query || "").toLowerCase();
  for (const [id, aliases] of CROP_ALIASES) {
    for (const a of aliases) {
      if (q.includes(a.toLowerCase()) || String(query || "").includes(a)) return id;
    }
  }
  return null;
}

function getLastCropFromHistory(history, maxLookback = 3) {
  if (strictExtractor && strictExtractor.getLastCropFromHistoryStrict) {
    return strictExtractor.getLastCropFromHistoryStrict(history, maxLookback);
  }
  const turns = normalizeHistory(history).slice(-maxLookback);
  for (let i = turns.length - 1; i >= 0; i--) {
    const crop = extractCropId(turns[i].content);
    if (crop) return crop;
  }
  return null;
}

function enrichQueryWithCropContext(query, history) {
  if (strictExtractor && strictExtractor.getStructuredContext) {
    const ctx = strictExtractor.getStructuredContext(history, query);
    if (ctx.is_follow_up && ctx.last_crop_id) return ctx.enriched_query;
    return String(query || "").trim();
  }
  const lastCrop = getLastCropFromHistory(history);
  if (!lastCrop) return String(query || "").trim();
  const followUpPatterns = ["प्रति एकर", "per acre", "दुसरा पर्याय", "another option", "फोटो कसा", "how to photo", "किती", "dose", "how much"];
  const isFollowUp = followUpPatterns.some((p) => String(query || "").toLowerCase().includes(p.toLowerCase())) || String(query || "").trim().length < 25;
  const hasCrop = Boolean(extractCropId(query));
  if (!hasCrop && lastCrop && isFollowUp) {
    return `${lastCrop} ${String(query || "").trim()}`.trim();
  }
  return String(query || "").trim();
}

module.exports = {
  normalizeHistory,
  buildQueryWithHistory,
  maxTokensForIntent,
  chatCacheKey,
  evaluateFreeTier,
  detectLanguage,
  buildIdentityResponse,
  buildGreetingResponse,
  extractCropId,
  getLastCropFromHistory,
  enrichQueryWithCropContext,
};
