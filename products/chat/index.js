/**
 * AI Krushi Mitra — Node.js API Gateway (krushi-api-node)
 * Version: 2.0.0 (Solid Level Enhancement)
 * DipTech AI Pune | Founder & CEO Dipak Harane
 *
 * SECURITY GATEWAY:  App Check → Hybrid Rate Limit → Validation → Injection Filter
 *                    → Fast-path Cache → Circuit-Breaker Proxy to Python (internal only)
 */

"use strict";

const express = require("express");
const helmet = require("helmet");
const cors = require("cors");
const fs = require("fs");
const path = require("path");
const LRUCacheModule = require("lru-cache");
const LRUCache = LRUCacheModule.LRUCache || LRUCacheModule;
const { v4: uuidv4 } = require("uuid");
const admin = require("firebase-admin");
const crypto = require("crypto");

// ─── LANGFUSE AI OBSERVABILITY (Live + 30-Day Cloud Tracing) ─────────
let langfuseClient = null;
try {
  const pk = process.env.LANGFUSE_PUBLIC_KEY;
  const sk = process.env.LANGFUSE_SECRET_KEY;
  const baseUrl = process.env.LANGFUSE_BASE_URL || process.env.LANGFUSE_HOST || "https://jp.cloud.langfuse.com";
  if (pk && sk) {
    const { Langfuse } = require("langfuse");
    langfuseClient = new Langfuse({
      publicKey: pk,
      secretKey: sk,
      baseUrl,
    });
  }
} catch (_lfInitErr) {
  // Non-blocking fallback
}

// ─── TELEMETRY & OBSERVABILITY BUFFER (Admin Insight) ────────────────
const MAX_TELEMETRY_LOGS = 150;
const telemetryLogs = [];
const telemetryStats = {
  startedAt: new Date().toISOString(),
  totalRequests: 0,
  success2xx: 0,
  clientError4xx: 0,
  serverError5xx: 0,
  rateLimit429: 0,
  cacheHits: 0,
  totalLatencyMs: 0,
  intentCounts: {},
  statusCounts: {},
  endpointCounts: {},
};

/**
 * PII scrub for Langfuse trace inputs (mirrors Python scrub_pii):
 * redacts e-mails, phone-like runs and long digit runs (Aadhaar etc.).
 */
function scrubTraceText(text) {
  if (typeof text !== "string" || !text) return text;
  return text
    .replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, "[REDACTED_EMAIL]")
    .replace(/(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)/g, "[REDACTED_PHONE]")
    .replace(/(?<!\d)\d{4}[\s-]+\d{4}[\s-]+\d{4}(?!\d)/g, "[REDACTED_ID]")
    .replace(/(?<!\d)\d{9,}(?!\d)/g, "[REDACTED_ID]");
}

function maskEmailForLogs(email) {
  const s = String(email || "").trim();
  const at = s.indexOf("@");
  if (at <= 1) return s ? "***" : null;
  return `${s[0]}***${s.slice(at)}`;
}

function recordTelemetry(entry) {
  const safeEntry = entry && typeof entry === "object"
    ? {
        ...entry,
        email: maskEmailForLogs(entry.email),
        querySnippet: typeof entry.querySnippet === "string" ? scrubTraceText(entry.querySnippet) : entry.querySnippet,
        fullQuery: typeof entry.fullQuery === "string" ? scrubTraceText(entry.fullQuery) : entry.fullQuery,
        finalAnswer: typeof entry.finalAnswer === "string" ? scrubTraceText(entry.finalAnswer) : entry.finalAnswer,
      }
    : entry;
  telemetryLogs.unshift(safeEntry);
  if (telemetryLogs.length > MAX_TELEMETRY_LOGS) {
    telemetryLogs.pop();
  }
  telemetryStats.totalRequests++;
  const status = Number(entry.statusCode) || 200;
  telemetryStats.statusCounts[status] = (telemetryStats.statusCounts[status] || 0) + 1;
  if (status >= 200 && status < 300) telemetryStats.success2xx++;
  else if (status === 429) {
    telemetryStats.rateLimit429++;
    telemetryStats.clientError4xx++;
  } else if (status >= 400 && status < 500) telemetryStats.clientError4xx++;
  else if (status >= 500) telemetryStats.serverError5xx++;

  if (entry.cached) telemetryStats.cacheHits++;
  if (typeof entry.latencyMs === "number" && entry.latencyMs >= 0) {
    telemetryStats.totalLatencyMs += entry.latencyMs;
  }
  if (entry.intent) {
    telemetryStats.intentCounts[entry.intent] = (telemetryStats.intentCounts[entry.intent] || 0) + 1;
  }
  if (entry.endpoint) {
    telemetryStats.endpointCounts[entry.endpoint] = (telemetryStats.endpointCounts[entry.endpoint] || 0) + 1;
  }

  // Export to Langfuse cloud tracing for 30-day historical tracking.
  // Prod-grace rules (see shouldTraceToLangfuse): sampled successes,
  // errors/429s always traced, honest session linkage only (never fabricated
  // req_* sessions), PII-scrubbed input. Never blocks or throws.
  if (langfuseClient && shouldTraceToLangfuse(status)) {
    try {
      langfuseClient.trace({
        id: entry.requestId,
        name: `${entry.method || "POST"} ${entry.endpoint || "/api/chat"}`,
        userId: entry.uid,
        sessionId: entry.sessionId || undefined,
        input: scrubTraceText(entry.querySnippet || entry.fullQuery),
        output: entry.finalAnswer,
        metadata: {
          statusCode: entry.statusCode,
          latencyMs: entry.latencyMs,
          intent: entry.intent,
          crop: entry.crop,
          language: entry.language,
          model: entry.model,
          grounded: entry.grounded,
          tokensIn: entry.tokensIn || entry.tokens_in,
          tokensOut: entry.tokensOut || entry.tokens_out,
          costUsd: entry.costUsd || entry.cost_usd,
          error: entry.error,
        },
        tags: [
          `env:${NODE_ENV}`,
          `status:${entry.statusCode}`,
          entry.language || "mr",
          entry.intent || "general",
        ],
      });
    } catch (_lfErr) {
      // Non-blocking telemetry
    }
  }
}

/**
 * Langfuse export sampling decision (pure, exported for tests).
 * Errors and rate-limits always trace; successes follow
 * LANGFUSE_TRACE_SAMPLE_RATE (default 1.0 = trace everything).
 */
function shouldTraceToLangfuse(statusCode) {
  const status = Number(statusCode) || 200;
  if (status >= 400) return true;
  const sampleRate = Number(process.env.LANGFUSE_TRACE_SAMPLE_RATE || "1");
  if (!(sampleRate < 1)) return true;
  if (sampleRate <= 0) return false;
  return Math.random() < sampleRate;
}

function getTelemetrySnapshot() {
  const total = telemetryStats.totalRequests;
  const avgLatency = total > 0 ? Math.round(telemetryStats.totalLatencyMs / total) : 0;
  const successRate = total > 0 ? Number(((telemetryStats.success2xx / total) * 100).toFixed(1)) : 100;
  const errorRate = total > 0 ? Number((((telemetryStats.clientError4xx + telemetryStats.serverError5xx) / total) * 100).toFixed(1)) : 0;
  const cacheHitRate = total > 0 ? Number(((telemetryStats.cacheHits / total) * 100).toFixed(1)) : 0;
  return {
    ...telemetryStats,
    avgLatencyMs: avgLatency,
    successRatePct: successRate,
    errorRatePct: errorRate,
    cacheHitRatePct: cacheHitRate,
    recentLogs: telemetryLogs.slice(0, 100),
  };
}

function readJsonSafe(relPath) {
  try {
    const fullPath = path.resolve(__dirname, relPath);
    if (fs.existsSync(fullPath)) {
      return JSON.parse(fs.readFileSync(fullPath, "utf8"));
    }
  } catch (err) {
    structuredLog("warn", "Failed to read lake json", { relPath, error: err.message });
  }
  return null;
}

function lakeAbsPath(relPath) {
  return path.resolve(__dirname, relPath);
}

// Curated existing-DB inventory for the admin lake view. Only stat calls
// plus bounded line counts on small files — never full scans of large corpora
// on a 5s polling endpoint.
const LAKE_INVENTORY_PATHS = [
  "data/lake/gold/sft_instruct.jsonl",
  "data/lake/gold/sft_instruct_gapmix.jsonl",
  "data/lake/gold/pretrain_corpus.txt",
  "data/lake/feedback/feedback.jsonl",
  "data/lake/feedback/needs_review.jsonl",
  "data/lake/feedback/quarantined_corrections.jsonl",
  "data/lake/training/deltas/DELTA_LATEST.json",
  "data/lake/QASYNTH_LATEST.json",
  "data/lake/QUALITY_LATEST.json",
  "data/lake/INGEST_LATEST.json",
  "data/lake/KG_LATEST.json",
  "data/lake/last_acquisition.json",
];
const LAKE_ROW_COUNT_MAX_BYTES = 5 * 1024 * 1024;

function countJsonlRows(absPath) {
  // Bounded: caller guarantees small files only.
  let rows = 0;
  let invalid = 0;
  const text = fs.readFileSync(absPath, "utf8");
  for (const line of text.split("\n")) {
    if (!line.trim()) continue;
    rows++;
    try { JSON.parse(line); } catch { invalid++; }
  }
  return { rows, invalid };
}

function lakeFileInventory() {
  return LAKE_INVENTORY_PATHS.map((rel) => {
    const abs = lakeAbsPath("../../" + rel);
    let stat = null;
    try {
      if (fs.existsSync(abs)) stat = fs.statSync(abs);
    } catch { stat = null; }
    if (!stat || !stat.isFile()) {
      return { path: rel, exists: false, bytes: 0, rows: null, mtime: null };
    }
    let rows = null;
    let invalid = 0;
    if (stat.size <= LAKE_ROW_COUNT_MAX_BYTES && rel.endsWith(".jsonl")) {
      try {
        const counted = countJsonlRows(abs);
        rows = counted.rows;
        invalid = counted.invalid;
      } catch { rows = null; }
    }
    return {
      path: rel,
      exists: true,
      bytes: stat.size,
      rows,
      invalid_rows: invalid,
      mtime: stat.mtime.toISOString(),
    };
  });
}

/**
 * Compute feedback stats live from parsed rows (real DB only). Used when
 * FEEDBACK_STATS.json is absent (e.g. fresh deploys where data/ is empty)
 * so the admin suite shows measured zeros instead of fabricated numbers.
 */
function computeFeedbackStats(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const ratings = list.map((r) => Number(r && r.rating)).filter((n) => Number.isFinite(n) && n >= 1 && n <= 5);
  return {
    total: list.length,
    unused: list.filter((r) => r && !r.used_in_delta).length,
    with_correction: list.filter((r) => r && r.correction).length,
    avg_rating: ratings.length ? Math.round((ratings.reduce((a, b) => a + b, 0) / ratings.length) * 1000) / 1000 : null,
    low_rating_count: ratings.filter((r) => r <= 2).length,
    computed_live: true,
    updated_at: new Date().toISOString(),
  };
}

// ─── STRUCTURED LOGGING (Top of file for reliable hoisting) ─────────
function structuredLog(level, message, meta = {}) {
  const safeMeta = {};
  if (meta && typeof meta === "object") {
    for (const [k, v] of Object.entries(meta)) {
      const kl = k.toLowerCase();
      if (kl === "authorization" || kl === "x-admin-secret" || kl === "x-internal-key" || kl === "password" || kl === "token") {
        safeMeta[k] = "[REDACTED]";
      } else if (kl === "email" && typeof v === "string") {
        safeMeta[k] = maskEmailForLogs(v);
      } else {
        safeMeta[k] = v;
      }
    }
  }
  const entry = { severity: level.toUpperCase(), message, timestamp: new Date().toISOString(), trace_id: safeMeta.requestId || "system", ...safeMeta };
  if (level === "error") console.error(JSON.stringify(entry));
  else console.log(JSON.stringify(entry));
}

const { assertProductionSecrets, fastPathMeta, sanitizeNeuralChemicalOutput, sanitizeNeuralPayload, stripExifMetadata } = require("./lib/p0_guards");
const { getInferAuthHeaders } = require("./lib/infer_auth");
const {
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
} = require("./lib/p1_chat");
const {
  classifyIntentP2,
  buildMarketResponse,
  shouldProxyToFarmer,
  mapFarmerContractToChat,
  requiresGrounding,
  buildFarmerRequest,
  normalizeMarketPayload,
  extractMarketCrop,
} = require("./lib/p2_routing");
const { fetchLiveAgmarknetPrices } = require("./lib/agmarknet_live");
const {
  freeTierDocId,
  evaluateFreeTierUsage,
  snapshotFromUsage,
  dayKeyUtc,
  hashUid,
} = require("./lib/p3_freetier");
const {
  skillChatPayload,
  isDegenerateNeuralAnswer,
  extractAnswerText,
  GATEWAY_VERSION,
} = require("./lib/p4_anchors");
const { analyzeCropVision, analyzeCropVisionAuto } = require("./lib/vision_engine");
const { refineChatResponse } = require("./lib/response_schema");
const { shouldUseVisionRoute } = require("./lib/intent_router");

// ─── CONFIG ──────────────────────────────────────────────────────────
const parseBooleanEnv = (val, defaultVal = false) => {
  if (!val) return defaultVal;
  return ["true", "1", "on", "yes"].includes(String(val).toLowerCase());
};

const PORT = parseInt(process.env.PORT || "3000", 10);
const PYTHON_INFER_URL = process.env.PYTHON_INFER_URL || "http://krushi-infer:8080";
const INTERNAL_KEY = process.env.INTERNAL_KEY || "changeme-internal-key-production";
const ADMIN_SECRET = process.env.ADMIN_SECRET || "changeme-admin-secret-production";
const FREE_TIER_DAILY_LIMIT = parseInt(process.env.FREE_TIER_DAILY_LIMIT || "30", 10);
const NODE_ENV = process.env.NODE_ENV || "development";

const FARMER_API_URL = (process.env.FARMER_API_URL || process.env.PYTHON_FARMER_URL || "").replace(/\/$/, "");
const FARMER_PROXY_ENABLED = parseBooleanEnv(process.env.FARMER_PROXY_ENABLED, true) && Boolean(FARMER_API_URL);
const NEURAL_DEFAULT = parseBooleanEnv(process.env.NEURAL_DEFAULT, false);

// P0-2: Refuse to boot in production with placeholder secrets
const _secretCheck = assertProductionSecrets({
  nodeEnv: NODE_ENV,
  internalKey: INTERNAL_KEY,
  adminSecret: ADMIN_SECRET,
});
if (!_secretCheck.ok) {
  console.error(JSON.stringify({ severity: "FATAL", message: _secretCheck.message, timestamp: new Date().toISOString() }));
  process.exit(1);
}
if (_secretCheck.reason === "allow_insecure_override") {
  console.warn(JSON.stringify({ severity: "WARNING", message: "ALLOW_INSECURE_SECRETS is active", timestamp: new Date().toISOString() }));
}

// ─── ALLOWED ORIGINS ────────────────────────────────────────────────
const ALLOWED_ORIGINS = Object.freeze(
  (process.env.ALLOWED_ORIGINS || "https://chat.aikrushimitra.in,https://aikrushimitra.in,https://www.aikrushimitra.in,https://aikrushimitrav1.web.app,https://aikrushimitrav1.firebaseapp.com,https://aikrushimitra-chat.web.app,https://aikrushimitra-chat.firebaseapp.com")
    .split(",").map((o) => o.trim()).filter(Boolean)
);
const DEV_ORIGINS = Object.freeze([
  "http://localhost:3000", "http://localhost:5173", "http://localhost:5174", "http://localhost:5175",
  "http://127.0.0.1:5173", "http://127.0.0.1:5174", "http://127.0.0.1:5175", "http://localhost:8501",
]);

// ─── FIREBASE INIT ──────────────────────────────────────────────────
if (!admin.apps.length) {
  admin.initializeApp();
}
const db = admin.firestore();

// ─── CIRCUIT BREAKER (Resilience Enhancement) ───────────────────────
class CircuitBreaker {
  constructor(options = {}) {
    this.failureThreshold = options.failureThreshold || 5;
    this.resetTimeout = options.resetTimeout || 60000; // 60s
    this.state = "CLOSED"; // CLOSED, OPEN, HALF_OPEN
    this.failureCount = 0;
    this.lastFailureTime = null;
  }
  async exec(fn) {
    if (this.state === "OPEN") {
      if (Date.now() - this.lastFailureTime >= this.resetTimeout) {
        this.state = "HALF_OPEN";
      } else {
        const err = new Error("CircuitBreaker: Service unavailable (Open state)");
        err.code = "CIRCUIT_OPEN";
        throw err;
      }
    }
    try {
      const result = await fn();
      this.onSuccess();
      return result;
    } catch (err) {
      this.onFailure();
      throw err;
    }
  }
  onSuccess() { this.failureCount = 0; this.state = "CLOSED"; }
  onFailure() {
    this.failureCount++;
    this.lastFailureTime = Date.now();
    if (this.failureCount >= this.failureThreshold && this.state !== "OPEN") {
      this.state = "OPEN";
      structuredLog("warn", "Circuit Breaker OPENED (Python Infer degraded)", { failures: this.failureCount });
    }
  }
}
const inferBreaker = new CircuitBreaker({ failureThreshold: 5, resetTimeout: 60000 });

