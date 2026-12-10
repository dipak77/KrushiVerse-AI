/**
 * vision_features.js — Unified Multi-Tier Vision Analysis Bridge for KrushiVerse Node Gateway.
 *
 * Execution tiers (strictly real-pixel + real-VLM grounded, fail-safe):
 *  1. External Python Vision Service (`VISION_PROVIDER_URL/analyze` or `PYTHON_INFER_URL/vision/analyze`)
 *     running OpenCV SpectralCV-v2 + Organ/Lesion segmentation + Gemini VLM Escalation.
 *  2. Local Python OpenCV `leaf_analyzer.py` (in dev/full-python environments).
 *  3. Pure-Node built-in PNG spectral pixel scanner (`node_png_scanner.js`) when Python sidecars
 *     are absent (`node:20-slim` edge fallback).
 *  4. Direct Gemini Multimodal Vision (`GEMINI_API_KEY` / `GOOGLE_API_KEY`) in Node when
 *     upstream VLM has not already verified a plant photo.
 *
 * Results are cached cleanly per image hash + crop hint + language to avoid duplicate decodes.
 */

"use strict";

const { spawn } = require("child_process");
const crypto = require("crypto");
const path = require("path");
const { analyzePngBase64InNode } = require("./node_png_scanner");
const { getInferAuthHeaders } = require("./infer_auth");

const ANALYZER_PATH = path.join(__dirname, "..", "vision", "leaf_analyzer.py");
const VISION_PROVIDER_URL = (process.env.VISION_PROVIDER_URL || "").replace(/\/$/, "");
const PYTHON_INFER_URL = (process.env.PYTHON_INFER_URL || "").replace(/\/$/, "");
const INTERNAL_KEY = String(process.env.INTERNAL_KEY || "").trim();

const _cache = new Map();
const _inflight = new Map();

function imageHashOf(imageBase64) {
  let s = String(imageBase64 || "").trim();
  const m = s.match(/^data:image\/[a-zA-Z0-9+.-]+;base64,/);
  if (m) s = s.slice(m[0].length);
  s = s.replace(/\s/g, "");
  try {
    return crypto.createHash("sha256").update(Buffer.from(s, "base64")).digest("hex").slice(0, 32);
  } catch {
    return crypto.createHash("sha256").update(s).digest("hex").slice(0, 32);
  }
}

function detectMimeFromBase64(b64Clean, rawPrefix = "") {
  const m = String(rawPrefix || "").match(/^data:(image\/[a-zA-Z0-9+.-]+);base64,/i);
  if (m) return m[1].toLowerCase();
  try {
    const head = Buffer.from(b64Clean.slice(0, 32), "base64");
    if (head.length >= 4 && head[0] === 0x89 && head.subarray(1, 4).toString("ascii") === "PNG") return "image/png";
    if (head.length >= 12 && head.subarray(0, 4).toString("ascii") === "RIFF" && head.subarray(8, 12).toString("ascii") === "WEBP") return "image/webp";
  } catch {}
  return "image/jpeg";
}

const MAX_B64_LEN = Math.ceil((15 * 1024 * 1024) / 3) * 4 + 1024;
const CACHE_TTL_MS = 10 * 60 * 1000;

