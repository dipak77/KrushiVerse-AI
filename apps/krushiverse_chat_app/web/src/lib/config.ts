/**
 * Runtime config from Vite env.
 *
 * Local (npm run dev):
 *   VITE_API_BASE="" → same-origin; vite.config proxies /api + /health
 *   VITE_API_PROXY_TARGET → proxy destination (prod hosting or local gateway)
 *
 * Production (Firebase Hosting build):
 *   VITE_API_BASE="" → same-origin rewrites to Cloud Function / Cloud Run
 *   or set VITE_API_BASE to absolute gateway URL
 */

export type AppEnv = "development" | "production" | "test";

const env = import.meta.env;

export const APP_ENV: AppEnv = (env.MODE as AppEnv) || "development";
export const IS_DEV = Boolean(env.DEV);
export const IS_PROD = Boolean(env.PROD);

/** Absolute or empty (same-origin) API root — no trailing slash */
export function getApiBase(): string {
  const raw = (env.VITE_API_BASE ?? "").trim().replace(/\/$/, "");
  return raw;
}

export function apiUrl(path: string): string {
  const base = getApiBase();
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${base}${p}`;
}

/**
 * Official Firebase web app config (project aikrushimitrav1).
 * Env vars override individual fields when set.
 */
export function getFirebaseWebConfig() {
  return {
    apiKey: env.VITE_FIREBASE_API_KEY || "AIzaSyBAZwxUXakoa8agkZgUOoQCtpXBKKtCQVI",
    authDomain: env.VITE_FIREBASE_AUTH_DOMAIN || "aikrushimitrav1.firebaseapp.com",
    databaseURL:
      env.VITE_FIREBASE_DATABASE_URL ||
      "https://aikrushimitrav1-default-rtdb.asia-southeast1.firebasedatabase.app",
    projectId: env.VITE_FIREBASE_PROJECT_ID || "aikrushimitrav1",
    storageBucket: env.VITE_FIREBASE_STORAGE_BUCKET || "aikrushimitrav1.firebasestorage.app",
    messagingSenderId: env.VITE_FIREBASE_MESSAGING_SENDER_ID || "947961081206",
    appId: env.VITE_FIREBASE_APP_ID || "1:947961081206:web:22d19e36b55363740e1e57",
    measurementId: env.VITE_FIREBASE_MEASUREMENT_ID || "G-BLFJKVCQ3Z",
  };
}

export function isLocalReviewMode(): boolean {
  return env.VITE_LOCAL_REVIEW === "true" || env.VITE_LOCAL_REVIEW === "1";
}

export function isAppCheckEnabled(): boolean {
  return env.VITE_ENABLE_APPCHECK === "true" || env.VITE_ENABLE_APPCHECK === "1";
}

export function getRecaptchaSiteKey(): string {
  return (env.VITE_RECAPTCHA_SITE_KEY || "").trim();
}

export function useAnalytics(): boolean {
  return env.VITE_ENABLE_ANALYTICS === "true" || env.VITE_ENABLE_ANALYTICS === "1" || IS_PROD;
}

/** Marketing product site (aikrushimitra.in) */
export function getSiteUrl(): string {
  if (env.VITE_SITE_URL) return String(env.VITE_SITE_URL).replace(/\/$/, "");
  if (typeof window !== "undefined") {
    const h = window.location.hostname;
    if (h === "localhost" || h === "127.0.0.1") return "http://127.0.0.1:5175";
  }
  return "https://aikrushimitra.in";
}

/** Human-readable env summary for Settings → About */
export function getRuntimeInfo() {
  return {
    mode: APP_ENV,
    apiBase: getApiBase() || "(same-origin)",
    projectId: getFirebaseWebConfig().projectId,
    localReview: isLocalReviewMode(),
    appCheck: isAppCheckEnabled(),
    siteUrl: getSiteUrl(),
  };
}
