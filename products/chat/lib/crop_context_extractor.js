/**
 * Strict crop context extractor — v12
 * - Uses word boundaries (\b) not substring includes()
 * - Only searches user messages, never assistant
 * - Negative patterns prevent false positives: price!=rice, future!=tur
 */
"use strict";

const CROP_TAXONOMY = require("../data/crop_taxonomy.json");

// Build regex patterns with word boundaries for each crop
// Taxonomy entries have mr/en/hi arrays — expand to patterns
const CROP_PATTERNS = CROP_TAXONOMY.map((entry) => {
  const tokens = [...(entry.mr || []), ...(entry.en || []), ...(entry.hi || []), ...(entry.aliases || [])];
  // Create \b bounded patterns, escaping regex chars
  const escaped = tokens.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  // Marathi/Hindi tokens need unicode word boundary via lookaround
  const patterns = escaped.map((tok) => {
    // For Devanagari, \b doesn't work reliably, use unicode aware
    // Use (^|[^\\p{L}\\p{N}])tok(?=[^\\p{L}\\p{N}]|$) with u flag
    const isDevanagari = /[\u0900-\u097F]/.test(tok);
    if (isDevanagari) {
      return `(?<![\\p{L}\\p{N}])${tok}(?![\\p{L}\\p{N}])`;
    }
    return `\\b${tok}\\b`;
  });
  // Negative patterns to avoid substring false positives
  const negatives = [];
  if (entry.id === "rice") negatives.push("\\bprice\\b", "\\bsacrifice\\b", "\\bpriced\\b");
  if (entry.id === "tur") negatives.push("\\bfuture\\b", "\\bculture\\b", "\\bpicture\\b", "\\bfeature\\b", "\\bnature\\b", "\\bmature\\b", "\\bsuture\\b");
  if (entry.id === "gram") negatives.push("\\bprogram\\b", "\\bgrams\\b", "\\binstagram\\b", "\\bdiagram\\b");
  if (entry.id === "maize") negatives.push("\\bamazing\\b");
  return {
    id: entry.id,
    patterns,
    negatives,
  };
});

function extractCropFromUserMessage(message) {
  const text = String(message || "");
  if (!text.trim()) return null;
  for (const crop of CROP_PATTERNS) {
    for (const pat of crop.patterns) {
      let re;
      try {
        re = new RegExp(pat, "iu");
      } catch {
        continue;
      }
      if (re.test(text)) {
        // Check negatives
        const isNegative = crop.negatives.some((np) => {
          try {
            return new RegExp(np, "iu").test(text);
          } catch { return false; }
        });
        if (!isNegative) return crop.id;
      }
    }
  }
  return null;
}

function extractCropIdStrict(query) {
  return extractCropFromUserMessage(query);
}

function isFollowUpQuery(currentQuery, history) {
  const q = String(currentQuery || "").trim().toLowerCase();
  if (!q) return false;
  // Strict follow-up signals: pronoun/reference, not just length
  const followUpSignals = [
    "त्याचे", "त्याचा", "त्याला", "त्यासाठी", "हे", "हेच", "ह्याचे",
    "per acre", "प्रति एकर", "प्रती एकर", "दुसरा पर्याय", "दुसरे औषध", "दुसरी फवारणी",
    "फोटो कसा", "किती दिवस", "its", "its dose", "another option", "other option",
    "किती", // only when combined with follow-up context, but keep narrow
  ];
  const hasSignal = followUpSignals.some((s) => q.includes(s.toLowerCase()));
  // Was 25 chars -> too aggressive, now 10 + signal required
  const isShort = q.length < 80;
  // Must have signal AND be relatively short, and not be a greeting/thanks
  const isGreeting = ["धन्यवाद", "नमस्कार", "hello", "thanks", "thank you"].some((g) => q === g || q === g.toLowerCase());
  if (isGreeting) return false;
  return hasSignal && isShort;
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
  const lastUserMessages = Array.isArray(history) ? history.filter((h) => h.role === "user").slice(-2) : [];
  const lastCrop = getLastCropFromHistoryStrict(history);
  const followUp = isFollowUpQuery(currentQuery, history);
  const hasCropInCurrent = Boolean(extractCropFromUserMessage(currentQuery));
  let enriched = String(currentQuery || "").trim();
  if (followUp && lastCrop && !hasCropInCurrent) {
    enriched = `${lastCrop} ${enriched}`.trim();
  }
  return {
    last_crop_id: lastCrop || null,
    is_follow_up: followUp,
    enriched_query: enriched,
    original_query: String(currentQuery || "").trim(),
    has_crop_in_current: hasCropInCurrent,
  };
}

module.exports = {
  CROP_PATTERNS,
  extractCropFromUserMessage,
  extractCropIdStrict,
  isFollowUpQuery,
  getLastCropFromHistoryStrict,
  getStructuredContext,
};
