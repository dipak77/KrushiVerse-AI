/**
 * Strict crop context extractor — v12
 * - Uses word boundaries (\b) not substring includes()
 * - Only searches user messages, never assistant
 * - Negative patterns prevent false positives: price!=rice, future!=tur
 */
"use strict";

const CROP_TAXONOMY = require("../data/crop_taxonomy.json");

function escapeRegExp(string) {
  return String(string).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// Marathi case/postposition endings that attach to crop names:
// सोयाबीनवरील, कापसावर (stem + vowel sign + वर), ऊसाला
const DEVANAGARI_CROP_SUFFIX =
  "(?:वरील|वरून|मधील|मध्ये|साठी|पासून|पर्यंत|मधून|कडे|वर|ने|चा|ची|चे|ला|शी|हून)?";

function cropTokenPattern(token) {
  const escaped = escapeRegExp(token);
  const isDevanagari = /[\u0900-\u097F]/.test(token);
  if (isDevanagari) {
    return `(?<![\\p{L}\\p{N}])${escaped}\\p{M}*${DEVANAGARI_CROP_SUFFIX}(?![\\p{L}\\p{N}])`;
  }
  return `(?<![\\p{L}\\p{N}])${escaped}(?![\\p{L}\\p{N}])`;
}

function hasWordBoundary(text, token) {
  if (!token) return false;
  try {
    return new RegExp(cropTokenPattern(token), "iu").test(String(text || ""));
  } catch {
    return String(text || "").toLowerCase().includes(String(token).toLowerCase());
  }
}

// Build precompiled regex patterns with Unicode lookaround boundaries for each crop
const COMPILED_CROP_PATTERNS = CROP_TAXONOMY.map((entry) => {
  const tokens = [...(entry.mr || []), ...(entry.en || []), ...(entry.hi || []), ...(entry.aliases || [])];
  
  const compiledPatterns = tokens.map((tok) => {
    return new RegExp(cropTokenPattern(tok), "iu");
  });

  const negativeStrings = [];
  if (entry.id === "rice") negativeStrings.push("price", "sacrifice", "priced");
  if (entry.id === "tur") negativeStrings.push("future", "culture", "picture", "feature", "nature", "mature", "suture");
  if (entry.id === "gram") negativeStrings.push("program", "grams", "instagram", "diagram");
  if (entry.id === "maize") negativeStrings.push("amazing");

  const compiledNegatives = negativeStrings.map((neg) => {
    const escaped = escapeRegExp(neg);
    return new RegExp(`(?<![\\p{L}\\p{N}])${escaped}(?![\\p{L}\\p{N}])`, "iu");
  });

  return {
    id: entry.id,
    patterns: compiledPatterns,
    negatives: compiledNegatives,
  };
});

function extractCropFromUserMessage(message) {
  const text = String(message || "");
  if (!text.trim()) return null;
  for (const crop of COMPILED_CROP_PATTERNS) {
    for (const re of crop.patterns) {
      if (re.test(text)) {
        // Check precompiled negatives
        const isNegative = crop.negatives.some((negRe) => negRe.test(text));
        if (!isNegative) return crop.id;
      }
    }
  }
  return null;
}

function extractCropIdStrict(query) {
  return extractCropFromUserMessage(query);
}

const STRONG_FOLLOWUP_RE = /(?:प्रति\s*(?:एकर|पंप|हेक्टर|गुंठा|झाड)|डोस\s*किती|फवारणी\s*कधी|कधी\s*(?:द्यावे|करावी)|उपाय\s*काय|खत\s*व्यवस्थापन|कसे\s*वापरावे|per\s*acre|how\s*much|dose\s*timing|how\s*to\s*spray)/iu;
const FOLLOWUP_SIGNALS_RE = /(?:त्याचे|त्याचा|त्याला|त्यासाठी|ह्याचे|ह्याला|ह्यासाठी|यासाठी|याचे|दुसरा\s*पर्याय|दुसरे\s*औषध|दुसरी\s*फवारणी|फोटो\s*कसा|किती\s*दिवस|its|its\s*dose|another\s*option|other\s*option|अगला\s*स्प्रे|इसके\s*लिए|डोस\s*सांगा|उपाय\s*सांगा)/iu;
const NEW_DOMAIN_RE = /(?:पाऊस|हवामान|weather|rain|तापमान|forecast|मौसम|बारिश|योजना|अनुदान|scheme|subsidy|pm\s*kisan|pmfby|नमो|who|dipak|harane|diptech|कोणी|संस्थापक)/iu;
const GREETING_RE = /^(?:धन्यवाद|नमस्कार|hello|thanks|thank\s*you|हाय|नमस्ते|good\s*morning)[\s,?.!]*$/iu;

function isFollowUpQuery(currentQuery, history) {
  const q = String(currentQuery || "").trim();
  if (!q) return false;

  // 1. If query introduces a new domain, not a crop follow-up
  if (NEW_DOMAIN_RE.test(q)) return false;

  // 2. If query names a new crop, not a continuation
  if (Boolean(extractCropFromUserMessage(q))) return false;

  // 3. Pure greetings are not follow-ups
  if (GREETING_RE.test(q)) return false;

  // 4. Strong agricultural continuation signals (e.g. "प्रति एकर किती?", "डोस किती?")
  if (STRONG_FOLLOWUP_RE.test(q)) return true;

  // 5. Reference pronouns / continuation markers within bounded length
  if (FOLLOWUP_SIGNALS_RE.test(q) && q.length <= 140) return true;

  return false;
}

const RAW_PEST_DATA = [
  { id: "bollworm", tokens: ["बोंड अळी", "बोंडअळी", "गुलाबी बोंड अळी", "bollworm", "pink bollworm"] },
  { id: "whitefly", tokens: ["पांढरी माशी", "पांढरीमाशी", "whitefly", "white fly"] },
  { id: "thrips", tokens: ["थ्रिप्स", "बोकड्या", "चूराडा", "thrips"] },
  { id: "aphid", tokens: ["मावा", "aphid", "aphids"] },
  { id: "hopper", tokens: ["तुडतुडे", "hopper", "jassid", "leafhopper"] },
  { id: "stem_borer", tokens: ["खोडकिडा", "खोडकीड", "stem borer", "borer"] },
  { id: "armyworm", tokens: ["लष्करी अळी", "armyworm", "fall armyworm"] },
  { id: "mealybug", tokens: ["पिठ्या ढेकूण", "मिलीबग", "mealybug", "mealy bug"] },
  { id: "blight", tokens: ["करपा", "अल्टरनेरिया", "blight", "early blight", "late blight"] },
  { id: "rust", tokens: ["तांबेरा", "rust", "leaf rust"] },
  { id: "wilt", tokens: ["मर", "फ्युजॅरियम", "wilt", "fusarium"] },
  { id: "powdery_mildew", tokens: ["भुरी", "powdery mildew", "mildew"] },
  { id: "downy_mildew", tokens: ["केवडा", "downy mildew"] },
  { id: "mosaic", tokens: ["मोझॅक", "पिवळा मोझॅक", "mosaic", "yellow mosaic"] },
  { id: "canker", tokens: ["खैऱ्या", "कँकर", "canker", "citrus canker"] },
  { id: "gummosis", tokens: ["डिंक्या", "gummosis", "gumming"] },
];

const COMPILED_PEST_PATTERNS = RAW_PEST_DATA.map((p) => ({
  id: p.id,
  tokens: p.tokens.map((tok) => ({
    label: tok,
    re: new RegExp(`(?<![\\p{L}\\p{N}])${escapeRegExp(tok)}(?![\\p{L}\\p{N}])`, "iu"),
  })),
}));

function extractPestFromUserMessage(message) {
  const text = String(message || "");
  if (!text.trim()) return null;
  for (const pest of COMPILED_PEST_PATTERNS) {
    for (const item of pest.tokens) {
      if (item.re.test(text)) return { id: pest.id, label: item.label };
    }
  }
  return null;
}

function getLastPestFromHistoryStrict(history, maxLookback = 2) {
  if (!Array.isArray(history)) return null;
  const userMessages = history.filter((h) => h && h.role === "user").slice(-maxLookback);
  for (let i = userMessages.length - 1; i >= 0; i--) {
    const pest = extractPestFromUserMessage(userMessages[i].content);
    if (pest) return pest;
  }
  return null;
}

function getLastCropFromHistoryStrict(history, maxLookback = 2) {
  if (!Array.isArray(history)) return null;
  const userMessages = history.filter((h) => h && h.role === "user").slice(-maxLookback);
  for (let i = userMessages.length - 1; i >= 0; i--) {
    const crop = extractCropFromUserMessage(userMessages[i].content);
    if (crop) return crop;
  }
  return null;
}

function getStructuredContext(history, currentQuery) {
  const lastCrop = getLastCropFromHistoryStrict(history);
  const lastPest = getLastPestFromHistoryStrict(history);
  const followUp = isFollowUpQuery(currentQuery, history);
  const hasCropInCurrent = Boolean(extractCropFromUserMessage(currentQuery));
  const hasPestInCurrent = Boolean(extractPestFromUserMessage(currentQuery));
  let enriched = String(currentQuery || "").trim();
  if (followUp && !hasCropInCurrent && lastCrop) {
    enriched = `${lastCrop} ${enriched}`.trim();
  }
  return {
    last_crop_id: lastCrop || null,
    last_pest: lastPest || null,
    is_follow_up: followUp,
    enriched_query: enriched,
    original_query: String(currentQuery || "").trim(),
    has_crop_in_current: hasCropInCurrent,
    has_pest_in_current: hasPestInCurrent,
  };
}

module.exports = {
  CROP_PATTERNS: COMPILED_CROP_PATTERNS,
  PEST_PATTERNS: RAW_PEST_DATA,
  extractCropFromUserMessage,
  extractCropIdStrict,
  extractPestFromUserMessage,
  getLastPestFromHistoryStrict,
  isFollowUpQuery,
  getLastCropFromHistoryStrict,
  getStructuredContext,
  hasWordBoundary,
  cropTokenPattern,
};
