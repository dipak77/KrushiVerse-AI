
export type AppEnv = "development" | "production" | "test";
const env = import.meta.env;

export const APP_ENV: AppEnv = (env.MODE as AppEnv) || "development";
export const IS_DEV = Boolean(env.DEV);
export const IS_PROD = Boolean(env.PROD);

/** Strict local host detection - no .local wildcard */
export const IS_LOCAL_HOST = (() => {
  if (typeof window === 'undefined') return false;
  const h = window.location.hostname;
  if (["localhost","127.0.0.1","::1"].includes(h)) return true;
  if (/^192\.168\.\d{1,3}\.\d{1,3}$/.test(h)) return true;
  if (/^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(h)) return true;
  if (/^172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}$/.test(h)) return true; // docker private
  return false;
})();

export function getApiBase(): string {
  const raw = (env.VITE_API_BASE ?? "").trim().replace(/\/$/, "");
  return raw;
}

export function apiUrl(path: string): string {
  const base = getApiBase();
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${base}${p}`;
}

export function getFirebaseWebConfig() {
  // apiKey from .env only - no hardcoded fallback in hyper premium (security)
  const cfg = {
    apiKey: env.VITE_FIREBASE_API_KEY,
    authDomain: env.VITE_FIREBASE_AUTH_DOMAIN || "aikrushimitrav1.firebaseapp.com",
    databaseURL: env.VITE_FIREBASE_DATABASE_URL || "https://aikrushimitrav1-default-rtdb.asia-southeast1.firebasedatabase.app",
    projectId: env.VITE_FIREBASE_PROJECT_ID || "aikrushimitrav1",
    storageBucket: env.VITE_FIREBASE_STORAGE_BUCKET || "aikrushimitrav1.firebasestorage.app",
    messagingSenderId: env.VITE_FIREBASE_MESSAGING_SENDER_ID || "947961081206",
    appId: env.VITE_FIREBASE_APP_ID,
    measurementId: env.VITE_FIREBASE_MEASUREMENT_ID,
  };
  if (!cfg.apiKey && IS_DEV) console.warn("VITE_FIREBASE_API_KEY missing - check .env");
  return cfg;
}

export function isLocalReviewMode(): boolean {
  // Strict: only if env flag + local host
  const flag = env.VITE_LOCAL_REVIEW === "true" || env.VITE_LOCAL_REVIEW === "1";
  return flag && IS_LOCAL_HOST;
}

export function isAppCheckEnabled(): boolean {
  return env.VITE_ENABLE_APPCHECK === "true" || env.VITE_ENABLE_APPCHECK === "1" || (IS_PROD && !!getRecaptchaSiteKey());
}

export function getRecaptchaSiteKey(): string { return (env.VITE_RECAPTCHA_SITE_KEY || "").trim(); }

export function useAnalytics(): boolean { return env.VITE_ENABLE_ANALYTICS === "true" || env.VITE_ENABLE_ANALYTICS === "1" || IS_PROD; }

export function getSiteUrl(): string {
  if (env.VITE_SITE_URL) return String(env.VITE_SITE_URL).replace(/\/$/, "");
  if (typeof window !== "undefined") {
    const h = window.location.hostname;
    if (IS_LOCAL_HOST) return `http://${h}:5175`;
  }
  return "https://aikrushimitra.in";
}

export function getRuntimeInfo() {
  return {
    mode: APP_ENV,
    apiBase: getApiBase() || "(same-origin)",
    projectId: getFirebaseWebConfig().projectId,
    localReview: isLocalReviewMode(),
    appCheck: isAppCheckEnabled(),
    siteUrl: getSiteUrl(),
    version: "3.4.0",
    modelVariant: "kv-agri-18m@3.4.0",
    buildTime: (import.meta.env.VITE_BUILD_TIME as string) || new Date().toISOString(),
  };
}