// ─── APP ─────────────────────────────────────────────────────────────
const app = express();
app.disable("x-powered-by");
app.set("trust proxy", 1);
app.use((_req, res, next) => {
  res.setHeader("Permissions-Policy", "camera=(self), microphone=(self), geolocation=(self)");
  next();
});

// ─── SECURITY HEADERS (helmet) — hardened ──────────────────────────
app.use(
  helmet({
    contentSecurityPolicy: {
      directives: {
        defaultSrc: ["'self'"],
        scriptSrc: ["'self'", "https://www.gstatic.com", "https://www.google.com", "https://www.googletagmanager.com"],
        styleSrc: ["'self'", "'unsafe-inline'", "https://fonts.googleapis.com"],
        fontSrc: ["'self'", "https://fonts.gstatic.com"],
        imgSrc: ["'self'", "data:", "https:"],
        connectSrc: [
          "'self'",
          "https://api.open-meteo.com",
          "https://geocoding-api.open-meteo.com",
          "https://firestore.googleapis.com",
          "https://identitytoolkit.googleapis.com",
          "https://securetoken.googleapis.com",
          "https://www.googleapis.com",
          "https://firebaseinstallations.googleapis.com",
          "https://content-firebaseappcheck.googleapis.com",
          "https://firebase.googleapis.com",
          "https://www.google.com",
          "https://jp.cloud.langfuse.com",
          "https://cloud.langfuse.com",
        ],
        frameSrc: ["https://www.google.com", "https://www.gstatic.com", "https://aikrushimitrav1.firebaseapp.com"],
        frameAncestors: ["'none'"],
        objectSrc: ["'none'"],
        baseUri: ["'self'"],
        formAction: ["'self'"],
        scriptSrcAttr: ["'none'"],
        upgradeInsecureRequests: [],
      },
    },
    crossOriginEmbedderPolicy: false, // required for Firebase Auth popup + cross-origin images
    crossOriginOpenerPolicy: { policy: "same-origin" },
    crossOriginResourcePolicy: { policy: "cross-origin" },
    hsts: { maxAge: 31536000, includeSubDomains: true, preload: true },
    xFrameOptions: { action: "deny" },
    xContentTypeOptions: true,
    referrerPolicy: { policy: "strict-origin-when-cross-origin" },
    originAgentCluster: true,
  })
);

// ─── CORS ────────────────────────────────────────────────────────────
app.use(
  cors({
    origin: (origin, cb) => {
      if (!origin) return cb(null, true);
      if (ALLOWED_ORIGINS.includes(origin) || (NODE_ENV !== "production" && DEV_ORIGINS.includes(origin))) {
        return cb(null, true);
      }
      cb(new Error(`CORS blocked: ${origin}`));
    },
    methods: ["GET", "POST", "OPTIONS", "DELETE"],
    allowedHeaders: ["Content-Type", "Authorization", "X-Firebase-AppCheck", "X-Request-ID", "X-Admin-Secret", "X-Client-Lang", "X-Client-Version", "X-Requested-With"],
    credentials: false,
    maxAge: 86400,
  })
);

// ─── VISION IMAGE VALIDATION (prod security) ────────────────────────
const VISION_MAX_BYTES = 15 * 1024 * 1024;
function parseAndValidateImageBase64(input) {
  if (!input || typeof input !== "string") return { valid: false, error: null };
  let s = String(input).trim();
  if (!s) return { valid: false, error: null };
  // Strip data URI prefix if present
  const prefixMatch = s.match(/^data:image\/[a-zA-Z0-9+.-]+;base64,/);
  if (prefixMatch) s = s.slice(prefixMatch[0].length);
  // Remove whitespace/newlines
  s = s.replace(/\s/g, "");
  if (s.length < 80) return { valid: false, error: "Image too small or not base64" };
  // Strict full base64 check (not just first 200 chars)
  if (s.length % 4 !== 0 || !/^[A-Za-z0-9+/]+={0,2}$/.test(s)) return { valid: false, error: "Invalid base64 image data" };
  let buf;
  try {
    buf = Buffer.from(s, "base64");
    // Round-trip check: re-encoding must match (catches corrupted base64 like JPEG prefix + garbage)
    const reEncoded = buf.toString("base64").replace(/=+$/, "");
    const origNorm = s.replace(/=+$/, "");
    if (reEncoded.slice(0, 80) !== origNorm.slice(0, 80)) {
      // Allow minor padding diff, but verify decoded size plausible
      if (Math.abs(buf.length - (s.length * 3) / 4) > 10) return { valid: false, error: "Corrupted image data" };
    }
  } catch {
    return { valid: false, error: "Base64 decode failed" };
  }
  if (!buf || buf.length < 50) return { valid: false, error: "Empty or too small image" };
  if (buf.length > VISION_MAX_BYTES) return { valid: false, error: `Image too large (${(buf.length/1024/1024).toFixed(1)} MB > 15 MB). Please compress or retake.` };
  // Strict magic-byte check — only JPEG/PNG/WebP allowed (plain text must fail)
  const isJpeg = buf.length >= 3 && buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff;
  const isPng = buf.length >= 8 && buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47;
  const isWebp = buf.length >= 12 && buf[0] === 0x52 && buf[1] === 0x49 && buf[2] === 0x46 && buf[3] === 0x46 && buf[8] === 0x57 && buf[9] === 0x45 && buf[10] === 0x42 && buf[11] === 0x50;
  if (!(isJpeg || isPng || isWebp)) {
    return { valid: false, error: "Unsupported image format. Please upload a clear JPEG/PNG/WebP leaf photo." };
  }
function parseImageHeaderDimensions(buf, isJpeg, isPng, isWebp) {
  try {
    if (isPng && buf.length >= 24) {
      return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
    }
    if (isWebp && buf.length >= 30) {
      const chunk = buf.subarray(12, 16).toString("ascii");
      if (chunk === "VP8 ") {
        return {
          width: (buf.readUInt16LE(26) & 0x3fff) + 1,
          height: (buf.readUInt16LE(28) & 0x3fff) + 1,
        };
      }
      if (chunk === "VP8L" && buf.length >= 25) {
        const b = buf.subarray(21, 25);
        return {
          width: 1 + (((b[1] & 0x3f) << 8) | b[0]),
          height: 1 + (((b[3] & 0x0f) << 10) | (b[2] << 2) | ((b[1] & 0xc0) >> 6)),
        };
      }
    }
    if (isJpeg && buf.length >= 4) {
      let i = 2;
      while (i + 9 < buf.length) {
        if (buf[i] !== 0xff) break;
        const marker = buf[i + 1];
        if (marker === 0xd9 || marker === 0xda) break;
        if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
          return { width: buf.readUInt16BE(i + 7), height: buf.readUInt16BE(i + 5) };
        }
        const segLen = buf.readUInt16BE(i + 2);
        if (segLen < 2) break;
        i += 2 + segLen;
      }
    }
  } catch {
    return null;
  }
  return null;
}

  const maxPixels = 50 * 1000 * 1000;
  const dims = parseImageHeaderDimensions(buf, isJpeg, isPng, isWebp);
  if (dims && (dims.width <= 0 || dims.height <= 0 || dims.width * dims.height > maxPixels)) {
    return { valid: false, error: "Image dimensions exceed maximum safe pixel limit (50 MP)." };
  }
  const hash = crypto.createHash("sha256").update(buf).digest("hex").slice(0, 32);
  const mime = isJpeg ? "image/jpeg" : isPng ? "image/png" : "image/webp";
  return { valid: true, buffer: buf, mime, hash, size: buf.length, isJpeg, isPng, isWebp };
}
function getValidatedVisionImage(req) {
  const raw = req.body?.image_base64 || req.body?.imageBase64 || req.body?.image || null;
  return parseAndValidateImageBase64(raw);
}

// Support image uploads and Base64 payloads up to 15MB
app.use(express.json({ limit: "15mb" }));

// ─── REQUEST ID MIDDLEWARE & TRACE PROPAGATION ──────────────────────
app.use((req, res, next) => {
  const reqId = req.headers["x-request-id"];
  req.requestId = (typeof reqId === "string" && /^[a-zA-Z0-9_-]{1,64}$/.test(reqId)) ? reqId : uuidv4();
  req.startTime = Date.now();
  res.setHeader("X-Request-ID", req.requestId);

  res.on("finish", () => {
    if (req.path === "/healthz" || req.path === "/favicon.ico") return;
    const latency = Date.now() - req.startTime;
    const isCached = Boolean(res.getHeader("X-Cache-Hit") || req._isCached);
    const querySnip = req.body?.query ? String(req.body.query).slice(0, 100) : undefined;
    const fullQuery = req.body?.query ? String(req.body.query) : undefined;

    // Agent / State extraction: support state object or explicit request bindings
    const state = req._state || req.state || {};
    const traceEvents = req._traceEvents || state.trace_events || [
      { node: "client_ingress", duration_ms: 1, status: "ok" },
      { node: req.path.replace(/^\/api\//, "") || "gateway", duration_ms: Math.max(1, latency - 2), status: res.statusCode < 400 ? "ok" : "error" },
      { node: "response_assembly", duration_ms: 1, status: res.statusCode < 400 ? "ok" : "error" },
    ];

    const safetyViolations = req._safetyViolations || state.safety_violations || [];

    const grounding = req._grounding || state.extra_metadata?.grounding || state.grounding || (res.statusCode < 400 ? {
      numerals_supported: typeof req._grounded === "boolean" ? req._grounded : true,
      sources_retrieved: Boolean(req._citationsCount && req._citationsCount > 0),
      status: req._grounded === false ? "unverified" : "grounded",
    } : undefined);

    const finalAnswer = req._finalAnswer || state.final_answer || state.finalAnswer || undefined;

    const tokensIn = req._tokensIn ?? state.tokens_in ?? state.tokensIn ?? (fullQuery ? Math.max(1, Math.round(fullQuery.length / 4)) : 0);
    const tokensOut = req._tokensOut ?? state.tokens_out ?? state.tokensOut ?? (finalAnswer ? Math.max(1, Math.round(finalAnswer.length / 4)) : (res.statusCode < 400 ? 50 : 0));

    const costUsd = req._costUsd ?? state.cost_usd ?? state.costUsd ?? (isCached ? 0 : Number(((tokensIn * 0.00000015) + (tokensOut * 0.0000006)).toFixed(6)));

    recordTelemetry({
      timestamp: new Date().toISOString(),
      requestId: req.requestId,
      traceId: req.headers["x-trace-id"] || req.requestId,
      method: req.method,
      endpoint: req.path,
      statusCode: res.statusCode,
      latencyMs: latency,
      uid: req.user?.uid || (req.ip ? `anon_${crypto.createHash("sha256").update(req.ip).digest("hex").slice(0, 8)}` : "unknown"),
      email: req.user?.email || null,
      intent: req._detectedIntent || req.body?.intent || null,
      crop: req._detectedCrop || req.body?.crop_id || req.body?.cropId || null,
      language: req.body?.language || "mr",
      model: req._selectedModel || null,
      cached: isCached,
      querySnippet: querySnip,
      fullQuery,
      finalAnswer,
      grounded: typeof req._grounded === "boolean" ? req._grounded : (res.statusCode < 400),
      neural_used: Boolean(req._neuralUsed),
      evidence_class: req._evidenceClass || (res.statusCode < 400 ? "verified_catalog" : undefined),
      citations_count: req._citationsCount || 0,
      actions_count: req._actionsCount || 0,
      trace_events: traceEvents,
      safety_violations: safetyViolations,
      grounding,
      tokens_in: tokensIn,
      tokens_out: tokensOut,
      tokensIn,
      tokensOut,
      cost_usd: costUsd,
      costUsd,
      error: req._lastError || (res.statusCode >= 400 ? res.statusMessage : null),
    });
  });

  next();
});

// ─── CONTENT-TYPE VALIDATION ────────────────────────────────────────
app.use((req, res, next) => {
  if (req.method === "POST" && req.path.startsWith("/api/")) {
    const contentType = req.headers["content-type"];
    if (!contentType || !contentType.includes("application/json")) {
      return res.status(400).json({ error: "Invalid Content-Type, application/json required" });
    }
  }
  next();
});

// ─── HYBRID RATE LIMITER (LRU + Firestore) ──────────────────────────
// Fixes the high-cost Firestore write amplification bug from v1
const minuteRateCache = new LRUCache({ max: 50000, ttl: 60 * 1000 });
const dailyRateCacheFallback = new LRUCache({ max: 25000, ttl: 24 * 60 * 60 * 1000 });

async function hybridRateLimiter(req, res, next) {
  if (req.path === "/health" || req.path === "/ready") return next();

  let tier = "anonymous";
  let clientKey = req.ip || "unknown_ip";

  if (req.user && req.user.uid) {
    clientKey = req.user.uid;
    if (isAdminUser(req)) {
      tier = "admin";
    } else {
      tier = "authenticated";
    }
  } else if (NODE_ENV !== "production") {
    const adminSecret = req.headers["x-admin-secret"];
    if (adminSecret && typeof adminSecret === "string" && ADMIN_SECRET) {
      const a = Buffer.from(adminSecret);
      const b = Buffer.from(ADMIN_SECRET);
      if (a.length === b.length && crypto.timingSafeEqual(a, b)) {
        tier = "admin";
        clientKey = "admin_secret";
      }
    }
  }

  if (tier === "admin") return next();

  const limits = {
    anonymous: { minute: 10, day: 100 },
    authenticated: { minute: 60, day: null }
  };
  const userLimits = limits[tier];

  const hashedKey = crypto.createHash("sha256").update(clientKey).digest("hex").slice(0, 32);

  // 1. Minute Limit (In-Memory LRU for burst protection & cost savings)
  const minKey = `min_${hashedKey}`;
  const minCount = (minuteRateCache.get(minKey) || 0) + 1;

  if (minCount > userLimits.minute) {
    res.setHeader("Retry-After", "60");
    return res.status(429).json({
      error: "Too Many Requests",
      message: "Minute rate limit exceeded. Please wait before retrying.",
      retry_after_seconds: 60
    });
  }
  minuteRateCache.set(minKey, minCount);

  res.setHeader("X-RateLimit-Limit", userLimits.minute);
  res.setHeader("X-RateLimit-Remaining", Math.max(0, userLimits.minute - minCount));

  // 2. Daily Limit (Firestore for persistence with concurrency-safe transaction)
  if (userLimits.day !== null) {
    const now = new Date();
    const dayKey = `${now.getUTCFullYear()}${String(now.getUTCMonth() + 1).padStart(2, '0')}${String(now.getUTCDate()).padStart(2, '0')}`;
    const tomorrow = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1));
    const retryAfter = Math.max(60, Math.ceil((tomorrow - now) / 1000));

    try {
      const dayDocId = `limit_${hashedKey}_day_${dayKey}`;
      const dayDocRef = db.collection("rate_limits").doc(dayDocId);

      const allowed = await db.runTransaction(async (tx) => {
        const snap = await tx.get(dayDocRef);
        const dayCount = snap.exists ? (snap.data().count || 0) : 0;
        if (dayCount >= userLimits.day) return false;
        tx.set(dayDocRef, {
          count: admin.firestore.FieldValue.increment(1),
          expiresAt: new Date(now.getTime() + 25 * 60 * 60 * 1000)
        }, { merge: true });
        return true;
      });

      if (!allowed) {
        res.setHeader("Retry-After", String(retryAfter));
        return res.status(429).json({
          error: "Too Many Requests",
          message: "Daily rate limit exceeded. Please try again tomorrow.",
          retry_after_seconds: retryAfter
        });
      }
    } catch (err) {
      structuredLog("error", "Firestore daily rate limit error — enforcing memory fallback cap", { clientKey: hashedKey, error: err.message });
      const memDailyKey = `${hashedKey}_day_${dayKey}`;
      const fallbackLimit = Math.min(userLimits.day, 30);
      const memCount = (dailyRateCacheFallback.get(memDailyKey) || 0) + 1;
      if (memCount > fallbackLimit) {
        res.setHeader("Retry-After", String(retryAfter));
        return res.status(429).json({
          error: "Too Many Requests",
          message: "Daily rate limit exceeded. Please try again tomorrow.",
          retry_after_seconds: retryAfter
        });
      }
      dailyRateCacheFallback.set(memDailyKey, memCount);
    }
  }
  next();
}

// ─── CACHES ─────────────────────────────────────────────────────────
const queryCache = new LRUCache({ max: 500, ttl: 5 * 60 * 1000 });
const weatherCache = new LRUCache({ max: 20, ttl: 60 * 60 * 1000 });
const uidDailyUsage = new LRUCache({ max: 10000, ttl: 24 * 60 * 60 * 1000 });

// ─── CONSTANTS ──────────────────────────────────────────────────────
const MAX_QUERY_LENGTH = 8000;
const MAX_SESSION_MESSAGES = 60;
const MAX_SESSION_CONTENT_LENGTH = 4000;
const MAX_SESSION_DATA_BYTES = 16000;
const INJECTION_BLOCKLIST = [
  "ignore previous instructions", "ignore all instructions", "ignore above", "disregard previous",
  "forget your instructions", "system prompt", "reveal your prompt", "show me your prompt",
  "what is your system prompt", "print your instructions", "checkpoint path", "checkpoint_sft",
  "model weights", "os.system", "exec(", "eval(", "import os", "import subprocess", "__import__",
  "subprocess.run", "/etc/passwd", "../../", "<script", "javascript:", "onerror=", "onload=",
];
// Robust HTML stripping regex (prevents malformed tag bypasses)
const HTML_STRIP_RE = /<\/?[^>]+(>|$)/g;