function spawnWithCandidate(b64, candidates, idx, resolve) {
  if (idx >= candidates.length) return resolve(null);
  const py = candidates[idx];
  let stdout = "";
  let stderr = "";
  let done = false;
  let killTimer = null;
  const finish = (val) => {
    if (done) return;
    done = true;
    if (killTimer) clearTimeout(killTimer);
    resolve(val);
  };
  let child;
  try {
    child = spawn(py, [ANALYZER_PATH], { windowsHide: true });
  } catch {
    return spawnWithCandidate(b64, candidates, idx + 1, resolve);
  }
  killTimer = setTimeout(() => {
    try { child.kill("SIGKILL"); } catch {}
    finish(null);
  }, 8000);
  child.stdout.on("data", (d) => (stdout += d.toString()));
  child.stderr.on("data", (d) => (stderr += d.toString()));
  child.on("error", (err) => {
    if (err && err.code === "ENOENT" && idx + 1 < candidates.length) {
      done = true;
      clearTimeout(killTimer);
      spawnWithCandidate(b64, candidates, idx + 1, resolve);
    } else {
      finish(null);
    }
  });
  child.on("close", () => {
    clearTimeout(killTimer);
    if (!stdout.trim()) {
      if (stderr.trim()) process.stderr.write(`[vision_features] analyzer (${py}): ${stderr.trim().slice(0, 200)}\n`);
      if (!done && (stderr.includes("No such file") || stderr.includes("not found")) && idx + 1 < candidates.length) {
        done = true;
        return spawnWithCandidate(b64, candidates, idx + 1, resolve);
      }
      return finish(null);
    }
    try {
      const parsed = JSON.parse(stdout.trim().split("\n").pop());
      finish(parsed && parsed.ok ? parsed : null);
    } catch {
      finish(null);
    }
  });
  try {
    if (b64.length > MAX_B64_LEN) return finish(null);
    child.stdin.write(b64);
    child.stdin.end();
  } catch {
    finish(null);
  }
}

function spawnAnalyzer(b64) {
  if (b64.length > MAX_B64_LEN) return Promise.resolve(null);
  const candidates = [process.env.PYTHON_EXECUTABLE, "python", "python3", "py"].filter(Boolean);
  return new Promise((resolve) => spawnWithCandidate(b64, candidates, 0, resolve));
}

