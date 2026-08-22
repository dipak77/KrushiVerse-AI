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

const MAX_B64_LEN = Math.ceil((15 * 1024 * 1024) / 3) * 4 + 1024; // 15MB image → ~20MB b64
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
  } catch (e) {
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
      // Fall through to next interpreter; mark this closure done so the
      // subsequent 'close' event does not resolve(null) and defeat the fallback.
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
      // If python not found and we haven't already fallen through, try next candidate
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
  const now = Date.now();
  const cached = _cache.get(hash);
  if (cached && now - cached.ts < CACHE_TTL_MS) return cached.value;
  if (cached) _cache.delete(hash);
  if (_inflight.has(hash)) return _inflight.get(hash);

  const b64 = (() => {
    let s = String(imageBase64 || "").trim();
    const m = s.match(/^data:image\/[a-zA-Z0-9+.-]+;base64,/);
    if (m) s = s.slice(m[0].length);
    return s.replace(/\s/g, "");
  })();
  if (!b64) return null;
  if (b64.length > MAX_B64_LEN) return null;

  const providerUrl = VISION_PROVIDER_URL;
  const p = (providerUrl ? fetchProvider(b64, providerUrl) : spawnAnalyzer(b64)).then((feat) => {
    _inflight.delete(hash);
    if (feat) {
      _cache.set(hash, { value: feat, ts: Date.now() });
      if (_cache.size > 500) _cache.delete(_cache.keys().next().value);
      // periodic TTL sweep
      if (_cache.size % 50 === 0) {
        for (const [k, v] of _cache) if (Date.now() - v.ts > CACHE_TTL_MS) _cache.delete(k);
      }
    }
    return feat;
  });
  _inflight.set(hash, p);
  return p;
}

module.exports = { getVisionFeatures, imageHashOf, ANALYZER_PATH, VISION_PROVIDER_URL };