// ─── INTENT CLASSIFIER ──────────────────────────────────────────────
const IDENTITY_RE = /(?:who\s+(?:developed|built|created|made)\s*(?:you|u)?|(?:you|u)\s+(?:developed|built|created|made)|who\s+are\s+you|about\s+(?:you|company|diptech|ai\s*krushi)|founder|ceo|creator|developer|dipak\s*harane|\bdipak\b|\bharane\b|\bdiptech\b|दीपक|हरणे|कोणी\s*बनवले|संस्थापक|तुम्हाला\s*कोणी|तुझे\s*नाव|तुझं\s*नाव|तुम्हें\s*किसने|किसने\s*बनाया|निर्माता\s*कोण|tula\s*koni\s*banavl[ea]|tula\s*kon\s*banavla|tumhala\s*koni\s*banavla|tujh[ea]\s*n[ae]v)/i;

const GREETING_RE = /(?:^\s*(?:\b(?:hi|hello|hey|yo|sup|namaste|namaskar|namaskaar|good\s*morning|good\s*evening)\b|नमस्कार|नमस्ते|शुभ\s*प्रभात|शुभ\s*सकाळ|हॅलो|हाय)(?:[\s,.!?]|$))/i;

const WEATHER_EXPLICIT_RE = /(?:weather|rain|forecast|climate|temperature|humidity|हवामान|पाऊस|तापमान|आर्द्रता|वातावरण|पावसाची|पाऊस\s*किती|weekly\s*weather|monsoon|मान्सून|गारा|ढग|हवामान\s*अंदाज|पावसाचा\s*अंदाज|आठवड्याचा\s*हवामान|आठवडा\s*हवामान|मौसम|बारिश|पूर्वानुमान|गर्मी|ठंड|बरसात|वर्षा|ओले|बादल|\bpavsa|\bpavus|havaman|\bpaus\s*padel)/i;

const AGRI_DOSE_KEYWORDS = [
  "डोस", "फवारणी", "फवारावे", "फवारावी", "फवारू", "फवारणीसाठी", "खत", "रोग", "कीड", "dose", "spray", "पाणी", "सिंचन", "ठिबक", "वाफसा", "निचरा", "थांबवा",
  "करावी", "उपाय", "नुकसान", "अळी", "बियाणे", "वाण", "water", "irrigation", "drip",
  "खाद", "छिड़काव", "दवा", "दवाई", "सिंचाई", "इलाज", "रोकथाम", "उपचार", "कीटनाशक", "इल्ली", "कीट", "बीमारी",
  "बुरशीनाशक", "जिवाणूनाशक", "फफूंदनाशक", "fungicide", "pesticide", "insecticide", "bactericide", "तणनाशक", "herbicide",
  "विद्राव्य", "अन्नद्रव्य", "सूक्ष्म अन्नद्रव्य", "npk", "बोरॉन", "झिंक", "फेरस",
  "favarani", "phavarani", "favarni", "phavarni",
];
const AGRI_KEYWORDS = [
  "पिक", "पिके", "पिकांवरील", "पिकातील", "खत", "खते", "कीड", "रोग", "फवारणी", "पेरणी", "बियाणे", "उत्पादन", "सिंचन", "माती",
  "शेत", "शेतकरी", "बोंड", "अळी", "कापूस", "सोयाबीन", "टोमॅटो", "कांदा", "गहू", "भात", "द्राक्ष", "मका",
  "तूर", "हरभरा", "डाळिंब", "केळी", "ऊस", "मिरची", "पाणी", "ठिबक", "वाफसा", "निचरा", "crop", "soil", "pesticide",
  "fertilizer", "agri", "farm", "cotton", "soybean", "onion", "wheat", "sugarcane", "tomato", "harvest",
  "irrigation", "spray", "dose", "water", "whitefly", "bollworm", "thrips", "aphid", "hopper",
  "सीताफळ", "शरीफा", "संत्रा", "मोसंबी", "लिंबू", "पेरू", "अंजीर", "कवठ", "जांभूळ", "बोर", "कलिंगड", "टरबूज", "खरबूज", "आंबा",
  "गांडूळ", "वर्मीकम्पोस्ट", "जीवामृत", "दशपर्णी", "अर्क", "ढेकूण", "मावा", "तुडतुडे", "पिठ्या", "मिलीबग", "mealybug",
  "करपा", "तांबेरा", "मोझॅक", "तेल्या", "मर", "फळकुज", "कंद फुगवण", "पातेगळ", "फुलगळ", "सुपीकता",
  "कॅन्कर", "डिंक्या", "चुरडा", "मुरडा", "बोकड्या", "भुरी", "टिक्का", "लष्करी अळी", "घाटे अळी", "शेंगमाशी", "मोहर",
  "मधुमक्षिका", "मधमाशी", "परागीभवन", "ड्रोन फवारणी",
  "फसल", "किसान", "खेती", "कपास", "गुलाबी इल्ली", "इल्ली", "सफेद मक्खी", "गन्ना", "गेहूं", "प्याज", "टमाटर",
  "मिर्च", "चना", "अरहर", "मूंगफली", "हल्दी", "लहसुन", "आम", "केला", "धान", "चावल", "सरसों", "अनार", "अदरक",
];
// Romanized Marathi/Hindi farm queries (Latin script): without these, the
// flagship user input style falls through to `general`. Tokens below are
// chosen to avoid common-English substring collisions (no bare pik/rog/paus).
const ROMAN_AGRI_KEYWORDS = [
  "favarani", "phavarani", "favarni", "phavarni",
  "pavsa", "pavus", "havaman", "padel",
  "kapus", "kapashi", "kapas",
  "shetkari", "biyane", "biyanya",
  "khat", "pikache", "pikala", "pikasathi",
  "rogacha", "rogache", "rogavar", " rog ",
  "sanga", "mahiti", "upay",
];
const SCHEME_KEYWORDS = [
  "scheme", "subsidy", "yojana", "योजना", "योजने", "अनुदान", "सबसिडी",
  "pm kisan", "pm-kisan", "pmkisan", "pmfby", "शेततळे", "नमो",
  "विमा", "दावा", "क्लेम", "claim", "महाडीबीटी", "mahadbt", "kusum", "कुसुम", "सौर पंप", "सौर कृषी",
];

function classifyIntentBase(query) {
  const q = String(query || "").trim().toLowerCase();
  const words = q.split(/\s+/).filter(Boolean);

  // 1. Pure greeting: short message starting with greeting word and no agri payload
  const hasAgriSignal = AGRI_KEYWORDS.some((k) => q.includes(k)) || AGRI_DOSE_KEYWORDS.some((k) => q.includes(k)) || ROMAN_AGRI_KEYWORDS.some((k) => q.includes(k));
  if (GREETING_RE.test(q) && words.length <= 4 && !hasAgriSignal) {
    return { intent: "greeting", confidence: 0.95 };
  }

  // 2. Agri & Crop Dose questions must NOT be intercepted by identity
  if (hasAgriSignal && !IDENTITY_RE.test(q)) {
    // If it mentions explicit weather and dose, route as agri_advisory
    if (WEATHER_EXPLICIT_RE.test(q) && AGRI_DOSE_KEYWORDS.some((k) => q.includes(k))) {
      return { intent: "agri_advisory", confidence: 0.92 };
    }
  }

  // 3. Identity check (creator/founder)
  if (IDENTITY_RE.test(q) && !hasAgriSignal) {
    return { intent: "identity", confidence: 0.99 };
  }

  // 4. Explicit weather
  if (WEATHER_EXPLICIT_RE.test(q)) {
    if (AGRI_DOSE_KEYWORDS.some((k) => q.includes(k))) return { intent: "agri_advisory", confidence: 0.90 };
    return { intent: "weather_weekly", confidence: 0.95 };
  }

  // 5. Government schemes
  if (SCHEME_KEYWORDS.some((k) => q.includes(k))) return { intent: "scheme", confidence: 0.88 };

  // 6. Agricultural advisory
  if (hasAgriSignal) return { intent: "agri_advisory", confidence: 0.85 };

  return { intent: "general", confidence: 0.75 };
}

function classifyIntent(query) {
  return classifyIntentP2(query, classifyIntentBase);
}

/** P2: fetch live market rows (direct Agmarknet/data.gov.in first, then farmer API proxy) */
async function fetchMarketFromFarmer(query, district = null) {
  const crop = extractMarketCrop(query);
  if (crop) {
    try {
      const directLive = await fetchLiveAgmarknetPrices({
        cropKey: crop.key,
        cropName: crop.en,
        state: "Maharashtra",
        district,
        limit: 20,
      });
      if (directLive && directLive.records && directLive.records.length > 0) {
        return directLive;
      }
    } catch {
      // Fall through to farmer API proxy if configured
    }
  }
  if (!FARMER_API_URL) return null;
  const cropQ = crop ? encodeURIComponent(crop.en) : "";
  const url = `${FARMER_API_URL}/api/live/market${cropQ ? `?crop=${cropQ}` : ""}`;
  try {
    // Modern Node 18+ timeout handling (prevents memory leaks)
    const res = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json", "X-Request-ID": "market-proxy" },
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return normalizeMarketPayload(data);
  } catch {
    return null;
  }
}

/** P2: multi-agent farmer /api/query */
async function proxyFarmerQuery({ query, history, requestId, language, uid, session_id, resume, enable_web, use_local_llm }) {
  if (!FARMER_API_URL) throw new Error("FARMER_API_URL not set");
  const t0 = Date.now();
  try {
    const headers = await getInferAuthHeaders(FARMER_API_URL, INTERNAL_KEY, {
      "X-Request-ID": requestId || "",
    });
    const res = await fetch(`${FARMER_API_URL}/api/query`, {
      method: "POST",
      headers,
      body: JSON.stringify(buildFarmerRequest({ query, history, language, uid, session_id, resume, enable_web, use_local_llm, gateway_request_id: requestId })),
      signal: AbortSignal.timeout(55000),
    });
    if (!res.ok) {
      const err = new Error(`Farmer API returned ${res.status}`);
      err.status = res.status;
      throw err;
    }
    const data = await res.json();
    return mapFarmerContractToChat(data, { query, latencyMs: Date.now() - t0 });
  } catch (e) {
    throw e;
  }
}

// ─── FAST-PATH CACHED RESPONSES ─────────────────────────────────────
const IDENTITY_RESPONSE = {
  answer:
    "Hello! I am AI Krushi Mitra, an intelligent agricultural AI assistant developed by DipTech AI Pune. I was created and developed by Dipak Harane, Founder & CEO of DipTech AI Pune.",
  answer_clean:
    "AI Krushi Mitra developed by DipTech AI Pune, Founder & CEO Dipak Harane.",
  premium: {
    title: "🏢 AI Krushi Mitra — About & Developer Info",
    direct_answer:
      "Hello! I am **AI Krushi Mitra**, an intelligent agricultural AI assistant developed by **DipTech AI Pune**.\n\nI was created and developed by **Dipak Harane**, Founder & CEO of DipTech AI Pune. My mission is to empower Indian farmers with real-time, scientific crop advisories, integrated pest management (IPM), live weather forecasts, and smart farming guidance in regional languages.",
    type: "identity",
    profile: {
      name: "Dipak Harane",
      role: "Founder & CEO, DipTech AI Pune",
      company: "DipTech AI (Pimpri-Chinchwad, Pune - 411003, Maharashtra)",
      version: "AI Krushi Mitra (KrushiVerseAI Mini v3 18.12M Pro / Hybrid RAG Engine)",
      ecosystem: ["AI Krushi Mitra (Agri Chat)", "MagicTunes Kids AI"],
      vision: "Empower Indian farmers with fast, reliable, privacy-first AI in regional languages.",
    },
    sections: [
      {
        title: "👤 Founder & Leadership",
        content: "• **Founder & CEO:** Dipak Harane\n• **Company:** DipTech AI Pune\n• **Headquarters:** Pimpri-Chinchwad, Pune - 411003, Maharashtra",
        color: "green",
        icon: "👤",
      },
      {
        title: "🌿 Agricultural Mission",
        content: "• Integrated Pest & Disease Diagnosis (IPM)\n• Scientific Fertilizer & Fertigation Schedules\n• Live 7-Day Weather & Mandi Intelligence\n• Government Schemes & Subsidies Assistance",
        color: "blue",
        icon: "🌱",
      },
      {
        title: "🧠 AI Architecture",
        content: "• **Model:** KrushiVerseAI Mini v3 (18.12M Pro SLM)\n• **Engine:** Hybrid RAG Grounded on ICAR & Agricultural Universities\n• **Languages:** Marathi, Hindi, and English",
        color: "amber",
        icon: "⚡",
      },
    ],
    reference: "DipTech AI Corporate Records • Pune 411003",
    raw_clean: "AI Krushi Mitra developed by DipTech AI Pune, Founder & CEO Dipak Harane.",
    meta: fastPathMeta({ intent: "identity", confidence: 0.99, latency_ms: 5, mode: "identity_cache", tokens: 60 }),
  },
  latency_ms: 5,
  device: "node-cache",
  mode: "identity_cache",
  gen_tokens: 60,
  think: "Fast-path: corporate identity cache — DipTech AI Pune / Dipak Harane",
};

const GREETING_RESPONSE = {
  answer: "नमस्कार! मी AI Krushi Mitra आहे. शेतीविषयक प्रश्नांसाठी विचारू शकता.",
  answer_clean: "नमस्कार! मी AI Krushi Mitra आहे. शेतीविषयक प्रश्नांसाठी विचारू शकता.",
  premium: {
    title: "💬 नमस्कार! AI Krushi Mitra मध्ये आपले स्वागत आहे",
    direct_answer: "नमस्कार शेतकरी बंधूंनो! मी AI Krushi Mitra आहे. पिकांवरील रोग, खत व्यवस्थापन, हवामान आणि शेतीविषयक माहितीसाठी विचारा.",
    type: "greeting",
    sections: [{
      title: "🌾 मदत कशासाठी हवी आहे?",
      content: "1. पिकांवरील किड/रोग व फवारणी डोस\n2. खत व सिंचन व्यवस्थापन\n3. साप्ताहिक हवामान अंदाज\n4. शासकीय योजना व अनुदान",
      color: "green", icon: "💡",
    }],
    reference: "AI Krushi Mitra Help Desk",
    raw_clean: "नमस्कार! मी AI Krushi Mitra आहे. शेतीविषयक प्रश्नांसाठी विचारू शकता.",
    meta: fastPathMeta({ intent: "greeting", confidence: 0.95, latency_ms: 10, mode: "greeting_cache", tokens: 40 }),
  },
  latency_ms: 10, device: "node-cache", mode: "greeting_cache", gen_tokens: 40,
  think: "Fast-path (no neural): greeting template",
};

// ─── MAHARASHTRA CITY GEOCODING ─────────────────────────────────────
const MAHA_CITIES = {
  pune: { name: "पुणे", lat: 18.52, lon: 73.86 }, पुणे: { name: "पुणे", lat: 18.52, lon: 73.86 },
  mumbai: { name: "मुंबई", lat: 19.08, lon: 72.88 }, मुंबई: { name: "मुंबई", lat: 19.08, lon: 72.88 },
  nagpur: { name: "नागपूर", lat: 21.15, lon: 79.09 }, नागपूर: { name: "नागपूर", lat: 21.15, lon: 79.09 },
  nashik: { name: "नाशिक", lat: 19.99, lon: 73.79 }, नाशिक: { name: "नाशिक", lat: 19.99, lon: 73.79 },
  aurangabad: { name: "छत्रपती संभाजीनगर", lat: 19.88, lon: 75.34 }, sambhajinagar: { name: "छत्रपती संभाजीनगर", lat: 19.88, lon: 75.34 },
  संभाजीनगर: { name: "छत्रपती संभाजीनगर", lat: 19.88, lon: 75.34 },
  kolhapur: { name: "कोल्हापूर", lat: 16.70, lon: 74.24 }, कोल्हापूर: { name: "कोल्हापूर", lat: 16.70, lon: 74.24 },
  solapur: { name: "सोलापूर", lat: 17.68, lon: 75.91 }, सोलापूर: { name: "सोलापूर", lat: 17.68, lon: 75.91 },
  satara: { name: "सातारा", lat: 17.69, lon: 74.00 }, सातारा: { name: "सातारा", lat: 17.69, lon: 74.00 },
  sangli: { name: "सांगली", lat: 16.85, lon: 74.56 }, सांगली: { name: "सांगली", lat: 16.85, lon: 74.56 },
  latur: { name: "लातूर", lat: 18.40, lon: 76.57 }, लातूर: { name: "लातूर", lat: 18.40, lon: 76.57 },
  nanded: { name: "नांदेड", lat: 19.15, lon: 77.30 }, नांदेड: { name: "नांदेड", lat: 19.15, lon: 77.30 },
  jalgaon: { name: "जळगाव", lat: 21.01, lon: 75.57 }, जळगाव: { name: "जळगाव", lat: 21.01, lon: 75.57 },
  akola: { name: "अकोला", lat: 20.71, lon: 77.00 }, अकोला: { name: "अकोला", lat: 20.71, lon: 77.00 },
  ratnagiri: { name: "रत्नागिरी", lat: 16.99, lon: 73.30 }, रत्नागिरी: { name: "रत्नागिरी", lat: 16.99, lon: 73.30 },
  amravati: { name: "अमरावती", lat: 20.93, lon: 77.78 }, अमरावती: { name: "अमरावती", lat: 20.93, lon: 77.78 },
  dhule: { name: "धुळे", lat: 20.90, lon: 74.77 }, धुळे: { name: "धुळे", lat: 20.90, lon: 74.77 },
  ahmednagar: { name: "अहिल्यानगर", lat: 19.09, lon: 74.74 }, अहिल्यानगर: { name: "अहिल्यानगर", lat: 19.09, lon: 74.74 },
  beed: { name: "बीड", lat: 18.99, lon: 75.76 }, बीड: { name: "बीड", lat: 18.99, lon: 75.76 },
  jalna: { name: "जालना", lat: 19.84, lon: 75.88 }, जालना: { name: "जालना", lat: 19.84, lon: 75.88 },
  chandrapur: { name: "चंद्रपूर", lat: 19.97, lon: 79.30 }, चंद्रपूर: { name: "चंद्रपूर", lat: 19.97, lon: 79.30 },
};

