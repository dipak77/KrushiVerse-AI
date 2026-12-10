/**
 * infer_auth.js — Auto-managed Cloud Run Service-to-Service OIDC Identity Token manager.
 *
 * Works seamlessly in BOTH environments:
 *  - GCP Cloud Run (K_SERVICE env set, https:// target): fetches & caches a signed OIDC
 *    ID token from the GCE metadata server (`audience = url.origin`) for 45 minutes so
 *    private IAM-restricted Cloud Run services (`krushi-infer` without `allUsers`) can be
 *    invoked securely by `krushi-api-node`, paired with `X-Internal-Key`.
 *  - Local dev / unit tests: skips GCE metadata cleanly with zero latency penalty and
 *    returns `{ "Content-Type": "application/json", "X-Internal-Key": ... }`.
 */

"use strict";

const _tokenCache = new Map(); // origin -> { token, expiresAt }
const TOKEN_TTL_MS = 45 * 60 * 1000;

async function fetchMetadataIdToken(audience) {
  if (!process.env.K_SERVICE || !audience || !audience.startsWith("https://")) {
    return null;
  }
  const now = Date.now();
  const cached = _tokenCache.get(audience);
  if (cached && cached.expiresAt > now) {
    return cached.token;
  }
  const metaUrl =
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=" +
    encodeURIComponent(audience);
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 1500);
    const res = await fetch(metaUrl, {
      method: "GET",
      headers: { "Metadata-Flavor": "Google" },
      signal: ctrl.signal,
    });
    clearTimeout(timer);
    if (!res.ok) return null;
    const token = (await res.text()).trim();
    if (!token) return null;
    _tokenCache.set(audience, { token, expiresAt: now + TOKEN_TTL_MS });
    return token;
  } catch {
    return null;
  }
}

async function getInferAuthHeaders(targetUrl, internalKey, extraHeaders = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(internalKey ? { "X-Internal-Key": internalKey } : {}),
    ...extraHeaders,
  };
  try {
    const audience = new URL(String(targetUrl || "")).origin;
    const idToken = await fetchMetadataIdToken(audience);
    if (idToken) {
      headers.Authorization = `Bearer ${idToken}`;
    }
  } catch {
    // Ignore malformed URL or metadata unavailability in local dev
  }
  return headers;
}

module.exports = {
  getInferAuthHeaders,
  fetchMetadataIdToken,
};
