
import { initializeApp, getApps, type FirebaseApp } from "firebase/app";
import {
  getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signInWithRedirect, getRedirectResult, signOut, type User
} from "firebase/auth";
import {
  initializeAppCheck, ReCaptchaEnterpriseProvider, ReCaptchaV3Provider, getToken, type AppCheck
} from "firebase/app-check";
import { getAnalytics, isSupported, type Analytics } from "firebase/analytics";
import type { UserInfo } from "../types";
import { getFirebaseWebConfig, getRecaptchaSiteKey, isAppCheckEnabled, useAnalytics, IS_LOCAL_HOST } from "./config";

let app: FirebaseApp | null = null;
let appCheck: AppCheck | null = null;
let analytics: Analytics | null = null;
let initPromise: Promise<FirebaseApp> | null = null;

export function getFirebaseApp(): FirebaseApp {
  if (app) return app;
  if (!getApps().length) app = initializeApp(getFirebaseWebConfig());
  else app = getApps()[0]!;
  return app;
}

export async function initFirebase(): Promise<FirebaseApp> {
  if (initPromise) return initPromise;
  initPromise = (async () => {
    const firebaseApp = getFirebaseApp();
    initAppCheckIfConfigured();
    if (useAnalytics() && typeof window !== "undefined") {
      try { if (await isSupported()) analytics = getAnalytics(firebaseApp); } catch(e){ console.warn("Analytics unavailable:", e); }
    }
    if (typeof window !== "undefined") {
      try {
        const auth = getAuth(firebaseApp);
        const result = await getRedirectResult(auth);
        if (result?.user) {
          console.info("Google redirect login success:", result.user.email);
        }
      } catch (e: any) {
        console.warn("Auth redirect check:", e?.code || e?.message || e);
      }
    }
    return firebaseApp;
  })();
  return initPromise;
}

export function getFirebaseAuth() { return getAuth(getFirebaseApp()); }
export function getFirebaseAnalytics() { return analytics; }

export function userFromFirebase(u: User): UserInfo {
  const email = u.email || (u.providerData && u.providerData[0] && u.providerData[0].email) || "";
  return {
    uid: u.uid,
    displayName: u.displayName || "शेतकरी मित्र",
    email,
    photoURL: u.photoURL || "",
    provider: "Google",
    isDemo: false,
    verified: true,
  };
}

export function initAppCheckIfConfigured() {
  if (appCheck) return;
  const siteKey = getRecaptchaSiteKey();
  const enabled = isAppCheckEnabled();
  // Graceful fallback if key missing — do not throw, just skip App Check
  if (!enabled || !siteKey) {
    if (enabled && !siteKey) console.warn("App Check enabled but VITE_RECAPTCHA_SITE_KEY missing — skipping");
    return;
  }
  if (typeof window === "undefined") return;
  try {
    const firebaseApp = getFirebaseApp();
    const enterprise = import.meta.env.VITE_RECAPTCHA_ENTERPRISE === "true";
    let provider: ReCaptchaEnterpriseProvider | ReCaptchaV3Provider;
    try {
      provider = enterprise ? new ReCaptchaEnterpriseProvider(siteKey) : new ReCaptchaV3Provider(siteKey);
    } catch (providerErr) {
      console.warn("App Check provider init failed, falling back to V3:", providerErr);
      provider = new ReCaptchaV3Provider(siteKey);
    }
    appCheck = initializeAppCheck(firebaseApp, { provider, isTokenAutoRefreshEnabled: true });
    console.info("Firebase App Check enabled:", enterprise ? "Enterprise" : "v3");
  } catch(e){ console.warn("App Check init skipped:", e); }
}

/**
 * Get a fresh App Check token, lazily initializing App Check if configured.
 * Graceful fallback: returns null if App Check not configured or token unavailable.
 */
export async function getAppCheckToken(forceRefresh = false): Promise<string | null> {
  if (!appCheck && isAppCheckEnabled() && getRecaptchaSiteKey()) {
    initAppCheckIfConfigured();
  }
  if (!appCheck) return null;
  try {
    const t = await getToken(appCheck, forceRefresh);
    return t?.token || null;
  } catch (e) {
    // Token fetch can fail if not yet initialized or network; graceful fallback
    return null;
  }
}

export async function getAuthHeaders(): Promise<Record<string, string>> {
  const headers: Record<string, string> = {};
  const auth = getFirebaseAuth();
  const user = auth.currentUser;
  if (user) {
    try {
      let token: string;
      try { token = await user.getIdToken(false); } // cached
      catch { token = await user.getIdToken(true); } // force refresh on expiry
      if (token) headers.Authorization = `Bearer ${token}`;
    } catch(e){ console.warn("ID token failed", e); }
  }
  const appCheckToken = await getAppCheckToken(false);
  if (appCheckToken) headers["X-Firebase-AppCheck"] = appCheckToken;
  return headers;
}

export async function loginWithGoogle(): Promise<User | null> {
  const firebaseApp = await initFirebase();
  const auth = getAuth(firebaseApp);
  const provider = new GoogleAuthProvider();
  provider.addScope("profile");
  provider.addScope("email");
  provider.setCustomParameters({ prompt: "select_account" });

  try {
    const res = await signInWithPopup(auth, provider);
    return res.user;
  } catch (err: any) {
    const code = err?.code || "";
    if (
      code === "auth/popup-blocked" ||
      code === "auth/cancelled-popup-request" ||
      code === "auth/operation-not-supported-in-this-environment"
    ) {
      console.info("Popup blocked/unsupported, falling back to redirect:", code);
      await signInWithRedirect(auth, provider);
      return null;
    }
    if (code === "auth/popup-closed-by-user") {
      console.info("Popup closed by user");
      throw err;
    }
    console.warn("Google login failed", err);
    throw err;
  }
}

export async function logoutGoogle() {
  localStorage.removeItem("krushi_user");
  try { await signOut(getFirebaseAuth()); } catch {}
}

export function watchAuth(cb: (user: User | null) => void) { return onAuthStateChanged(getFirebaseAuth(), cb); }

export function isLocalHost() { return IS_LOCAL_HOST; }