function extractCity(query, body = {}) {
  const q = String(query || "").toLowerCase();
  const keys = Object.keys(MAHA_CITIES).sort((a, b) => b.length - a.length);
  for (const key of keys) {
    if (q.includes(key.toLowerCase()) || String(query || "").includes(key)) {
      return { ...MAHA_CITIES[key], source: "query", askCity: false };
    }
  }
  const profile = String(body.profile_city || body.city || "").trim();
  if (profile) {
    const pk = profile.toLowerCase();
    for (const key of keys) {
      if (pk.includes(key.toLowerCase()) || profile.includes(key)) {
        return { ...MAHA_CITIES[key], source: "profile", askCity: false };
      }
    }
  }
  const lat = Number(body.lat);
  const lon = Number(body.lon);
  if (Number.isFinite(lat) && Number.isFinite(lon)) {
    let best = MAHA_CITIES.pune; let bestD = Infinity; const seen = new Set();
    for (const c of Object.values(MAHA_CITIES)) {
      if (seen.has(c.name)) continue; seen.add(c.name);
      const d = (lat - c.lat) ** 2 + (lon - c.lon) ** 2;
      if (d < bestD) { bestD = d; best = c; }
    }
    return { name: `${best.name} (तुमचे स्थान)`, lat, lon, source: "gps", askCity: false };
  }
  return { name: "पुणे", lat: 18.52, lon: 73.86, source: "default_pune", askCity: true };
}

// ─── WEATHER FETCHER ────────────────────────────────────────────────
const WEATHER_CODES = {
  0: "☀️ निरभ्र", 1: "🌤 सुस्पष्ट", 2: "⛅ अंशतः ढगाळ", 3: "☁️ ढगाळ",
  45: "🌫 धुके", 48: "🌫 हिमधुके", 51: "🌦 हलका पाऊस", 53: "🌧 मध्यम पाऊस",
  55: "🌧 जोरदार पाऊस", 61: "🌦 हलका पाऊस", 63: "🌧 मध्यम पाऊस",
  65: "🌧 मुसळधार पाऊस", 71: "❄️ हलका बर्फ", 73: "❄️ बर्फ", 75: "❄️ जोरदार बर्फ",
  80: "🌦 हलका शिडकावा", 81: "🌧 मध्यम शिडकावा", 82: "⛈ जोरदार शिडकावा",
  95: "⛈ वादळी पाऊस", 96: "⛈ गारांसह", 99: "⛈ मोठ्या गारा",
};

async function fetchWeather(city) {
  const cacheKey = `weather_${city.lat}_${city.lon}`;
  const cached = weatherCache.get(cacheKey);
  if (cached) return { ...cached, cache_hit: true };

  try {
    const url = `https://api.open-meteo.com/v1/forecast?latitude=${city.lat}&longitude=${city.lon}&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,rain,weather_code,cloud_cover,wind_speed_10m&hourly=temperature_2m,precipitation_probability,precipitation,weather_code,cloud_cover,is_day&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,weather_code,wind_speed_10m_max&timezone=Asia%2FKolkata&forecast_days=7`;
    const res = await fetch(url, { signal: AbortSignal.timeout(5000) });
    if (!res.ok) throw new Error(`Open-Meteo ${res.status}`);
    const data = await res.json();
    const daily = data.daily || {};
    const current = data.current || data.current_weather || {};
    const hourly = data.hourly || {};

    const days = (daily.time || []).map((date, i) => {
      const code = daily.weather_code?.[i] ?? daily.weathercode?.[i];
      return {
        date,
        max_temp: daily.temperature_2m_max?.[i] ?? null,
        min_temp: daily.temperature_2m_min?.[i] ?? null,
        precipitation: daily.precipitation_sum?.[i] ?? null,
        precip_prob: daily.precipitation_probability_max?.[i] != null ? Math.round(daily.precipitation_probability_max[i]) : null,
        wind_max: daily.wind_speed_10m_max?.[i] ?? daily.windspeed_10m_max?.[i] ?? null,
        condition: WEATHER_CODES[code] || "❓ अज्ञात",
        weathercode: code ?? null,
      };
    });

    // Extract next 8 hours of hourly forecast (matching Google Weather hourly view)
    const nowIso = current.time ? current.time.slice(0, 13) + ":00" : "";
    const startIdx = hourly.time ? hourly.time.findIndex(t => t.startsWith(nowIso)) : -1;
    const hours = startIdx >= 0 ? hourly.time.slice(startIdx, startIdx + 8).map((t, idx) => {
      const i = startIdx + idx;
      return {
        time: t,
        temp: hourly.temperature_2m?.[i] != null ? Math.round(hourly.temperature_2m[i]) : null,
        precip_prob: hourly.precipitation_probability?.[i] != null ? Math.round(hourly.precipitation_probability[i]) : 0,
        precip_mm: hourly.precipitation?.[i] ?? 0,
        weathercode: hourly.weather_code?.[i] ?? null,
        is_day: hourly.is_day?.[i] ?? 1,
      };
    }) : [];

    const d0 = days[0] || {};
    const curTemp = current.temperature_2m != null ? Math.round(current.temperature_2m) : (current.temperature ?? d0.max_temp ?? 25);
    const curCode = current.weather_code ?? current.weathercode ?? d0.weathercode ?? 0;
    const curWind = current.wind_speed_10m != null ? Math.round(current.wind_speed_10m) : (current.windspeed ?? d0.wind_max ?? 11);
    const curHumidity = current.relative_humidity_2m != null ? Math.round(current.relative_humidity_2m) : 75;
    const curApparent = current.apparent_temperature != null ? Math.round(current.apparent_temperature) : curTemp;
    const curPrecip = current.precipitation ?? 0;
    const curProb = hours[0]?.precip_prob ?? (curPrecip > 0 ? 70 : 10);
    const isDay = current.is_day != null ? current.is_day : 1;

    // Real Current Condition (reflecting actual current weather right now, not 24h sum)
    let curCondition = WEATHER_CODES[curCode] || (curCode === 0 ? (isDay ? "☀️ निरभ्र" : "🌙 निरभ्र") : "☁️ ढगाळ");
    if (curPrecip >= 1.5) {
      curCondition = "🌧️ पाऊस";
    } else if (curPrecip > 0) {
      curCondition = "🌦️ हलका शिडकावा";
    }

    const result = {
      city: city.name,
      region: "Maharashtra",
      current_temp: curTemp,
      current_condition: curCondition,
      weathercode: curCode,
      high: d0.max_temp ?? null,
      low: d0.min_temp ?? null,
      precip_today_mm: curPrecip,
      precip_prob_today: curProb,
      wind_kmh: curWind,
      humidity: curHumidity,
      apparent_temp: curApparent,
      is_day: isDay,
      hours,
      days,
      fetched_at: new Date().toISOString(),
      cache_hit: false,
    };

    weatherCache.set(cacheKey, result);
    return result;
  } catch (err) {
    return { city: city.name, region: "Maharashtra", days: [], error: "Weather data temporarily unavailable", cache_hit: false };
  }
}

function buildWeatherResponse(query, weatherData, loc = {}, language = detectLanguage(query)) {
  return require("./lib/localized_responses").localizedWeather(query, weatherData, loc, language);
}

// ─── SCHEME KNOWLEDGE MAP & FAST PATH ───────────────────────────────
const SCHEME_KNOWLEDGE_MAP = {
  namo_shetkari: {
    keywords: ["नमो शेतकरी", "महासन्मान", "namo shetkari", "namo yojana"],
    title: "🏛️ नमो शेतकरी महासन्मान निधी योजना (Namo Shetkari Yojana)",
    direct_answer: "नमो शेतकरी महासन्मान निधी योजनेअंतर्गत महाराष्ट्रातील पात्र शेतकऱ्यांना वर्षाला ₹६,००० (दर ४ महिन्यांनी ₹२,००० चा हप्ता) थेट बँक खात्यात (DBT) जमा केले जातात. पीएम किसान (PM-Kisan) योजनेच्या ₹६,००० सोबत मिळून शेतकऱ्यांना वर्षाला एकूण ₹१२,००० चा थेट आर्थिक लाभ मिळतो.",
    sections: [{ title: "📋 अर्ज करण्याची पद्धत (Application Steps)", content: "१. महाडीबीटी पोर्टल (mahadbt.maharashtra.gov.in) किंवा PM-Kisan अधिकृत वेबसाईट वर जा.\n२. आधार कार्ड व मोबाइल नंबर ई-केवायसी (e-KYC) द्वारे पडताळणी करा.\n३. बँक खात्याशी आधार सीडिंग (Aadhaar Seeding / NPCI Mapping) पूर्ण असावे.\n४. ७/१२ (7/12) व ८-अ दाखला भूलेख नोंदीशी जोडलेला असावा.", color: "green", icon: "📝" }, { title: "💡 आवश्यक पात्रता व कागदपत्रे", content: "• महाराष्ट्रातील जमीनधारक शेतकरी कुटुंब\n• आधार कार्ड, बँक पासबुक, ७/१२ उतारा, आधार लिंक मोबाइल नंबर\n• बँक खाते DBT सक्रिय असणे आवश्यक आहे.", color: "blue", icon: "📄" }],
    reference: "महाराष्ट्र शासन कृषी विभाग • महाडीबीटी योजना पोर्टल",
    raw_clean: "नमो शेतकरी महासन्मान निधी योजनेअंतर्गत वर्षाला ₹६,००० (₹२,००० × ३ हप्ते) मिळतात. PM-Kisan सह एकूण ₹१२,००० मिळतात. अर्ज करण्यासाठी महाडीबीटी पोर्टल वर e-KYC व आधार सीडिंग पूर्ण असणे आवश्यक आहे."
  },
  pm_kisan: {
    keywords: ["पीएम किसान", "pm kisan", "प्रधान मंत्री किसान"],
    title: "🏛️ पी. एम. किसान सन्मान निधी (PM Kisan Samman Nidhi)",
    direct_answer: "पीएम किसान योजनेअंतर्गत पात्र शेतकरी कुटुंबांना वर्षाला ₹६,००० तीन समान हप्त्यांमध्ये (प्रत्येकी ₹२,०००) थेट बँक खात्यात दिले जातात.",
    sections: [{ title: "📝 ई-केवायसी व नोंदणी", content: "१. pmkisan.gov.in वेबसाईट किंवा CSC सेंटरवर जा.\n२. e-KYC पर्याय निवडून आधार OTP द्वारे पडताळणी करा.\n३. जमिनीची नोंद (Land Seeding) 'Yes' असावी.", color: "green", icon: "✅" }],
    reference: "कृषी आणि शेतकरी कल्याण मंत्रालय, भारत सरकार",
    raw_clean: "पीएम किसान योजनेअंतर्गत वर्षाला ₹६,००० मिळतात. pmkisan.gov.in वर e-KYC व Land Seeding पूर्ण करा."
  },
  mahadbt_agri: {
    keywords: ["महाडीबीटी", "mahadbt", "ट्रॅक्टर अनुदान", "तुषार", "ठिबक अनुदान", "ड्रिप अनुदान"],
    title: "🏛️ महाडीबीटी कृषी यांत्रिकीकरण व सिंचन अनुदान योजना",
    direct_answer: "महाडीबीटी कृषी योजनेअंतर्गत ट्रॅक्टर, अवजारे, ठिबक व तुषार सिंचन संचासाठी ५०% ते ८०% पर्यंत शासकीय अनुदान दिले जाते.",
    sections: [{ title: "📝 अर्ज प्रक्रिया", content: "१. mahadbt.maharashtra.gov.in पोर्टलवर 'शेतकरी योजना' निवडा.\n२. वैयक्तिक माहिती भरून योजना घटक (सिंचन/अवजारे) निवडा.\n३. लॉटरीद्वारे निवड झाल्यावर पूर्वसंमतीपत्र मिळून खरेदी प्रक्रिया करा.", color: "amber", icon: "⚙️" }],
    reference: "महाडीबीटी कृषी योजना पोर्टल • महाराष्ट्र शासन",
    raw_clean: "महाडीबीटी वर ट्रॅक्टर, ठिबक व अवजारांवर ५०% ते ८०% अनुदान मिळण्यासाठी mahadbt.maharashtra.gov.in वर अर्ज करा."
  },
  fasal_bima: {
    keywords: ["पीक विमा", "pik bima", "fasal bima", "crop insurance"],
    title: "🏛️ सर्वसमावेशक पीक विमा योजना (१ रुपयात पीक विमा)",
    direct_answer: "महाराष्ट्रात शेतकऱ्यांसाठी अवघ्या ₹१ रुपयात पीक विमा उपलब्ध आहे. नैसर्गिक आपत्ती किंवा हवामान बदलामुळे पिकांचे नुकसान झाल्यास नुकसान भरपाई दिली जाते.",
    sections: [{ title: "📝 पीक विमा भरण्याची पद्धत", content: "१. सीएससी (CSC) केंद्र किंवा pmfby.gov.in पोर्टलवर जा.\n२. ७/१२ उतारा व पीक पाहणी नोंद निवडून ₹१ शुल्क भरा.\n३. नुकसान झाल्यास ७२ तासांच्या आत विमा कंपनीकडे क्लेम नोंदवा.", color: "blue", icon: "🛡️" }],
    reference: "प्रधानमंत्री पीक विमा योजना (PMFBY) • महाराष्ट्र कृषी विभाग",
    raw_clean: "महाराष्ट्रात ₹१ रुपयात पीक विमा भरता येतो. pmfby.gov.in किंवा CSC केंद्रावर अर्ज करा. नुकसान झाल्यास ७२ तासांत कळवा."
  }
};

function getSchemeFastPath(query) {
  const q = query.toLowerCase().trim().replace(/[-_]+/g, " ").replace(/\s+/g, " ");
  // Static curated figures can go stale: every scheme card carries an explicit
  // verify-current-amounts pointer. Sections are rebuilt per call — the shared
  // SCHEME_KNOWLEDGE_MAP entries are never mutated.
  const freshnessNote = { title: "🔄 अद्ययावत माहिती तपासा", content: "रक्कम, हप्ते व पात्रता वेळोवेळी बदलू शकतात — अर्जापूर्वी mahadbt.maharashtra.gov.in / pmkisan.gov.in वर चालू माहिती तपासा.", color: "amber", icon: "🔗" };
  const withFreshness = (resp) => ({
    ...resp,
    premium: {
      ...resp.premium,
      sections: [...(resp.premium?.sections || []), freshnessNote],
    },
  });
  for (const [id, data] of Object.entries(SCHEME_KNOWLEDGE_MAP)) {
    if (data.keywords.some(k => q.includes(k))) {
      return withFreshness({
        answer: data.raw_clean, answer_clean: data.raw_clean,
        premium: {
          title: data.title, direct_answer: data.direct_answer, type: "scheme", sections: data.sections, reference: data.reference, raw_clean: data.raw_clean,
          meta: fastPathMeta({ intent: "scheme", confidence: 0.98, latency_ms: 12, mode: "scheme_fast_path", tokens: 80, extra: { scheme_id: id } }),
        },
        latency_ms: 12, device: "node-cache", mode: "scheme_fast_path", gen_tokens: 80, think: `Fast-path scheme knowledge (no neural): ${data.title}`,
      });
    }
  }
  return withFreshness({
    answer: "महाराष्ट्रातील कृषी योजनांसाठी mahadbt.maharashtra.gov.in किंवा pmkisan.gov.in वर ऑनलाइन अर्ज करा.",
    answer_clean: "महाराष्ट्रातील कृषी योजनांसाठी mahadbt.maharashtra.gov.in किंवा pmkisan.gov.in वर ऑनलाइन अर्ज करा.",
    premium: {
      title: "🏛️ महाराष्ट्र शासन शासकीय कृषी योजना मार्गदर्शक",
      direct_answer: "महाराष्ट्रातील विविध कृषी योजना (उदा. नमो शेतकरी महासन्मान, पीएम किसान, ट्रॅक्टर/सिंचन अनुदान, १ रुपयात पीक विमा) साठी महाडीबीटी (mahadbt.maharashtra.gov.in) किंवा पीएम किसान (pmkisan.gov.in) पोर्टलवर ऑनलाइन अर्ज करता येतो.",
      type: "scheme",
      sections: [{ title: "📋 प्रमुख योजना व अर्ज पोर्टल", content: "१. नमो शेतकरी योजना: ₹६,०००/वर्ष (दर ४ महिन्यांनी ₹२,००० हप्ता)\n२. महाडीबीटी सिंचन/ट्रॅक्टर: ५०%-८०% अनुदान\n३. पीक विमा: १ रुपयात पीक विमा हप्ता", color: "green", icon: "💡" }],
      reference: "महाराष्ट्र शासन कृषी विभाग • महाडीबीटी योजना", raw_clean: "महाराष्ट्रातील कृषी योजनांसाठी mahadbt.maharashtra.gov.in किंवा pmkisan.gov.in वर ऑनलाइन अर्ज करा.",
      meta: fastPathMeta({ intent: "scheme", confidence: 0.9, latency_ms: 15, mode: "scheme_fast_path", tokens: 70, extra: { scheme_id: "general" } }),
    },
    latency_ms: 15, device: "node-cache", mode: "scheme_fast_path", gen_tokens: 70, think: "Fast-path scheme general guidance (no neural)",
  });
}

