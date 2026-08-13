/**
 * P3 free-tier helpers (Firestore-backed daily counters).
 * Pure functions unit-testable without Firebase.
 */

"use strict";

const crypto = require("crypto");

function dayKeyUtc(d = new Date()) {
  const y = d.getUTCFullYear();
  const m = String(d.getUTCMonth() + 1).padStart(2, "0");
  const day = String(d.getUTCDate()).padStart(2, "0");
  return `${y}${m}${day}`;
}

function hashUid(uid) {
  return crypto.createHash("sha256").update(String(uid || "unknown")).digest("hex").slice(0, 32);
}

function freeTierDocId(uid, day = dayKeyUtc()) {
  return `free_${hashUid(uid)}_day_${day}`;
}

/**
 * Decide allow/deny given current usage (before increment).
 */
function evaluateFreeTierUsage(usage, limit, { isAdmin = false } = {}) {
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

function snapshotFromUsage(usage, limit, isAdmin) {
  if (isAdmin) return { unlimited: true, usage: usage || 0, limit: null, backend: "admin" };
  const lim = Number(limit) || 30;
  const u = Number(usage) || 0;
  return {
    unlimited: false,
    usage: u,
    limit: lim,
    remaining: Math.max(0, lim - u),
  };
}

module.exports = {
  dayKeyUtc,
  hashUid,
  freeTierDocId,
  evaluateFreeTierUsage,
  snapshotFromUsage,
};
