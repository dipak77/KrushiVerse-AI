/**
 * Phase P1 pure helpers — history, token budgets, free-tier policy.
 * Safe to unit-test without Firebase / Express.
 */

"use strict";

const HTML_STRIP_RE = /<[^>]*>/g;

/**
 * Normalize client history for multi-turn context.
 * Keeps last `maxTurns` user/assistant messages, strips HTML, caps length.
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
    out.push({ role, content });
  }
  return out.slice(-Math.max(1, maxTurns));
}

/**
 * Fold history + current query into a single prompt string for /infer.
 * Empty history → original query unchanged.
 */
function buildQueryWithHistory(query, history) {
  const q = String(query || "").trim();
  const turns = normalizeHistory(history);
  if (!turns.length) return q;
  const lines = turns.map((m) => {
    const who = m.role === "user" ? "User" : "Assistant";
    return `${who}: ${m.content}`;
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
 * Cache key: query (+ optional history fingerprint so multi-turn does not collide).
 */
function chatCacheKey(query, history) {
  const q = String(query || "").trim().toLowerCase().slice(0, 200);
  const turns = normalizeHistory(history);
  if (!turns.length) return q;
  const finger = turns
    .map((t) => `${t.role[0]}:${t.content.slice(0, 40)}`)
    .join("|")
    .slice(0, 120);
  return `${q}::h:${finger}`;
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

module.exports = {
  normalizeHistory,
  buildQueryWithHistory,
  maxTokensForIntent,
  chatCacheKey,
  evaluateFreeTier,
};