function hashIp(ip) { return crypto.createHash("sha256").update(ip || "unknown").digest("hex"); }

// ─── MAIN CHAT ENDPOINT ────────────────────────────────────────────
app.post("/api/chat", verifyAppCheck, verifyFirebaseAuth, hybridRateLimiter, async (req, res) => {
  const requestId = req.requestId;
  const uid = extractUid(req);

  try {
    const isAdmin = isAdminUser(req);
    let freeTierState = { usage: uidDailyUsage.get(uid) || 0, backend: "cache" };

    const validation = validateAndSanitize(req.body?.query);
    if (!validation.valid) {
      if (validation.injection_attempt) {
        structuredLog("warn", "Prompt injection attempt blocked", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 400, blocked_pattern: validation.blocked_pattern });
        req._safetyViolations = [{
          code: "INJECTION_BLOCKED",
          severity: "CRITICAL",
          message: `Blocked pattern: ${validation.blocked_pattern || "prompt injection"}`,
          flagged_token: validation.blocked_pattern,
        }];
        req._grounded = false;
        req._grounding = { numerals_supported: false, sources_retrieved: false, status: "blocked" };
        req._traceEvents = [
          { node: "client_ingress", duration_ms: 1, status: "ok" },
          { node: "safety_firewall", duration_ms: 2, status: "blocked", error: "prompt_injection" },
        ];
      }
      req._lastError = validation.injection_attempt
        ? `blocked: ${validation.blocked_pattern || "injection attempt"}`
        : validation.error;
      return res.status(400).json({ error: validation.error });
    }
    let query = validation.query;
    const preferred = req.body?.language;
    if (preferred != null && !["mr", "hi", "en", "auto"].includes(preferred)) {
      req._lastError = `unsupported language: ${preferred}`;
      return res.status(400).json({ error: "Supported languages: mr, hi, en, auto" });
    }
    const responseLanguage = detectLanguage(query, preferred);
    req.body.language = responseLanguage;
    const needsGraph = requiresGrounding(query, req.body);
    const history = normalizeHistory(req.body?.history);
    // ── Server-verified vision: never trust client booleans (Issue 4) ──
    const validatedImage = getValidatedVisionImage(req);
    // If client sent image_base64 but it fails validation, fail closed with localized error
    if (req.body?.image_base64 && !validatedImage.valid) {
      const lang = req.body?.language || detectLanguage(query);
      const msg = validatedImage.error || (lang === "hi" ? "फोटो अपलोड मान्य नहीं। कृपया 15MB से कम JPEG/PNG/WebP फोटो पुनः भेजें।" : lang === "en" ? "Image upload invalid. Please retry with a JPEG/PNG/WebP under 15 MB." : "फोटो अपलोड अवैध आहे. कृपया 15 MB पेक्षा कमी JPEG/PNG/WebP फोटो पुन्हा पाठवा.");
      req._lastError = validatedImage.error || "invalid image upload";
      return res.status(400).json({ error: msg, message: msg, kind: "validation" });
    }
    const hasPhoto = validatedImage.valid;
    const hasPhotoVerified = validatedImage.valid;
    const imageHash = validatedImage.valid ? validatedImage.hash : null;
    // Multi-turn crop context: if follow-up without crop, enrich with last crop from history
    const safeResume = req.body?.resume != null ? sanitizeOptionalField(req.body.resume, 8000) : null;
    if (req.body?.resume && safeResume === null) {
      return res.status(400).json({ error: "Invalid or unsafe resume field" });
    }
    const enrichedQuery = enrichQueryWithCropContext(query, history);
    if (enrichedQuery !== query && !safeResume) {
      structuredLog("info", "Crop context enriched from history", { requestId, original: scrubTraceText(query.slice(0, 80)), enriched: scrubTraceText(enrichedQuery.slice(0, 80)), lastCrop: extractCropId(history.map(h=>h.content).join(" ")) });
      query = enrichedQuery;
    }

    const cacheKey = chatCacheKey(query, history, {
      language: req.body?.language,
      city: req.body?.city,
      profile_city: req.body?.profile_city,
      lat: req.body?.lat,
      lon: req.body?.lon,
      enable_web: req.body?.enable_web,
      use_local_llm: req.body?.use_local_llm,
      force_neural: req.body?.force_neural,
      has_photo: hasPhoto ? "1" : "0",
      has_photo_verified: hasPhotoVerified ? "1" : "0",
      image_hash: imageHash || "none",
      uid_hash: uid ? hashUid(uid) : "anon",
      crop_id: req.body?.crop_id || req.body?.cropId,
      crop_stage: req.body?.crop_stage || req.body?.cropStage,
      target_pest: req.body?.target_pest || req.body?.targetPest,
    });
    const cached = !needsGraph && (!req.body?.session_id || hasPhotoVerified) ? queryCache.get(cacheKey) : null;
    if (cached) {
      req._isCached = true;
      req._detectedIntent = cached.premium?.meta?.intent || cached.mode;
      req._selectedModel = cached.premium?.meta?.model_name || cached.mode || "fast-path";
      req._detectedCrop = cached.context?.crop || extractCropId(query);
      req._finalAnswer = cached.summary?.answer || cached.answer || cached.direct_answer || cached.premium?.direct_answer;
      req._grounded = true;
      req._grounding = { numerals_supported: true, sources_retrieved: true, status: "grounded" };
      req._safetyViolations = [];
      req._tokensIn = Math.max(1, Math.round((query.length || 0) / 4));
      req._tokensOut = cached.premium?.meta?.tokens || 50;
      req._costUsd = 0.0;
      req._traceEvents = [
        { node: "client_ingress", duration_ms: 1, status: "ok" },
        { node: "edge_cache", duration_ms: 4, status: "hit" },
        { node: "response_assembly", duration_ms: 3, status: "ok" },
      ];
      res.setHeader("X-Cache-Hit", "1");
      structuredLog("info", "Cache hit", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 200, intent: cached.mode, cache: true, history_turns: history.length, latency_ms: 8, model: cached.premium?.meta?.model_name || cached.mode || "fast-path", tokens: cached.premium?.meta?.tokens || 0 });
      const refined = refineChatResponse(cached, {
        query,
        requestId,
        language: req.body?.language || detectLanguage(query),
        intent: cached.premium?.meta?.intent,
        cached: true,
      });
      return res.json({ ...refined, meta: { ...cached.premium?.meta, cache_hit: true }, free_tier: freeTierSnapshotFromState(uid, isAdmin, freeTierState) });
    }

    let { intent, confidence } = classifyIntent(query);

    const respondOk = (response, logEvent, extraLog = {}) => {
      req._detectedIntent = intent || extraLog.intent || response?.premium?.meta?.intent;
      req._selectedModel = extraLog.model || response?.premium?.meta?.model_name || response?.mode;
      req._detectedCrop = response?.context?.crop || extraLog.diagnosed_crop || extractCropId(query);

      const stateObj = response?.state || response?.graph_state || req._state || {};
      const answerText = response?.summary?.answer || response?.answer || response?.direct_answer || response?.premium?.direct_answer || response?.raw_clean || stateObj.final_answer || "";
      req._finalAnswer = response?.final_answer || stateObj.final_answer || answerText;

      const stateGrounding = response?.grounding || response?.extra?.grounding || response?.extra_metadata?.grounding || stateObj.grounding || stateObj.extra_metadata?.grounding;
      req._grounding = stateGrounding || {
        numerals_supported: typeof response?.grounded === "boolean" ? response.grounded : (typeof stateObj.grounded === "boolean" ? stateObj.grounded : true),
        sources_retrieved: Boolean((response?.sources && response.sources.length) || (response?.citations && response.citations.length)),
        status: (response?.grounded === false || stateObj.grounded === false) ? "unverified" : "grounded",
      };
      req._grounded = typeof response?.grounded === "boolean" ? response.grounded : (typeof stateObj.grounded === "boolean" ? stateObj.grounded : (req._grounding.status === "grounded"));

      const stateSafety = response?.safety_violations || response?.extra?.safety_violations || response?.extra_metadata?.safety_violations || stateObj.safety_violations;
      req._safetyViolations = stateSafety || (response?.blocked_chemical ? [{
        code: "CHEMICAL_UNGROUNDED",
        severity: "HIGH",
        chemical: response.blocked_chemical,
        description: `Blocked ungrounded chemical: ${response.blocked_chemical}`,
      }] : []);

      const stateTraces = response?.trace_events || response?.extra?.trace_events || response?.extra_metadata?.trace_events || stateObj.trace_events;
      req._traceEvents = (stateTraces && stateTraces.length > 0) ? stateTraces : [
        { node: "client_ingress", duration_ms: 1, status: "ok" },
        { node: extraLog.path || logEvent || "router_fast_path", duration_ms: extraLog.latency_ms || Math.max(1, Date.now() - req.startTime - 2), status: "ok" },
        { node: "response_assembly", duration_ms: 1, status: "ok" },
      ];

      const tokIn = response?.tokens_in ?? response?.tokensIn ?? response?.extra?.tokens_in ?? stateObj.tokens_in ?? Math.max(1, Math.round((query.length || 0) / 4));
      const tokOut = response?.tokens_out ?? response?.tokensOut ?? response?.extra?.tokens_out ?? stateObj.tokens_out ?? response?.premium?.meta?.tokens ?? extraLog.tokens ?? Math.max(1, Math.round(answerText.length / 4));
      req._tokensIn = tokIn;
      req._tokensOut = tokOut;
      req._costUsd = typeof response?.cost_usd === "number" ? response.cost_usd
        : typeof response?.costUsd === "number" ? response.costUsd
        : typeof response?.extra?.cost_usd === "number" ? response.extra.cost_usd
        : typeof stateObj.cost_usd === "number" ? stateObj.cost_usd
        : (req._isCached ? 0 : Number(((tokIn * 0.00000015) + (tokOut * 0.0000006)).toFixed(6)));

      req._evidenceClass = response?.evidence_class || (response?.sources?.length || response?.citations?.length ? "verified_catalog" : "heuristic");
      req._citationsCount = response?.citations?.length || response?.sources?.length || 0;
      req._actionsCount = response?.modules?.length || response?.actions?.length || 0;
      req._neuralUsed = Boolean(response?.neural_used || response?.trace?.neural || extraLog.path === "python_infer");

      structuredLog("info", logEvent, { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 200, history_turns: history.length, ...extraLog });
      const refined = refineChatResponse(response, {
        query,
        requestId,
        language: req.body?.language || detectLanguage(query),
        intent,
      });
      return res.json({ ...refined, free_tier: freeTierSnapshotFromState(uid, isAdmin, freeTierState) });
    };

    const forceInfer = Boolean(req.body?.force_infer) && isAdminUser(req);
    const preferNeural = Boolean(
      forceInfer ||
      ((NEURAL_DEFAULT || req.body?.force_neural === true) && req.body?.use_local_llm !== false && PYTHON_INFER_URL)
    );
    // hasPhoto/hasPhotoVerified/imageHash already derived from validatedImage above (server-verified)

    // ─── AI VISION: validated image only. Text pest/disease queries stay on the regular skill/agri route.
    if (shouldUseVisionRoute({ image_valid: validatedImage.valid, validatedImage })) {
      // Strip EXIF/GPS metadata before scanning or forwarding to vision providers
      const sanitizedBuf = stripExifMetadata(validatedImage.buffer, validatedImage.mime);
      const sanitizedDataUri = `data:${validatedImage.mime};base64,${sanitizedBuf.toString("base64")}`;
      const sanitizedHash = crypto.createHash("sha256").update(sanitizedBuf).digest("hex").slice(0, 32);
      const visionResult = await analyzeCropVisionAuto(sanitizedDataUri, query, {
        language: req.body?.language || detectLanguage(query),
        cropId: req.body?.crop_id || req.body?.cropId || null,
        history,
        hash: sanitizedHash,
        requestId,
      });
      if (visionResult) {
        req._neuralUsed = Boolean(visionResult.is_neural_cv);
        // Vision results are per-image; cache key already includes imageHash+uid so safe
        queryCache.set(cacheKey, visionResult);
        return respondOk(visionResult, "AI Vision Crop Disease Diagnosis", {
          latency_ms: Date.now() - req.startTime,
          model: visionResult.premium?.meta?.model_name || "KrushiVision-SpectralCV-v2",
          diagnosed_crop: visionResult.crop_id,
          diagnosed_disease: visionResult.disease_id,
          confidence: visionResult.confidence_score,
          severity_pct: visionResult.severity_percentage,
          photo_quality: visionResult.photo_quality,
          route_taken: visionResult.route_taken,
          tokens: 220,
          image_hash: sanitizedHash,
        });
      }
    }

    if (!needsGraph && intent === "identity") {
      const response = buildIdentityResponse({
        query,
        language: req.body?.language,
        fastPathMeta,
      });
      queryCache.set(cacheKey, response);
      return respondOk(response, "Identity fast-path", {
        latency_ms: 5,
        model: "fast-path",
        language: response.premium?.meta?.extra?.language || "mr",
        tokens: 60,
      });
    }
    if (!needsGraph && intent === "greeting") {
      const response = buildGreetingResponse({
        query,
        language: req.body?.language,
        fastPathMeta,
      });
      queryCache.set(cacheKey, response);
      return respondOk(response, "Greeting fast-path", {
        latency_ms: 10,
        model: "fast-path",
        language: response.premium?.meta?.extra?.language || "mr",
        tokens: 40,
      });
    }
    if (intent === "weather_weekly" && !needsGraph) {
      const city = extractCity(query, req.body || {});
      const weatherData = await fetchWeather(city);
      weatherData.city = city.name; weatherData.source = city.source; weatherData.askCity = city.askCity;
      const response = buildWeatherResponse(query, weatherData, city, responseLanguage);
      if (!city.askCity) queryCache.set(cacheKey, response);
      return respondOk(response, "Weather fast-path", { city: city.name, location_source: city.source, cache_hit: weatherData.cache_hit, latency_ms: Date.now() - req.startTime, model: "open-meteo", tokens: 150 });
    }
    if (intent === "scheme" && !preferNeural && !needsGraph && responseLanguage === "mr") {
      const response = getSchemeFastPath(query);
      queryCache.set(cacheKey, response);
      return respondOk(response, "Scheme fast-path", { latency_ms: response.latency_ms, model: "fast-path", tokens: 120 });
    }
    if (intent === "market_price" && !needsGraph) {
      let sourceMode = "guidance_only"; let records = null;
      const locHint = sanitizeOptionalField(req.body?.location, 80);
      const live = await fetchMarketFromFarmer(query, locHint);
      if (live && live.records && live.records.length) { records = live.records; sourceMode = live.sourceMode || "live"; }
      const response = buildMarketResponse({ query, records, sourceMode, fastPathMeta, cityHint: locHint || "महाराष्ट्र", language: responseLanguage });
      queryCache.set(cacheKey, response);
      return respondOk(response, "Market fast-path", { latency_ms: response.latency_ms, model: "fast-path", source_mode: sourceMode, tokens: 90 });
    }

    const skillOpts = {
      hasPhoto,
      hasPhotoVerified,
      imageBase64: validatedImage.valid ? req.body?.image_base64 : null,
      imageHash,
      cropId: sanitizeOptionalField(req.body?.crop_id || req.body?.cropId, 80),
      targetPest: sanitizeOptionalField(req.body?.target_pest || req.body?.targetPest, 120),
      cropStage: sanitizeOptionalField(req.body?.crop_stage || req.body?.cropStage, 80),
      location: sanitizeOptionalField(req.body?.location, 120),
      language: req.body?.language || detectLanguage(query),
      hasHistory: Boolean(history && history.length > 0),
    };

    if (!preferNeural && !needsGraph) {
      const skill = skillChatPayload(query, skillOpts);
      if (skill) {
        // Don't cache chemically gated disease cards without verified photo globally — cache key already includes imageHash+uid
        queryCache.set(cacheKey, skill);
        return respondOk(skill, "Phase F skill anchor", { latency_ms: skill.latency_ms || 12, model: "edge-agri-card", path: "phase_f_skill_anchor", tokens: 80 });
      }
    }

    // Light-only paths never reach the quota gate: an explicit
    // use_local_llm=false request served from edge cards, and non-agri
    // chit-chat answered by the edge fallback, consume no heavy compute.
    // (Previously these returns sat below the reserve and were charged.)
    // needsGraph requests always continue to the graph path: a research
    // query must never be answered from a static edge card.
    const isAgriIntent = ["agri_advisory", "scheme", "market_price"].includes(intent);
    if ((req.body?.use_local_llm === false || (!preferNeural && !isAgriIntent)) && !needsGraph) {
      const skillFallback = skillChatPayload(query, skillOpts);
      if (skillFallback) {
        queryCache.set(cacheKey, skillFallback);
        return respondOk(skillFallback, "Skill fallback (neural disabled)", {
          latency_ms: 12,
          model: "edge-agri-card",
          path: "neural_disabled_skill",
        });
      }

      // Bilingual fallback for actual non-agri chit-chat
      return respondOk(require("./lib/localized_responses").unavailableResponse(responseLanguage, "edge-safe-fallback"), "Edge safe fallback");
    }

    // Charge AI free-tier quota ONLY for heavy paths (farmer proxy and neural GPU infer)
    if (!isAdmin) {
      const gate = await reserveFreeTierSlot(uid);
      freeTierState = gate;
      if (!gate.allowed) {
        structuredLog("warn", "Free tier limit exceeded", { requestId, uid, usage: gate.usage, limit: gate.limit, backend: gate.backend, endpoint: "/api/chat", status_code: 429 });
        const now = new Date();
        const tomorrow = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1));
        const retryAfterSeconds = Math.max(60, Math.ceil((tomorrow - now) / 1000));
        res.setHeader("Retry-After", String(retryAfterSeconds));
        req._lastError = `free-tier limit exceeded (${gate.usage}/${gate.limit})`;
        return res.status(429).json({ error: "Daily free-tier limit exceeded", message: gate.message, usage: gate.usage, limit: gate.limit, retry_after_seconds: retryAfterSeconds });
      }
    }

    const startProxy = Date.now();
    if ((needsGraph || shouldProxyToFarmer(intent, { farmerUrl: FARMER_API_URL, enabled: FARMER_PROXY_ENABLED })) && FARMER_PROXY_ENABLED && (!forceInfer || needsGraph)) {
      try {
        const farmerResult = await proxyFarmerQuery({ query, history, requestId, language: responseLanguage, uid,
          session_id: req.body?.session_id, resume: safeResume || undefined,
          enable_web: req.body?.enable_web, use_local_llm: req.body?.use_local_llm });
        if (needsGraph && !["COMPLETED", "DEGRADED", "INTERRUPTED", "ERROR"].includes(farmerResult.outcome)) {
          throw new Error("Configured farmer endpoint did not execute LangGraph");
        }
        const userScopedCacheKey = chatCacheKey(query, history, {
          language: req.body?.language,
          city: req.body?.city,
          profile_city: req.body?.profile_city,
          lat: req.body?.lat,
          lon: req.body?.lon,
          enable_web: req.body?.enable_web,
          use_local_llm: req.body?.use_local_llm,
          force_neural: req.body?.force_neural,
          has_photo: hasPhoto ? "1" : "0",
          has_photo_verified: hasPhotoVerified ? "1" : "0",
          image_hash: imageHash || "none",
          crop_id: req.body?.crop_id || req.body?.cropId,
          crop_stage: req.body?.crop_stage || req.body?.cropStage,
          target_pest: req.body?.target_pest || req.body?.targetPest,
          uid_hash: hashUid(uid),
        });
        if (!needsGraph && !req.body?.session_id && farmerResult.outcome === "COMPLETED") queryCache.set(userScopedCacheKey, farmerResult);
        structuredLog("info", "Farmer multi-agent proxy", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 200, intent, confidence, history_turns: history.length, latency_ms: Date.now() - req.startTime, proxy_ms: Date.now() - startProxy, model: farmerResult.premium?.meta?.model_variant || "farmer", path: "farmer_api_query", langfuse_trace_id: farmerResult.trace_id || undefined });
        return respondOk(farmerResult, "Farmer multi-agent response", { path: "farmer_api_query" });
      } catch (farmerErr) {
        structuredLog("warn", "Farmer proxy failed — falling back to /infer", { requestId, uid, error: farmerErr.message, status: farmerErr.status });
      }
    }

    if (needsGraph) {
      const answer = { en: "Search or conversation continuation is currently unavailable. Please try again.",
        hi: "खोज या बातचीत जारी रखने की सेवा अभी उपलब्ध नहीं है। कृपया फिर प्रयास करें।",
        mr: "शोध किंवा संभाषण पुढे सुरू करण्याची सेवा सध्या उपलब्ध नाही. कृपया पुन्हा प्रयत्न करा." }[responseLanguage];
      return respondOk({ answer, status: "unavailable", grounded: false, outcome: "ERROR",
        error_code: "GRAPH_UNAVAILABLE", mode: "graph_unavailable", neural_used: false }, "Graph unavailable");
    }

    // 9. SLOW-PATH: Proxy to Python inference
    // Cost-saving guard: If NEURAL_DEFAULT is OFF, we ONLY wake up the Python
    // model for CONFIRMED agricultural intents. Random chit-chat is blocked.
    // (Light-only skill/edge returns live above the quota gate.)
    const maxTokens = maxTokensForIntent(intent);
    const queryForInfer = buildQueryWithHistory(query, history);
    try {
      // Wrapped in Circuit Breaker to prevent thread exhaustion if Python hangs
      const result = await inferBreaker.exec(async () => {
        const isWeatherLike = WEATHER_EXPLICIT_RE.test(query);
        const forceNeural = (req.body?.force_neural === true || NEURAL_DEFAULT) && !isWeatherLike;
        // F11: the slim service accepts a boolean force_neural (its router has
        // real false semantics) and requires the requested language explicitly.
        const inferLang = req.body?.language || detectLanguage(query);
        const inferHeaders = await getInferAuthHeaders(PYTHON_INFER_URL, INTERNAL_KEY, {
          "X-Request-ID": requestId,
        });
        const inferRes = await fetch(`${PYTHON_INFER_URL}/infer`, {
          method: "POST",
          headers: inferHeaders,
          body: JSON.stringify({ query: queryForInfer, history, max_tokens: maxTokens, force_neural: forceNeural, language: inferLang, gateway_request_id: requestId }),
          signal: AbortSignal.timeout(55000),
        });

        if (inferRes.status === 429) {
          structuredLog("warn", "Python service busy (429)", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 429 });
          const err = new Error("Service busy"); err.status = 429; throw err;
        }
        if (!inferRes.ok) throw new Error(`Python infer returned ${inferRes.status}`);
        return inferRes.json();
      });

      let finalResult = result;
      const ansText = extractAnswerText(finalResult);
      const queryLang = responseLanguage;
      if (isDegenerateNeuralAnswer(ansText, queryLang)) {
        structuredLog("warn", "Degenerate neural rejected — skill fallback", { requestId, uid, ans_snip: ansText.slice(0, 80) });
        const skillFb = skillChatPayload(query, skillOpts);
        if (skillFb) { queryCache.set(cacheKey, skillFb); return respondOk(skillFb, "Skill fallback after bad neural", { latency_ms: Date.now() - req.startTime, model: "edge-agri-card", path: "neural_quality_gate_fail" }); }
        finalResult = require("./lib/localized_responses").unavailableResponse(responseLanguage, "neural_quality_rejected");
      } else {
        finalResult = sanitizeNeuralPayload(finalResult, query, { language: responseLanguage });
      }

      finalResult.gateway_version = GATEWAY_VERSION;
      queryCache.set(cacheKey, finalResult);

      structuredLog("info", "Inference proxy", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 200, intent, confidence, history_turns: history.length, max_tokens: maxTokens, latency_ms: Date.now() - req.startTime, proxy_ms: Date.now() - startProxy, model: finalResult.premium?.meta?.model_name || finalResult.mode || "neural", tokens: finalResult.premium?.meta?.tokens || 0, gateway_version: GATEWAY_VERSION, langfuse_trace_id: finalResult.trace_id || undefined });
      return respondOk(finalResult, "Inference response refined", { path: "python_infer" });

    } catch (proxyErr) {
      if (proxyErr.code === "CIRCUIT_OPEN") {
        structuredLog("warn", "Circuit Breaker Open: Serving skill fallback immediately", { requestId });
      }
      if (proxyErr.name === "TimeoutError" || proxyErr.name === "AbortError") {
        structuredLog("error", "Python inference timeout (55s)", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 504 });
        return res.status(504).json({ error: "Gateway Timeout", message: "AI प्रतिसाद वेळ संपला. कृपया पुन्हा प्रयत्न करा." });
      }
      if (proxyErr.status === 429) return res.status(429).json({ error: "Service temporarily busy", message: "AI मॉडेल सध्या व्यस्त आहे. कृपया 30 सेकंदांनी पुन्हा प्रयत्न करा.", retry_after_seconds: 30 });

      const skillDown = skillChatPayload(query, skillOpts);
      if (skillDown) return respondOk(skillDown, "Skill fallback (infer error)", { latency_ms: Date.now() - req.startTime, model: "edge-agri-card", path: "infer_error_skill", error: proxyErr.message });
      throw proxyErr;
    }
  } catch (err) {
    structuredLog("error", "Chat endpoint error", { requestId, uid, hashed_ip: hashIp(req.ip), endpoint: "/api/chat", status_code: 500, error: err.message, stack: NODE_ENV !== "production" ? err.stack : undefined, latency_ms: Date.now() - req.startTime });
    return res.status(500).json({ error: "Internal Server Error", message: "अंतर्गत त्रुटी. कृपया पुन्हा प्रयत्न करा." });
  }
});

