/**
 * vision_features.js — Node bridge to the real-CV leaf_analyzer (OpenCV/Python).
 *
 * Strategy (graceful, fail-safe):
 *  - If VISION_PROVIDER_URL is set, POST {image} to it (deployed Python service).
 *  - Otherwise spawn `python <leaf_analyzer.py>` locally with base64 on stdin.
 *  - On any failure, return null so the caller falls back to the honest heuristic.
 *  - Results are cached by image hash to avoid re-decoding identical photos.
 *
 * The returned features are REAL, content-derived plant-health signals:
 *   blur_score, brightness, vegetation_ratio, lesion_coverage_pct, quality_flags ...
 */

"use strict";

const { spawn } = require("child_process");
const crypto = require("crypto");
const path = require("path");

const ANALYZER_PATH = path.join(__dirname, "..", "vision", "leaf_analyzer.py");
const VISION_PROVIDER_URL = (process.env.VISION_PROVIDER_URL || "").replace(/\/$/, "");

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

function spawnAnalyzer(b64) {
  return new Promise((resolve) => {
    const py = process.env.PYTHON_EXECUTABLE || "python";
    let stdout = "";
    let stderr = "";
    let done = false;
    const finish = (val) => {
      if (done) return;
      done = true;
      resolve(val);
    };
    let child;
    try {
      child = spawn(py, [ANALYZER_PATH], { windowsHide: true, timeout: 8000 });
    } catch (e) {
      return finish(null);
    }
    child.stdout.on("data", (d) => (stdout += d.toString()));
    child.stderr.on("data", (d) => (stderr += d.toString()));
    child.on("error", () => finish(null));
    child.on("close", () => {
      if (!stdout.trim()) {
        if (stderr.trim()) process.stderr.write(`[vision_features] analyzer: ${stderr.trim().slice(0, 200)}\n`);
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
      child.stdin.write(b64);
      child.stdin.end();
    } catch {
      finish(null);
    }
  });
}

async function fetchProvider(b64, providerUrl) {
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 8000);
    const res = await fetch(`${providerUrl}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: b64 }),
      signal: ctrl.signal,
    });
    clearTimeout(t);
    if (!res.ok) return null;
    const json = await res.json();
    return json && json.ok ? json : null;
  } catch {
    return null;
  }
}

/**
 * Returns real CV features for an image, or null if unavailable.
 * @param {string} imageBase64
 * @param {{hash?:string, language?:string}} [opts]
 */
async function getVisionFeatures(imageBase64, opts = {}) {
  const hash = opts.hash || imageHashOf(imageBase64);
  if (_cache.has(hash)) return _cache.get(hash);
  if (_inflight.has(hash)) return _inflight.get(hash);

  const b64 = (() => {
    let s = String(imageBase64 || "").trim();
    const m = s.match(/^data:image\/[a-zA-Z0-9+.-]+;base64,/);
    if (m) s = s.slice(m[0].length);
    return s.replace(/\s/g, "");
  })();
  if (!b64) return null;

  const providerUrl = VISION_PROVIDER_URL;
  const p = (providerUrl ? fetchProvider(b64, providerUrl) : spawnAnalyzer(b64)).then((feat) => {
    _inflight.delete(hash);
    if (feat) {
      _cache.set(hash, feat);
      if (_cache.size > 500) _cache.delete(_cache.keys().next().value);
    }
    return feat;
  });
  _inflight.set(hash, p);
  return p;
}

module.exports = { getVisionFeatures, imageHashOf, ANALYZER_PATH, VISION_PROVIDER_URL };
