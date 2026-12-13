/**
 * Live Agmarknet / data.gov.in APMC Mandi Price Client for Node.js Gateway.
 *
 * Priority:
 *   1. Official data.gov.in Agmarknet Open Data API (when DATA_GOV_IN_API_KEY is set)
 *   2. CAPTCHA-free live daily Agmarknet APMC feed (agriplus.in)
 *
 * Includes 30-minute in-memory TTL caching and deterministic HTML/JSON normalization.
 */

"use strict";

const COMMODITY_SLUGS = {
  cotton: "cotton",
  soybean: "soyabean",
  onion: "onion",
  wheat: "wheat",
  pomegranate: "pomegranate",
  tomato: "tomato",
  grape: "grapes",
  sugarcane: "sugarcane",
  tur: "arhar",
  gram: "bengal-gram-gram-whole",
  maize: "maize",
  rice: "rice",
  chilli: "green-chilli",
  garlic: "garlic",
  ginger: "ginger",
};

const DEFAULT_CACHE_TTL_MS = 30 * 60 * 1000;
const _cache = new Map();

function stripHtmlTags(str) {
  return String(str || "")
    .replace(/<[^>]+>/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&nbsp;/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function toFiniteNumber(val) {
  if (val === null || val === undefined || val === "") return null;
  const n = Number(String(val).replace(/,/g, "").trim());
  return Number.isFinite(n) && n > 0 ? n : null;
}

/**
 * Parse HTML <tr> rows from daily APMC price table.
 * Format: Sl | State | District | Market | Commodity | Variety | Min | Max | Modal | Price Date
 */
function parseDailyFeedHtml(html, cropName, limit = 25) {
  const text = String(html || "");
  const rows = text.match(/<tr[^>]*>[\s\S]*?<\/tr>/gi) || [];
  if (rows.length <= 1) return [];

  const results = [];
  for (let i = 1; i < rows.length && results.length < limit; i++) {
    const cells = rows[i].match(/<t[dh][^>]*>[\s\S]*?<\/t[dh]>/gi) || [];
    if (cells.length < 10) continue;
    const clean = cells.map(stripHtmlTags);
    const minP = toFiniteNumber(clean[6]);
    const maxP = toFiniteNumber(clean[7]);
    const modP = toFiniteNumber(clean[8]);
    if (modP === null && minP === null && maxP === null) continue;

    const market = clean[3] || "APMC";
    results.push({
      mandi: market,
      market,
      district: clean[2] || "",
      state: clean[1] || "Maharashtra",
      crop: cropName || clean[4] || "Commodity",
      commodity: clean[4] || cropName || "Commodity",
      variety: clean[5] || "FAQ",
      min_price_rs_quintal: minP,
      modal_price_rs_quintal: modP ?? maxP ?? minP,
      max_price_rs_quintal: maxP,
      arrival_date: clean[9] || "",
      date: clean[9] || "",
      source: "Agmarknet Live 2.0",
      source_mode: "live",
    });
  }
  return results;
}

/**
 * Normalize records returned by data.gov.in Agmarknet resource JSON.
 */
function normalizeDataGovRecords(records, cropName) {
  if (!Array.isArray(records)) return [];
  const out = [];
  for (const r of records) {
    if (!r || typeof r !== "object") continue;
    const market = String(r.market || r.Market || "APMC").trim();
    const minP = toFiniteNumber(r.min_price ?? r.Min_Price);
    const maxP = toFiniteNumber(r.max_price ?? r.Max_Price);
    const modP = toFiniteNumber(r.modal_price ?? r.Modal_Price);
    if (modP === null && minP === null && maxP === null) continue;
    const arrivalDate = String(r.arrival_date || r.Arrival_Date || "").trim();
    out.push({
      mandi: market,
      market,
      district: String(r.district || r.District || "").trim(),
      state: String(r.state || r.State || "Maharashtra").trim(),
      crop: cropName || String(r.commodity || r.Commodity || "Commodity").trim(),
      commodity: String(r.commodity || r.Commodity || cropName || "Commodity").trim(),
      variety: String(r.variety || r.Variety || "FAQ").trim(),
      min_price_rs_quintal: minP,
      modal_price_rs_quintal: modP ?? maxP ?? minP,
      max_price_rs_quintal: maxP,
      arrival_date: arrivalDate,
      date: arrivalDate,
      source: "data.gov.in Agmarknet",
      source_mode: "live",
    });
  }
  return out;
}

async function fetchFromDataGovIn({
  apiKey,
  baseUrl = "https://api.data.gov.in",
  resourceId = "9ef84268-d588-465a-a308-a864a43d0070",
  state = "Maharashtra",
  district = null,
  commodity = null,
  limit = 25,
  fetchFn = globalThis.fetch,
}) {
  if (!apiKey || ["YOUR_API_KEY", "demo", "changeme"].includes(apiKey)) return [];
  const params = new URLSearchParams({
    "api-key": apiKey,
    format: "json",
    limit: String(limit),
    offset: "0",
  });
  if (state) params.set("filters[state]", state);
  if (district) params.set("filters[district]", district);
  if (commodity) params.set("filters[commodity]", commodity);

  const url = `${baseUrl.replace(/\/$/, "")}/resource/${resourceId}?${params.toString()}`;
  const res = await fetchFn(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(8000),
  });
  if (!res.ok) return [];
  const payload = await res.json();
  const records = payload?.records || payload?.data || [];
  return normalizeDataGovRecords(records, commodity);
}

async function fetchFromDailyFeed({
  cropKey,
  cropName,
  state = "maharashtra",
  limit = 25,
  fetchFn = globalThis.fetch,
}) {
  const slug = COMMODITY_SLUGS[cropKey];
  if (!slug) return [];
  const stateSlug = String(state || "maharashtra").trim().toLowerCase() === "maharashtra"
    ? "maharashtra"
    : String(state).trim().toLowerCase().replace(/\s+/g, "-");
  const url = `https://agriplus.in/prices/${slug}/${stateSlug}`;
  const res = await fetchFn(url, {
    method: "GET",
    headers: {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
      Accept: "text/html,application/xhtml+xml",
    },
    signal: AbortSignal.timeout(8000),
  });
  if (!res.ok) return [];
  const html = await res.text();
  return parseDailyFeedHtml(html, cropName || cropKey, limit);
}

function filterByDistrict(records, districtHint) {
  if (!districtHint || !Array.isArray(records) || records.length === 0) return records;
  const d = String(districtHint).trim().toLowerCase();
  const matched = records.filter(
    (r) =>
      String(r.district || "").toLowerCase().includes(d) ||
      String(r.mandi || "").toLowerCase().includes(d)
  );
  return matched.length > 0 ? matched : records;
}

/**
 * Fetch live APMC mandi prices with 30-min cache.
 * Never throws; returns { records, sourceMode } or null when unavailable.
 */
async function fetchLiveAgmarknetPrices({
  cropKey,
  cropName,
  state = "Maharashtra",
  district = null,
  limit = 25,
  cacheTtlMs = DEFAULT_CACHE_TTL_MS,
  fetchFn = globalThis.fetch,
} = {}) {
  if (!cropKey && !cropName) return null;
  const cacheKey = `${cropKey || cropName}|${String(state).toLowerCase()}`;
  const now = Date.now();
  const cached = _cache.get(cacheKey);
  if (cached && now - cached.ts < cacheTtlMs) {
    return {
      records: filterByDistrict(cached.records, district).slice(0, limit),
      sourceMode: cached.sourceMode,
    };
  }

  // 1. Official data.gov.in REST API (when DATA_GOV_IN_API_KEY is configured)
  const apiKey = (process.env.DATA_GOV_IN_API_KEY || "").trim();
  if (apiKey) {
    try {
      const govRecords = await fetchFromDataGovIn({
        apiKey,
        baseUrl: process.env.DATA_GOV_IN_BASE_URL || "https://api.data.gov.in",
        resourceId: process.env.AGMARKNET_RESOURCE_ID || "9ef84268-d588-465a-a308-a864a43d0070",
        state,
        district,
        commodity: cropName || cropKey,
        limit: Math.max(limit, 30),
        fetchFn,
      });
      if (govRecords.length > 0) {
        _cache.set(cacheKey, { ts: now, records: govRecords, sourceMode: "live" });
        return {
          records: filterByDistrict(govRecords, district).slice(0, limit),
          sourceMode: "live",
        };
      }
    } catch {
      // Fall through to live daily feed
    }
  }

  // 2. CAPTCHA-free live daily Agmarknet APMC feed
  try {
    const feedRecords = await fetchFromDailyFeed({
      cropKey,
      cropName,
      state,
      limit: Math.max(limit, 30),
      fetchFn,
    });
    if (feedRecords.length > 0) {
      _cache.set(cacheKey, { ts: now, records: feedRecords, sourceMode: "live" });
      return {
        records: filterByDistrict(feedRecords, district).slice(0, limit),
        sourceMode: "live",
      };
    }
  } catch {
    // Unavailable
  }

  return null;
}

module.exports = {
  COMMODITY_SLUGS,
  parseDailyFeedHtml,
  normalizeDataGovRecords,
  fetchFromDataGovIn,
  fetchFromDailyFeed,
  fetchLiveAgmarknetPrices,
  filterByDistrict,
};