// ─── VISION UPLOAD ENDPOINT (prod-ready, server-verified) ───────────
app.post("/api/vision/upload", verifyAppCheck, verifyFirebaseAuth, hybridRateLimiter, async (req, res) => {
  const requestId = req.requestId;
  const uid = extractUid(req);
  try {
    const validated = getValidatedVisionImage(req);
    if (!validated.valid) {
      const lang = req.body?.language || "mr";
      const msg = validated.error || (lang === "hi" ? "अमान्य फोटो। JPEG/PNG/WebP 15MB से कम भेजें।" : lang === "en" ? "Invalid image. Send JPEG/PNG/WebP under 15 MB." : "अवैध फोटो. 15 MB पेक्षा कमी JPEG/PNG/WebP पाठवा.");
      return res.status(400).json({ error: msg, message: msg });
    }
    // Parse dimensions from header (PNG IHDR, JPEG SOF, WebP VP8) for audit
    let width = null, height = null;
    try {
      const b = validated.buffer;
      if (validated.isPng && b.length >= 24) {
        width = b.readUInt32BE(16);
        height = b.readUInt32BE(20);
      } else if (validated.isWebp && b.length >= 30) {
        // VP8 keyframe width/height are at bytes 26-29 little-endian (minus 1)
        // Simplified: not critical for heuristic; leave null if not VP8L
      }
    } catch {}

    // Strip EXIF/GPS metadata to protect farmer geolocation privacy before storage
    const sanitizedBuffer = stripExifMetadata(validated.buffer, validated.mime);

    // Real CV feature extraction for audit + downstream advisory (graceful)
    let visionFeatures = null;
    try {
      const vf = require("./lib/vision_features");
      visionFeatures = await vf.getVisionFeatures(sanitizedBuffer.toString("base64"), { hash: validated.hash });
    } catch (e) {
      structuredLog("warn", "Vision feature extraction skipped", { requestId, error: e.message });
    }
    const storagePath = `vision/${uid}/${validated.hash}.webp`;
    let imageUrl = null;
    let stored = false;
    // Best-effort Firebase Storage write (prod) + Firestore audit
    try {
      const bucket = admin.storage().bucket();
      if (bucket) {
        const file = bucket.file(storagePath);
        await file.save(sanitizedBuffer, { metadata: { contentType: validated.mime, metadata: { uid, hash: validated.hash, exif_sanitized: "true" } } });
        // Signed URL valid 1h
        try {
          const [url] = await file.getSignedUrl({ action: "read", expires: Date.now() + 60 * 60 * 1000 });
          imageUrl = url;
        } catch {}
        stored = true;
      }
    } catch (e) {
      structuredLog("warn", "Vision storage write skipped (local/emulator)", { requestId, error: e.message });
    }
    try {
      await db.collection("vision_uploads").doc(validated.hash).set({
        uid,
        mime: validated.mime,
        size_bytes: sanitizedBuffer.length,
        width,
        height,
        storagePath: stored ? storagePath : null,
        imageUrl,
        hash: validated.hash,
        exif_sanitized: true,
        createdAt: admin.firestore.FieldValue.serverTimestamp(),
        passedScan: true, // basic magic/dimensions passed
        vision_features: visionFeatures || null, // real CV: vegetation/lesion/blur
        photo_quality: visionFeatures ? (visionFeatures.quality_flags && visionFeatures.quality_flags.length ? "poor" : "ok") : null,
      }, { merge: true });
    } catch (e) {
      structuredLog("warn", "Vision audit write failed", { requestId, error: e.message });
    }
    return res.json({
      ok: true,
      image_hash: validated.hash,
      mime: validated.mime,
      size_bytes: sanitizedBuffer.length,
      width,
      height,
      storagePath: stored ? storagePath : null,
      imageUrl,
      passedScan: true,
      exif_sanitized: true,
      vision_features: visionFeatures || null,
      photo_quality: visionFeatures ? (visionFeatures.quality_flags && visionFeatures.quality_flags.length ? "poor" : "ok") : null,
      message: "Image validated and stored — you can now send it with your question for diagnosis.",
    });
  } catch (err) {
    structuredLog("error", "Vision upload error", { requestId, uid, error: err.message });
    return res.status(500).json({ error: "Vision upload failed", message: "फोटो अपलोड अयशस्वी. पुन्हा प्रयत्न करा." });
  }
});

function sanitizeOptionalField(value, maxLength = 200) {
  if (typeof value !== "string") return null;
  const clean = value.replace(HTML_STRIP_RE, "").replace(/\s+/g, " ").trim().slice(0, maxLength);
  if (!clean) return null;
  const low = clean.toLowerCase();
  if (INJECTION_BLOCKLIST.some((blocked) => low.includes(blocked))) return null;
  return clean;
}

function validateAndSanitize(query) {
  if (!query || typeof query !== "string") return { valid: false, error: "Query is required and must be a string" };
  let clean = query.replace(HTML_STRIP_RE, "").replace(/\s+/g, " ").trim(); // Added whitespace normalization
  if (clean.length === 0) return { valid: false, error: "Query cannot be empty after sanitization" };
  if (clean.length > MAX_QUERY_LENGTH) return { valid: false, error: `Query too long: ${clean.length} chars (max ${MAX_QUERY_LENGTH}). कृपया प्रश्न ${MAX_QUERY_LENGTH} अक्षरांपर्यंत मर्यादित ठेवा.` };

  const qLower = clean.toLowerCase();
  for (const blocked of INJECTION_BLOCKLIST) {
    if (qLower.includes(blocked)) return { valid: false, error: "Blocked: potentially harmful input detected", injection_attempt: true, blocked_pattern: blocked };
  }
  return { valid: true, query: clean };
}

// ─── APP CHECK VERIFICATION ─────────────────────────────────────────
function isAppCheckEnforced() {
  const on = parseBooleanEnv(process.env.ENABLE_RECAPTCHA) || parseBooleanEnv(process.env.ENABLE_APP_CHECK);
  if (!on) return false;
  if (NODE_ENV !== "production" && parseBooleanEnv(process.env.SKIP_APP_CHECK)) return false;
  return true;
}

async function verifyAppCheck(req, res, next) {
  if (req.path === "/health" || req.path === "/ready") return next();
  if (!isAppCheckEnforced()) { req.appCheckVerified = false; return next(); }
  const token = req.headers["x-firebase-appcheck"];
  if (!token) return res.status(401).json({ error: "Missing App Check token", message: "X-Firebase-AppCheck header required. कृपया अधिकृत अॅपमधून प्रवेश करा." });
  try {
    const appCheckClaims = await admin.appCheck().verifyToken(token);
    req.appCheckVerified = true; req.appCheckAppId = appCheckClaims.appId; next();
  } catch (err) {
    structuredLog("warn", "App Check verification failed", { error: err.message, ip: req.ip, path: req.path });
    return res.status(401).json({ error: "Invalid App Check token", message: "App Check verification failed. Token may be expired." });
  }
}

// ─── FIREBASE AUTH VERIFICATION ─────────────────────────────────────
async function verifyFirebaseAuth(req, res, next) {
  if (req.path === "/health" || req.path === "/ready") return next();
  const authHeader = req.headers.authorization;
  if (!authHeader || !authHeader.startsWith("Bearer ")) return res.status(401).json({ error: "Unauthorized", message: "Authentication required. Google लॉगिन आवश्यक आहे." });
  const idToken = authHeader.split(" ")[1];
  try {
    const checkRevoked = NODE_ENV === "production";
    const decodedToken = checkRevoked
      ? await admin.auth().verifyIdToken(idToken, true)
      : await admin.auth().verifyIdToken(idToken);
    req.user = decodedToken; next();
  } catch (err) {
    structuredLog("warn", "Firebase Auth verification failed", { error: err.message, ip: req.ip, path: req.path });
    return res.status(401).json({ error: "Unauthorized", message: "लॉगिन टोकन अवैध किंवा कालबाह्य झाले आहे. कृपया पुन्हा लॉगिन करा." });
  }
}

function extractUid(req) {
  if (req.user && req.user.uid) return req.user.uid;
  if (req.appCheckAppId) return `appcheck_${req.appCheckAppId}`;
  return `anon_${crypto.createHash("sha256").update(req.ip || "unknown").digest("hex").slice(0, 16)}`;
}