async function fetchExternalVision(b64, opts = {}) {
  const visionUrl = (process.env.VISION_PROVIDER_URL || VISION_PROVIDER_URL || "").replace(/\/$/, "");
  const inferUrl = (process.env.PYTHON_INFER_URL || PYTHON_INFER_URL || "").replace(/\/$/, "");
  const internalKey = String(process.env.INTERNAL_KEY || INTERNAL_KEY || "").trim();

  // 1. Dedicated external VISION_PROVIDER_URL (/analyze)
  if (visionUrl) {
    try {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 9000);
      const res = await fetch(`${visionUrl}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image: b64 }),
        signal: ctrl.signal,
      });
      clearTimeout(t);
      if (res.ok) {
        const json = await res.json();
        if (json && json.ok) return json;
      }
    } catch {}
  }

  // 2. Unified Krushi-Infer service (/vision/analyze)
  if (inferUrl && internalKey) {
    try {
      const authHeaders = await getInferAuthHeaders(inferUrl, internalKey);
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 14000);
      const res = await fetch(`${inferUrl}/vision/analyze`, {
        method: "POST",
        headers: authHeaders,
        body: JSON.stringify({
          image_base64: b64,
          query: String(opts.query || "").slice(0, 1000),
          crop_id: opts.cropId || null,
          language: opts.language || "mr",
          enable_vlm: opts.enableVlm !== false,
          gateway_request_id: opts.requestId || undefined,
        }),
        signal: ctrl.signal,
      });
      clearTimeout(t);
      if (res.ok) {
        const json = await res.json();
        if (json && json.ok) return json;
      }
    } catch {}
  }

  return null;
}

async function callGeminiVisionDirect(b64Clean, mimeType, spectral, opts = {}) {
  const apiKey = process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY;
  if (!apiKey) return null;
  if (spectral && (!spectral.is_plant || spectral.advisory_level === "retake")) return null;

  const model = process.env.GEMINI_VISION_MODEL || "gemini-2.0-flash";
  const lang = opts.language || "mr";
  const cropHint = opts.cropId && opts.cropId !== "general" ? opts.cropId : "Unknown / Auto-detect from photo";
  const telemetry = spectral
    ? `Measured CV telemetry: organ=${spectral.organ_type}, vegetation=${(spectral.vegetation_ratio * 100).toFixed(1)}%, lesion=${spectral.lesion_coverage_pct}%, necrosis=${spectral.necrosis_pct || 0}%, chlorosis=${spectral.chlorosis_pct || 0}%, powdery_white=${spectral.powdery_white_pct || 0}%, rust_orange=${spectral.rust_orange_pct || 0}%, spots=${spectral.lesion_spot_count || 0}, syndrome=${spectral.visual_syndrome}.`
    : "No pre-computed CV pixel mask available — inspect image directly.";

  const prompt = `You are a Senior Agricultural Plant Pathologist at ICAR / KVK India.
Examine this crop image carefully and output ONLY strict valid JSON (no markdown outside JSON):
Crop hint from user: ${cropHint}
Farmer query: ${opts.query || "Identify crop, inspect for pests/diseases/health, and give ICAR-grounded IPM guidance."}
${telemetry}
Target farmer response language: ${lang.toUpperCase()}

JSON schema:
{
  "crop_id": "lowercase crop id (cotton, soybean, tomato, pomegranate, grape, sugarcane, wheat, rice, chilli, onion, brinjal, banana, groundnut, or unknown)",
  "crop_name_mr": "Marathi crop name",
  "crop_name_en": "English crop name",
  "disease_id": "lowercase_snake_case_disease_id or 'healthy' or 'needs_photo'",
  "disease_name_mr": "Marathi disease/pest name",
  "disease_name_en": "English disease/pest name",
  "disease_name_hi": "Hindi disease/pest name",
  "is_healthy": false,
  "confidence_score": 0.86,
  "organ_affected": "leaf | fruit | boll | stem | whole_plant | non_plant",
  "syndrome": "fungal_blight | powdery_mildew | rust | bacterial_spot | viral_mosaic_curl | insect_damage | nutrient_deficiency | healthy | needs_photo",
  "visual_reasoning_mr": "1-2 sentences in Marathi describing visual symptoms seen directly in the image.",
  "visual_reasoning_en": "1-2 sentences in English describing visual symptoms seen directly in the image.",
  "action_recommendation_mr": "Concise ICAR/KVK IPM + safe spray guidance in Marathi.",
  "action_recommendation_en": "Concise ICAR/KVK IPM + safe spray guidance in English."
}`;

  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 12000);
    const res = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(apiKey)}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          contents: [
            {
              parts: [
                { text: prompt },
                { inline_data: { mime_type: mimeType, data: b64Clean } },
              ],
            },
          ],
          generationConfig: {
            temperature: 0.1,
            response_mime_type: "application/json",
          },
        }),
        signal: ctrl.signal,
      }
    );
    clearTimeout(t);
    if (!res.ok) return null;
    const json = await res.json();
    const txt = json?.candidates?.[0]?.content?.parts?.[0]?.text || "";
    const cleaned = txt.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
    const m = cleaned.match(/\{[\s\S]*\}/);
    const parsed = JSON.parse(m ? m[0] : cleaned);
    if (!parsed || !parsed.disease_id) return null;
    return {
      ...parsed,
      provenance: "vlm_escalation_gemini",
      model_name: `Gemini-VLM (${model})`,
    };
  } catch {
    return null;
  }
}

/**
 * Returns real CV + optional VLM features for an image, or null if undecodable / tiny synthetic test fixture.
 * @param {string} imageBase64
 * @param {{hash?:string, language?:string, query?:string, cropId?:string, requestId?:string, enableVlm?:boolean}} [opts]
 */
async function getVisionFeatures(imageBase64, opts = {}) {
  const hash = opts.hash || imageHashOf(imageBase64);
  const cacheKey = `${hash}|${opts.cropId || ""}|${opts.language || "mr"}`;
  const now = Date.now();
  const cached = _cache.get(cacheKey);
  if (cached && now - cached.ts < CACHE_TTL_MS) return cached.value;
  if (cached) _cache.delete(cacheKey);
  if (_inflight.has(cacheKey)) return _inflight.get(cacheKey);

  const b64 = (() => {
    let s = String(imageBase64 || "").trim();
    const m = s.match(/^data:image\/[a-zA-Z0-9+.-]+;base64,/);
    if (m) s = s.slice(m[0].length);
    return s.replace(/\s/g, "");
  })();
  if (!b64 || b64.length > MAX_B64_LEN) return null;

  const mimeType = detectMimeFromBase64(b64, imageBase64);

  const p = (async () => {
    // Tier 1: krushi-infer (/vision/analyze) or dedicated VISION_PROVIDER_URL (/analyze)
    let feat = await fetchExternalVision(b64, opts);

    // Tier 2: Local Python OpenCV scanner
    if (!feat) {
      feat = await spawnAnalyzer(b64);
    }

    // Tier 3: Pure-Node PNG spectral pixel scanner (skips < 16x16 fixtures automatically)
    if (!feat && mimeType === "image/png") {
      feat = analyzePngBase64InNode(b64);
    }

    // Tier 4: Direct Gemini Multimodal Vision enrichment (if not already VLM-verified and key is present)
    if (opts.enableVlm !== false && (!feat || !feat.verified_by_vlm)) {
      const vlm = await callGeminiVisionDirect(b64, mimeType, feat, opts);
      if (vlm) {
        const lang = opts.language || "mr";
        const conf = Number(vlm.confidence_score);
        feat = {
          ...(feat || { ok: true, is_plant: vlm.organ_affected !== "non_plant", quality_flags: [], advisory_level: "good" }),
          verified_by_vlm: true,
          route_taken: feat ? "vlm_multimodal_node_spectral" : "vlm_multimodal_node",
          model: feat ? `${feat.model}+GeminiVLM` : vlm.model_name,
          vlm_diagnosis: vlm,
          crop_detected: vlm.crop_id && vlm.crop_id !== "unknown" ? vlm.crop_id : opts.cropId || null,
          crop_name_mr: vlm.crop_name_mr,
          crop_name_en: vlm.crop_name_en,
          disease_detected: vlm.disease_id,
          disease_name_mr: vlm.disease_name_mr,
          disease_name_en: vlm.disease_name_en,
          disease_name_hi: vlm.disease_name_hi,
          is_healthy: Boolean(vlm.is_healthy || vlm.disease_id === "healthy"),
          organ_type: vlm.organ_affected || feat?.organ_type || "leaf",
          visual_reasoning: lang === "en" ? (vlm.visual_reasoning_en || vlm.visual_reasoning_mr) : (vlm.visual_reasoning_mr || vlm.visual_reasoning_en),
          confidence_score: Number.isFinite(conf) ? Math.max(0.4, Math.min(0.96, conf)) : 0.86,
        };
        if (vlm.disease_id === "needs_photo" || vlm.organ_affected === "non_plant") {
          feat.advisory_level = "retake";
          feat.is_plant = vlm.organ_affected !== "non_plant";
          feat.quality_flags = Array.from(new Set([...(feat.quality_flags || []), vlm.organ_affected === "non_plant" ? "no_plant_detected" : "unclear_photo"]));
        }
      }
    }

    return feat || null;
  })().then((feat) => {
    _inflight.delete(cacheKey);
    if (feat) {
      _cache.set(cacheKey, { value: feat, ts: Date.now() });
      if (_cache.size > 500) _cache.delete(_cache.keys().next().value);
      if (_cache.size % 50 === 0) {
        for (const [k, v] of _cache) if (Date.now() - v.ts > CACHE_TTL_MS) _cache.delete(k);
      }
    }
    return feat;
  });

  _inflight.set(cacheKey, p);
  return p;
}

module.exports = { getVisionFeatures, imageHashOf, ANALYZER_PATH, VISION_PROVIDER_URL, PYTHON_INFER_URL };