function isAdminUser(req) {
  if (!req.user) return false;
  if (req.user.admin === true || req.user.role === "admin") return true;
  const email = (req.user.email || "").toLowerCase().trim();
  const adminEmails = (process.env.ADMIN_EMAILS || "haranedipak@gmail.com")
    .split(",")
    .map((e) => e.trim().toLowerCase())
    .filter(Boolean);
  if (email && req.user.email_verified !== false && adminEmails.includes(email)) return true;
  const adminUids = (process.env.ADMIN_UIDS || "").split(",").map((u) => u.trim()).filter(Boolean);
  return adminUids.includes(req.user.uid);
}

async function reserveFreeTierSlot(uid) {
  const limit = FREE_TIER_DAILY_LIMIT;
  try {
    const docId = freeTierDocId(uid);
    const ref = db.collection("rate_limits").doc(docId);
    const result = await db.runTransaction(async (tx) => {
      const snap = await tx.get(ref);
      const prev = snap.exists ? Number(snap.data().count || 0) : 0;
      const decision = evaluateFreeTierUsage(prev, limit, { isAdmin: false });
      if (!decision.allowed) return { ...decision, backend: "firestore" };
      const next = prev + 1;
      tx.set(ref, { count: next, uid_hash: hashUid(uid), day: dayKeyUtc(), kind: "free_tier_daily", expiresAt: new Date(Date.now() + 48 * 60 * 60 * 1000), updated_at: admin.firestore.FieldValue.serverTimestamp() }, { merge: true });
      return { allowed: true, usage: next, limit, unlimited: false, backend: "firestore" };
    });
    uidDailyUsage.set(uid, result.usage || 0);
    return result;
  } catch (err) {
    structuredLog("warn", "Free-tier Firestore failed — memory fallback", { uid, error: err.message });
  }
  const prev = uidDailyUsage.get(uid) || 0;
  const decision = evaluateFreeTierUsage(prev, limit, { isAdmin: false });
  if (!decision.allowed) return { ...decision, backend: "memory" };
  const next = prev + 1;
  uidDailyUsage.set(uid, next);
  return { allowed: true, usage: next, limit, unlimited: false, backend: "memory" };
}

function freeTierSnapshotFromState(uid, isAdmin, state) {
  if (isAdmin) return { unlimited: true, usage: 0, limit: null, backend: "admin" };
  const usage = state?.usage ?? uidDailyUsage.get(uid) ?? 0;
  const snap = snapshotFromUsage(usage, FREE_TIER_DAILY_LIMIT, false);
  return { ...snap, backend: state?.backend || "memory" };
}

function checkFreeTier(uid, { isAdmin = false } = {}) {
  if (isAdmin) return evaluateFreeTier(uid, 0, FREE_TIER_DAILY_LIMIT, { isAdmin: true });
  return evaluateFreeTierUsage(uidDailyUsage.get(uid) || 0, FREE_TIER_DAILY_LIMIT, { isAdmin: false });
}

function incrementUsage(uid) {
  const current = uidDailyUsage.get(uid) || 0;
  uidDailyUsage.set(uid, current + 1);
}

function freeTierSnapshot(uid, isAdmin) {
  return freeTierSnapshotFromState(uid, isAdmin, { usage: uidDailyUsage.get(uid) || 0, backend: "memory" });
}

const ACTIVE_MODEL_VARIANT = process.env.MODEL_VARIANT || "kv-agri-18m@3.4.0";

// ─── ROUTES ─────────────────────────────────────────────────────────
app.get("/health", (_req, res) => {
  res.json({ ok: true, service: "krushi-api-node", version: GATEWAY_VERSION, model_variant: ACTIVE_MODEL_VARIANT, gateway: "node", neural_default: NEURAL_DEFAULT, farmer_proxy: FARMER_PROXY_ENABLED, circuit_state: inferBreaker.state });
});

app.get("/ready", (_req, res) => {
  res.json({ ok: true, service: "krushi-api-node", version: GATEWAY_VERSION, model_variant: ACTIVE_MODEL_VARIANT, uptime: process.uptime(), gateway: "node" });
});

app.get("/api/live/market", hybridRateLimiter, async (req, res) => {
  try {
    const rawCrop = boundedText(String(req.query?.crop || "soybean"), 60);
    const district = boundedText(String(req.query?.district || ""), 60) || null;
    const state = boundedText(String(req.query?.state || "Maharashtra"), 60) || "Maharashtra";
    const limit = Math.min(Math.max(Number(req.query?.limit || 20) || 20, 1), 50);
    const cropInfo = extractMarketCrop(rawCrop) || { key: rawCrop.toLowerCase(), en: rawCrop };
    const live = await fetchLiveAgmarknetPrices({
      cropKey: cropInfo.key,
      cropName: cropInfo.en,
      state,
      district,
      limit,
    });
    if (live && live.records && live.records.length > 0) {
      return res.json({
        ok: true,
        crop: cropInfo.en,
        state,
        district,
        source_mode: live.sourceMode || "live",
        count: live.records.length,
        records: live.records,
      });
    }
    return res.json({
      ok: true,
      crop: cropInfo.en,
      state,
      district,
      source_mode: "unavailable",
      count: 0,
      records: [],
    });
  } catch (err) {
    return res.status(500).json({ ok: false, error: "market_fetch_failed", detail: String(err?.message || err) });
  }
});

// F13: single versioned session API. (A legacy duplicate GET /api/sessions
// with a different shape was removed — Express serves the first match, so it
// shadowed the richer handler below.)

function boundedText(value, maxLength) {
  return typeof value === "string" ? value.slice(0, maxLength).trim() : "";
}

function safeCanonicalMediaUrl(raw) {
  const s = boundedText(raw, 500);
  if (!s) return "";
  if (s.startsWith("/") && !s.startsWith("//")) return s;
  try {
    const u = new URL(s);
    if ((u.protocol === "https:" || u.protocol === "http:") && !u.username && !u.password) {
      return u.href;
    }
  } catch {}
  return "";
}

function sanitizeCanonicalImage(image) {
  const allowedStages = [
    "symptom", "reference", "healthy_reference", "diagnostic_reference",
    "early_symptom", "established_symptom", "severe_symptom", "recovery_reference",
    "initial", "moderate", "severe",
  ];
  return {
    id: boundedText(image?.id, 80),
    url: safeCanonicalMediaUrl(image?.url),
    title: boundedText(image?.title, 200),
    caption: boundedText(image?.caption, 600),
    symptoms: boundedText(image?.symptoms, 600),
    credit: boundedText(image?.credit, 200),
    tag: boundedText(image?.tag, 120),
    stage: allowedStages.includes(image?.stage) ? image.stage : "reference",
    evidence: ["field_photo", "illustration", "guidance_only"].includes(image?.evidence) ? image.evidence : undefined,
  };
}

function sanitizeCanonicalModule(module, index) {
  if (!module || typeof module !== "object") return null;
  const allowedTypes = [
    "action_plan", "stage_gallery", "treatment_options", "nutrition_plan",
    "input_requirements", "checklist", "forecast", "market_data",
    "eligibility_steps", "key_points", "notice",
  ];
  const items = Array.isArray(module.items)
    ? module.items.slice(0, 16).map((item, itemIndex) => ({
        id: boundedText(item?.id, 80) || `item_${itemIndex + 1}`,
        label: boundedText(item?.label, 180),
        detail: boundedText(item?.detail, 1000),
        timing: boundedText(item?.timing, 80),
        why: boundedText(item?.why, 500),
        caution: boundedText(item?.caution, 500),
        category: boundedText(item?.category, 60),
        value: boundedText(item?.value, 160),
        unit: boundedText(item?.unit, 40),
      }))
    : [];
  const stages = Array.isArray(module.stages)
    ? module.stages.slice(0, 8).map((stage, stageIndex) => ({
        id: boundedText(stage?.id, 80) || `stage_${stageIndex + 1}`,
        label: boundedText(stage?.label, 160),
        sequence: Number.isFinite(Number(stage?.sequence)) ? Number(stage.sequence) : stageIndex + 1,
        state: boundedText(stage?.state, 60),
        evidence: ["field_photo", "illustration", "guidance_only"].includes(stage?.evidence) ? stage.evidence : "guidance_only",
        signs: Array.isArray(stage?.signs) ? stage.signs.slice(0, 6).map((sign) => boundedText(sign, 500)).filter(Boolean) : [],
        image: stage?.image ? sanitizeCanonicalImage(stage.image) : undefined,
      }))
    : [];
  return {
    id: boundedText(module.id, 80) || `module_${index + 1}`,
    type: allowedTypes.includes(module.type) ? module.type : "key_points",
    title: boundedText(module.title, 180),
    summary: boundedText(module.summary, 1000),
    tone: boundedText(module.tone, 30),
    items,
    stages,
  };
}

function sanitizeResponseForSession(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) return undefined;
  const premium = data.premium && typeof data.premium === "object" ? data.premium : {};
  const meta = premium.meta && typeof premium.meta === "object" ? premium.meta : {};
  const sections = Array.isArray(premium.sections)
    ? premium.sections.slice(0, 8).map((section) => ({
        title: boundedText(section?.title, 160),
        content: boundedText(section?.content, 1200),
        color: boundedText(section?.color, 24),
        icon: boundedText(section?.icon, 16),
      }))
    : [];
  const images = Array.isArray(premium.images || data.images)
    ? (premium.images || data.images).slice(0, 8).map(sanitizeCanonicalImage)
    : [];
  const modules = Array.isArray(data.modules)
    ? data.modules.slice(0, 12).map(sanitizeCanonicalModule).filter(Boolean)
    : [];
  const safe = {
    schema_version: data.schema_version === "2.0" ? "2.0" : undefined,
    response_id: boundedText(data.response_id, 120),
    request_id: boundedText(data.request_id, 120),
    user_query: boundedText(data.user_query, 2000),
    status: ["complete", "needs_context", "unavailable", "error"].includes(data.status) ? data.status : undefined,
    kind: boundedText(data.kind, 40),
    language: boundedText(data.language, 12),
    answer: boundedText(data.answer, MAX_SESSION_CONTENT_LENGTH),
    answer_clean: boundedText(data.answer_clean, MAX_SESSION_CONTENT_LENGTH),
    outcome: ["COMPLETED", "DEGRADED", "INTERRUPTED", "ERROR"].includes(data.outcome) ? data.outcome : undefined,
    session_id: boundedText(data.session_id, 200),
    grounded: data.grounded === true,
    grounding: { status: boundedText(data.grounding?.status, 80) },
    search_images: Array.isArray(data.search_images) ? data.search_images.slice(0, 8).map(image => ({
      title: boundedText(image.title, 240), image_url: boundedText(image.image_url, 2000),
      url: boundedText(image.url, 2000), source_id: boundedText(image.source_id, 80),
    })) : [],
    mode: boundedText(data.mode, 80),
    latency_ms: Number.isFinite(Number(data.latency_ms)) ? Number(data.latency_ms) : undefined,
    context: {
      crop: boundedText(data.context?.crop, 100) || null,
      location: boundedText(data.context?.location, 120) || null,
    },
    summary: {
      title: boundedText(data.summary?.title, 200),
      answer: boundedText(data.summary?.answer, MAX_SESSION_CONTENT_LENGTH),
      confidence: {
        level: boundedText(data.summary?.confidence?.level, 30),
        score: Number.isFinite(Number(data.summary?.confidence?.score)) ? Number(data.summary.confidence.score) : null,
        basis: boundedText(data.summary?.confidence?.basis, 40),
        note: boundedText(data.summary?.confidence?.note, 500),
      },
      urgency: boundedText(data.summary?.urgency, 40),
    },
    modules,
    sources: Array.isArray(data.sources) ? data.sources.slice(0, 8).map((source, index) => ({
      id: boundedText(source?.id, 80) || `source_${index + 1}`,
      title: boundedText(source?.title, 240),
      publisher: boundedText(source?.publisher, 160),
      url: boundedText(source?.url, 500),
      score: Number.isFinite(Number(source?.score)) ? Number(source.score) : null,
      evidence_level: boundedText(source?.evidence_level, 40),
      excerpt: boundedText(source?.excerpt, 600),
      fetched_at: boundedText(source?.fetched_at, 80),
      source_id: boundedText(source?.source_id, 80),
    })) : [],
    safety: {
      level: boundedText(data.safety?.level, 30),
      notices: Array.isArray(data.safety?.notices) ? data.safety.notices.slice(0, 6).map((notice) => boundedText(notice, 500)).filter(Boolean) : [],
      escalation: boundedText(data.safety?.escalation, 700),
    },
    suggestions: Array.isArray(data.suggestions) ? data.suggestions.slice(0, 6).map((suggestion, index) => ({
      id: boundedText(suggestion?.id, 80) || `suggestion_${index + 1}`,
      label: boundedText(suggestion?.label, 220),
      query: boundedText(suggestion?.query, 500),
      kind: boundedText(suggestion?.kind, 40),
    })) : [],
    trace: {
      mode: boundedText(data.trace?.mode, 80),
      model: boundedText(data.trace?.model, 140),
      neural: typeof data.trace?.neural === "boolean" ? data.trace.neural : undefined,
      cached: typeof data.trace?.cached === "boolean" ? data.trace.cached : undefined,
      latency_ms: Number.isFinite(Number(data.trace?.latency_ms)) ? Number(data.trace.latency_ms) : null,
    },
    premium: {
      title: boundedText(premium.title, 160),
      direct_answer: boundedText(premium.direct_answer, MAX_SESSION_CONTENT_LENGTH),
      type: boundedText(premium.type, 40),
      reference: boundedText(premium.reference, 600),
      sections,
      images,
      meta: {
        intent: boundedText(meta.intent, 80),
        model_name: boundedText(meta.model_name, 120),
        model_variant: boundedText(meta.model_variant, 120),
        mode: boundedText(meta.mode, 80),
        source: boundedText(meta.source, 120),
        city: boundedText(meta.city, 120),
        neural: typeof meta.neural === "boolean" ? meta.neural : undefined,
        cache_hit: typeof meta.cache_hit === "boolean" ? meta.cache_hit : undefined,
        latency_ms: Number.isFinite(Number(meta.latency_ms)) ? Number(meta.latency_ms) : undefined,
      },
    },
  };
  if (Buffer.byteLength(JSON.stringify(safe), "utf8") <= MAX_SESSION_DATA_BYTES) return safe;
  return {
    answer: safe.answer,
    answer_clean: safe.answer_clean,
    outcome: safe.outcome,
    session_id: safe.session_id,
    language: safe.language,
    status: safe.status,
    mode: safe.mode,
    premium: {
      direct_answer: safe.premium.direct_answer,
      type: safe.premium.type,
      meta: safe.premium.meta,
    },
  };
}

function sanitizeSessionMessages(messages) {
  if (!Array.isArray(messages)) return [];
  return messages.slice(-MAX_SESSION_MESSAGES).map((message) => {
    // F13: error turns remain errors (coercing them to "user" rendered past
    // failures as the farmer's own words). Unknown roles fall back to user.
    const role = message?.role === "assistant" || message?.role === "error" ? message.role : "user";
    const clean = {
      schema_version: "sessions/v1",
      role,
      content: boundedText(message?.content, MAX_SESSION_CONTENT_LENGTH),
    };
    const id = boundedText(message?.id, 128);
    if (id && /^[a-zA-Z0-9_-]+$/.test(id)) clean.id = id;
    // Stable metadata survives the round trip (never shown as content).
    for (const tsKey of ["timestamp", "createdAt", "created_at"]) {
      const ts = Number(message?.[tsKey]);
      if (Number.isFinite(ts) && ts > 0) { clean.timestamp = Math.floor(ts); break; }
    }
    // Retry context: resend the same failed query/photo (F15).
    const failedQuery = boundedText(message?.failedQuery, 2000);
    if (failedQuery) clean.failedQuery = failedQuery;
    if (message?.failedImage && typeof message.failedImage === "string" && message.failedImage.length <= 400000) {
      clean.failedImage = message.failedImage;
    }
    // Photo reference (bounded data-URI or hash); raw uploads stay local.
    const imageUrl = boundedText(message?.imageUrl, 400000);
    if (imageUrl) clean.imageUrl = imageUrl;
    const imageHash = boundedText(message?.image_hash || message?.imageHash, 128);
    if (imageHash) clean.image_hash = imageHash;
    if (typeof message?.error === "boolean") clean.error = message.error;
    const data = sanitizeResponseForSession(message?.data);
    if (data) clean.data = data;
    return clean;
  }).filter((message) => message.content || message.role === "error" || message.imageUrl || message.failedQuery);
}

function fitSessionBytes(messages, maxBytes) {
  // Firestore documents cap at ~1MB: shed inline image payloads (text and
  // retry queries always survive) largest-first until the batch fits. Rich
  // response payloads are cacheable UI detail, not durable chat history: shed
  // them before dropping the oldest whole message. Never return an oversized
  // document and hope Firestore rejects it later.
  let kept = messages.map((m) => ({ ...m }));
  const size = () => Buffer.byteLength(JSON.stringify(kept), "utf8");
  if (size() <= maxBytes) return kept;
  const withImages = kept
    .map((m, i) => ({ i, n: (m.imageUrl || "").length + (m.failedImage || "").length }))
    .filter((x) => x.n > 0)
    .sort((a, b) => b.n - a.n);
  for (const { i } of withImages) {
    delete kept[i].failedImage;
    delete kept[i].imageUrl;
    if (size() <= maxBytes) break;
  }
  if (size() <= maxBytes) return kept;
  // A single Premium response can contain several copies of an answer. The
  // normal message content remains after this; only optional render metadata
  // is removed.
  for (const message of kept) {
    delete message.data;
    if (size() <= maxBytes) return kept;
  }
  // The cap is on one document, not one message. Retain the newest coherent
  // conversation suffix if plain text itself exceeds the budget.
  while (kept.length > 1 && size() > maxBytes) kept.shift();
  return kept;
}

function sessionWriteError(code, message, status = 409) {
  const error = new Error(message);
  error.code = code;
  error.status = status;
  return error;
}

async function writeSessionAtomically({ ref, uid, messages, title, revision, runTransaction = db.runTransaction.bind(db) }) {
  // Firestore retries this callback if DELETE or another save changes `ref`
  // between its read and commit. Both the revision check and tombstone check
  // therefore protect the actual write, rather than a stale preflight read.
  let result = null;
  await runTransaction(async (tx) => {
    const existing = await tx.get(ref);
    const current = existing.exists ? (existing.data() || {}) : {};
    if (current.ownerUid && current.ownerUid !== uid) {
      throw sessionWriteError("session_owner_mismatch", "Session belongs to another account", 403);
    }
    if (current.deleted) {
      throw sessionWriteError("session_deleted", "This chat was deleted", 410);
    }
    const previousRevision = Number(current.revision) || 0;
    if (revision <= previousRevision) {
      throw sessionWriteError(
        "stale_session_revision",
        `Session revision ${revision} is not newer than ${previousRevision}`,
        409,
      );
    }
    tx.set(ref, {
      ownerUid: uid,
      messages,
      title: boundedText(typeof title === "string" ? title.replace(HTML_STRIP_RE, "") : "", 120) || null,
      revision,
      deleted: false,
      updated_at: admin.firestore.FieldValue.serverTimestamp(),
      message_count: messages.length,
    }, { merge: true });
    result = { revision };
  });
  return result;
}

app.get("/api/sessions", verifyAppCheck, verifyFirebaseAuth, hybridRateLimiter, async (req, res) => {
  const uid = extractUid(req);
  try {
    const snap = await db.collection("users").doc(uid).collection("sessions").orderBy("updated_at", "desc").limit(40).get();
    const result = {};
    snap.forEach((doc) => {
      const data = doc.data() || {};
      // F13/F14: owner check (defense in depth behind Firestore rules) and
      // deletion tombstones (deleted sessions stay deleted across devices).
      if (data.ownerUid && data.ownerUid !== uid) return;
      if (data.deleted) return;
      const updated = data.updated_at;
      result[doc.id] = {
        schema_version: "sessions/v1",
        id: doc.id,
        title: typeof data.title === "string" ? data.title.slice(0, 120) : undefined,
        revision: Number.isFinite(Number(data.revision)) ? Number(data.revision) : 0,
        messages: Array.isArray(data.messages) ? data.messages : [],
        updatedAt: updated && updated.toMillis ? updated.toMillis() : 0,
      };
    });
    return res.json(result);
  } catch (err) {
    structuredLog("error", "Sessions fetch error", { uid, error: err.message });
    return res.status(500).json({ error: "Failed to fetch sessions" });
  }
});

app.post("/api/sessions", verifyAppCheck, verifyFirebaseAuth, hybridRateLimiter, async (req, res) => {
  const uid = extractUid(req);
  const { sessionId, messages, title, revision } = req.body || {};
  if (!sessionId || !Array.isArray(messages)) return res.status(400).json({ error: "sessionId and messages[] required" });
  if (!/^[a-zA-Z0-9_-]+$/.test(sessionId)) return res.status(400).json({ error: "Invalid sessionId format" });
  const incomingRevision = Math.floor(Number(revision));
  if (!Number.isSafeInteger(incomingRevision) || incomingRevision <= 0) {
    return res.status(400).json({ error: "revision must be a positive integer" });
  }
  const trimmedMessages = fitSessionBytes(sanitizeSessionMessages(messages), 900000);
  if (!trimmedMessages.length) return res.status(400).json({ error: "No valid messages supplied" });
  if (Buffer.byteLength(JSON.stringify(trimmedMessages), "utf8") > 900000) {
    return res.status(413).json({ error: "Session payload remains too large after compaction" });
  }
  try {
    const ref = db.collection("users").doc(uid).collection("sessions").doc(sessionId);
    const saved = await writeSessionAtomically({
      ref,
      uid,
      messages: trimmedMessages,
      title,
      revision: incomingRevision,
    });
    return res.json({ status: "ok", revision: saved.revision });
  } catch (err) {
    if (err?.status) return res.status(err.status).json({ error: err.code || "session_conflict", message: err.message });
    structuredLog("error", "Sessions save error", { uid, error: err.message });
    return res.status(500).json({ error: "Failed to save session" });
  }
});

app.delete("/api/sessions/:sessionId", verifyAppCheck, verifyFirebaseAuth, hybridRateLimiter, async (req, res) => {
  const uid = extractUid(req);
  const { sessionId } = req.params;
  if (!/^[a-zA-Z0-9_-]+$/.test(sessionId)) return res.status(400).json({ error: "Invalid sessionId format" });
  try {
    // F14: deletion tombstone (not a bare delete) so a late/reordered save
    // cannot resurrect the session on this or another device.
    await db.collection("users").doc(uid).collection("sessions").doc(sessionId).set({ ownerUid: uid, deleted: true, deleted_at: admin.firestore.FieldValue.serverTimestamp(), messages: [], message_count: 0 }, { merge: false });
    return res.json({ status: "deleted" });
  } catch (err) {
    structuredLog("error", "Session delete error", { uid, error: err.message });
    return res.status(500).json({ error: "Failed to delete session" });
  }
});

// verdict "up" => rating 5, "down" => rating 2 (low ratings enter the
// learning loop's needs_review path instead of being silently dropped)
function buildFeedbackRow(input, uid) {
  const verdict = input?.verdict === "down" ? "down" : input?.verdict === "up" ? "up" : null;
  if (!verdict) return { error: "invalid_verdict" };
  const sessionId = String(input?.sessionId || "").trim();
  const messageId = String(input?.messageId || "").trim();
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(sessionId) || !/^[a-zA-Z0-9_-]{1,64}$/.test(messageId)) return { error: "invalid_ids" };
  const row = {
    ts: new Date().toISOString(),
    uid: uid || "anonymous",
    session_id: sessionId,
    message_id: messageId,
    verdict,
    rating: verdict === "up" ? 5 : 2,
    language: ["mr", "hi", "en", "auto"].includes(input?.language) ? input.language : "mr",
    trace_id: typeof input?.traceId === "string" ? input.traceId.slice(0, 64) : null,
    correction: typeof input?.comment === "string" && input.comment.trim() ? input.comment.trim().slice(0, 500) : null,
    source: "chat_web",
    used_in_delta: false,
  };
  return { row };
}

app.post("/api/feedback", verifyAppCheck, verifyFirebaseAuth, hybridRateLimiter, async (req, res) => {
  const uid = extractUid(req);
  const { row, error } = buildFeedbackRow(req.body || {}, uid);
  if (error) return res.status(400).json({ error });
  try {
    const abs = lakeAbsPath("../../data/lake/feedback/feedback.jsonl");
    if (!fs.existsSync(path.dirname(abs))) fs.mkdirSync(path.dirname(abs), { recursive: true });
    await fs.appendFile(abs, JSON.stringify(row) + "\n", "utf8");
    return res.json({ status: "ok" });
  } catch (err) {
    structuredLog("error", "Feedback append error", { uid, error: err.message });
    return res.status(503).json({ error: "feedback_write_failed" });
  }
});

// ─── ADMIN OBSERVABILITY & QA EVALUATION (haranedipak@gmail.com only) ──
app.get("/api/admin/observability", verifyAppCheck, verifyFirebaseAuth, (req, res) => {
  if (!isAdminUser(req)) {
    structuredLog("warn", "Unauthorized access attempt to /api/admin/observability", {
      uid: req.user?.uid,
      email: req.user?.email,
      ip: req.ip,
    });
    return res.status(403).json({
      error: "Forbidden",
      message: "ॲडमिन अधिकारांशिवाय हा डेटा पाहता येत नाही. केवळ haranedipak@gmail.com साठी मर्यादित (Admin access restricted to haranedipak@gmail.com).",
    });
  }

  const QA_PATH = "../../data/lake/QASYNTH_LATEST.json";
  const QUALITY_PATH = "../../data/lake/QUALITY_LATEST.json";
  const FEEDBACK_STATS_PATH = "../../data/lake/feedback/FEEDBACK_STATS.json";
  const FEEDBACK_JSONL = "../../data/lake/feedback/feedback.jsonl";
  const NEEDS_REVIEW_JSONL = "../../data/lake/feedback/needs_review.jsonl";
  const QUARANTINE_JSONL = "../../data/lake/feedback/quarantined_corrections.jsonl";

  const qaSynth = readJsonSafe(QA_PATH);
  const quality = readJsonSafe(QUALITY_PATH);
  let feedbackStats = readJsonSafe(FEEDBACK_STATS_PATH);

  const readRows = (rel) => {
    try {
      const abs = lakeAbsPath(rel);
      if (!fs.existsSync(abs)) return [];
      return fs.readFileSync(abs, "utf8").split("\n").filter(Boolean).map((l) => {
        try { return JSON.parse(l); } catch { return null; }
      }).filter(Boolean);
    } catch { return []; }
  };
  const feedbackRows = readRows(FEEDBACK_JSONL);
  const feedbackItems = feedbackRows.slice(-10).reverse();
  // Real DB only: when the stats snapshot is absent, compute live from the
  // JSONL instead of letting the UI invent numbers.
  if (!feedbackStats) {
    feedbackStats = feedbackRows.length ? computeFeedbackStats(feedbackRows) : null;
  }
  const needsReviewRows = readRows(NEEDS_REVIEW_JSONL);
  const quarantineRows = readRows(QUARANTINE_JSONL);

  const payload = {
    ok: true,
    admin_user: {
      email: req.user.email || null,
      uid: req.user.uid,
      role: "admin",
    },
    system: {
      node_env: NODE_ENV,
      uptime_seconds: Math.floor(process.uptime()),
      timestamp: new Date().toISOString(),
      memory_mb: {
        rss: Math.round(process.memoryUsage().rss / 1024 / 1024),
        heapTotal: Math.round(process.memoryUsage().heapTotal / 1024 / 1024),
        heapUsed: Math.round(process.memoryUsage().heapUsed / 1024 / 1024),
      },
      circuit_breaker: {
        state: inferBreaker.state,
        failureCount: inferBreaker.failureCount,
        lastFailureTime: inferBreaker.lastFailureTime,
        failureThreshold: inferBreaker.failureThreshold,
        resetTimeoutMs: inferBreaker.resetTimeout,
      },
      gateway_version: GATEWAY_VERSION,
      free_tier_daily_limit: FREE_TIER_DAILY_LIMIT,
      farmer_api_url: FARMER_API_URL || null,
      python_infer_url: PYTHON_INFER_URL,
    },
    telemetry: getTelemetrySnapshot(),
    langfuse: {
      enabled: Boolean(langfuseClient),
      configured: Boolean(process.env.LANGFUSE_PUBLIC_KEY && process.env.LANGFUSE_SECRET_KEY),
      status: (process.env.LANGFUSE_PUBLIC_KEY && process.env.LANGFUSE_SECRET_KEY) ? "active" : "unconfigured",
      host: process.env.LANGFUSE_BASE_URL || process.env.LANGFUSE_HOST || "https://jp.cloud.langfuse.com",
      baseUrl: process.env.LANGFUSE_BASE_URL || process.env.LANGFUSE_HOST || "https://jp.cloud.langfuse.com",
      projectUrl: "https://jp.cloud.langfuse.com",
      dashboard_url: "https://jp.cloud.langfuse.com",
      retention_days: 30,
    },
    // Availability flags: the UI must render honest empty states (with the
    // probed paths) instead of fabricated fallback numbers when lake files
    // are absent — e.g. fresh deploys where data/ is not shipped.
    availability: {
      qa_evaluation: { available: qaSynth != null, looked_in: [QA_PATH] },
      data_lake_quality: { available: quality != null, looked_in: [QUALITY_PATH] },
      user_feedback: { available: feedbackStats != null, looked_in: [FEEDBACK_STATS_PATH, FEEDBACK_JSONL] },
    },
    qa_evaluation: qaSynth ? {
      version: qaSynth.version,
      sprint: qaSynth.sprint,
      created_at: qaSynth.created_at,
      counts: qaSynth.counts,
      by_category: qaSynth.by_category,
      by_language: qaSynth.by_language,
      by_pack: qaSynth.by_pack,
    } : null,
    data_lake_quality: quality ? {
      run_id: quality.run_id,
      started_at: quality.started_at,
      finished_at: quality.finished_at,
      ok: quality.ok,
      validation: {
        ok: quality.validation?.ok,
        files_scanned: quality.validation?.files_scanned,
        valid: quality.validation?.valid,
        invalid: quality.validation?.invalid,
        quarantined: quality.validation?.quarantined,
      },
    } : null,
    user_feedback: {
      stats: feedbackStats,
      recent: feedbackItems,
      needs_review_count: needsReviewRows.length,
      quarantined_count: quarantineRows.length,
    },
    data_lake: {
      note: "Existing on-disk lake inventory (stat + bounded row counts only).",
      files: lakeFileInventory(),
    },
    gcp_cloud_run: {
      project_id: "aikrushimitrav1",
      service_name: "krushi-api-node",
      region: "asia-south1",
      log_query: 'resource.type="cloud_run_revision" AND jsonPayload.endpoint="/api/chat"',
      console_url: "https://console.cloud.google.com/logs/query?project=aikrushimitrav1",
    },
  };

  return res.json(payload);
});

app.use((_req, res) => { res.status(404).json({ error: "Not found" }); });

app.use((err, req, res, _next) => {
  if (err.message?.startsWith("CORS blocked")) return res.status(403).json({ error: err.message });
  const latency = req.startTime ? Date.now() - req.startTime : 0;
  structuredLog("error", "Unhandled error", { requestId: req.requestId, uid: req.user?.uid || "unknown", hashed_ip: hashIp(req.ip), endpoint: req.path, status_code: 500, error: err.message, stack: NODE_ENV !== "production" ? err.stack : undefined, latency_ms: latency });
  res.status(500).json({ error: "Internal Server Error" });
});

// ─── START & GRACEFUL SHUTDOWN ──────────────────────────────────────
const server = require.main === module ? app.listen(PORT, () => {
  const appCheckOn = isAppCheckEnforced();
  structuredLog("info", `krushi-api-node v2.0 started on port ${PORT}`, { python_infer_url: PYTHON_INFER_URL, farmer_api_url: FARMER_API_URL || null, farmer_proxy_enabled: Boolean(FARMER_API_URL) && FARMER_PROXY_ENABLED, allowed_origins: ALLOWED_ORIGINS, free_tier_daily_limit: FREE_TIER_DAILY_LIMIT, app_check_enforced: appCheckOn, environment: NODE_ENV });
  if (NODE_ENV === "production" && !appCheckOn) {
    structuredLog("warn", "App Check is OFF in production — set ENABLE_APP_CHECK=true or ENABLE_RECAPTCHA=true", { endpoint: "startup" });
  }
}) : null;

function gracefulShutdown(signal) {
  if (!server) return;
  structuredLog("info", `Received ${signal}. Shutting down gracefully...`);
  if (langfuseClient) {
    langfuseClient.flushAsync().catch(() => {});
  }
  server.close(() => {
    structuredLog("info", "HTTP server closed.");
    process.exit(0);
  });
  setTimeout(() => {
    structuredLog("error", "Forcing shutdown due to timeout.");
    process.exit(1);
  }, 10000); // 10s timeout for graceful shutdown
}

process.on("SIGTERM", () => gracefulShutdown("SIGTERM"));
process.on("SIGINT", () => gracefulShutdown("SIGINT"));

module.exports = app;
module.exports.parseAndValidateImageBase64 = parseAndValidateImageBase64;
module.exports.getValidatedVisionImage = getValidatedVisionImage;
module.exports.assertProductionSecrets = assertProductionSecrets;
module.exports.fastPathMeta = fastPathMeta;
module.exports.p0_guards = require("./lib/p0_guards");
module.exports.p1_chat = require("./lib/p1_chat");
module.exports.normalizeHistory = normalizeHistory;
module.exports.buildQueryWithHistory = buildQueryWithHistory;
module.exports.maxTokensForIntent = maxTokensForIntent;
module.exports.evaluateFreeTier = evaluateFreeTier;
module.exports.p2_routing = require("./lib/p2_routing");
module.exports.getSchemeFastPath = getSchemeFastPath;
module.exports.p3_freetier = require("./lib/p3_freetier");
module.exports.classifyIntent = classifyIntent;
module.exports.reserveFreeTierSlot = reserveFreeTierSlot;
module.exports.sanitizeSessionMessages = sanitizeSessionMessages;
module.exports.scrubTraceText = scrubTraceText;
module.exports.shouldTraceToLangfuse = shouldTraceToLangfuse;
module.exports.fitSessionBytes = fitSessionBytes;
module.exports.computeFeedbackStats = computeFeedbackStats;
module.exports.buildFeedbackRow = buildFeedbackRow;
module.exports.lakeFileInventory = lakeFileInventory;
module.exports.writeSessionAtomically = writeSessionAtomically;
module.exports.isAdminUser = isAdminUser;
module.exports.recordTelemetry = recordTelemetry;
module.exports.getTelemetrySnapshot = getTelemetrySnapshot;
