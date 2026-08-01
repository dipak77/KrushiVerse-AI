import { initializeApp, getApps, type FirebaseApp } from "firebase/app";
import {
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  signInWithRedirect,
  getRedirectResult,
  signOut,
  type User,
} from "firebase/auth";
import {
  initializeAppCheck,
  ReCaptchaEnterpriseProvider,
  ReCaptchaV3Provider,
  getToken,
  type AppCheck,
} from "firebase/app-check";
import { getAnalytics, isSupported, type Analytics } from "firebase/analytics";
import type { UserInfo } from "../types";
import {
  getFirebaseWebConfig,
  getRecaptchaSiteKey,
  isAppCheckEnabled,
  useAnalytics,
} from "./config";

let app: FirebaseApp | null = null;
let appCheck: AppCheck | null = null;
let analytics: Analytics | null = null;
let initPromise: Promise<FirebaseApp> | null = null;

export function getFirebaseApp(): FirebaseApp {
  if (app) return app;
  if (!getApps().length) {
    app = initializeApp(getFirebaseWebConfig());
  } else {
    app = getApps()[0]!;
  }
  return app;
}

/** Idempotent init: App + optional App Check + Analytics */
export async function initFirebase(): Promise<FirebaseApp> {
  if (initPromise) return initPromise;
  initPromise = (async () => {
    const firebaseApp = getFirebaseApp();
    initAppCheckIfConfigured();
    if (useAnalytics() && typeof window !== "undefined") {
      try {
        if (await isSupported()) {
          analytics = getAnalytics(firebaseApp);
        }
      } catch (e) {
        console.warn("Analytics unavailable:", e);
      }
    }
    // Complete redirect sign-in if any
    try {
      await getRedirectResult(getAuth(firebaseApp));
    } catch (e) {
      console.warn("Auth redirect result:", e);
    }
    return firebaseApp;
  })();
  return initPromise;
}

export function getFirebaseAuth() {
  return getAuth(getFirebaseApp());
}

export function getFirebaseAnalytics() {
  return analytics;
}

export function userFromFirebase(u: User): UserInfo {
  return {
    uid: u.uid,
    displayName: u.displayName || "शेतकरी मित्र",
    email: u.email || "",
    photoURL: u.photoURL || "",
    provider: "Google",
    isDemo: false,
    verified: true,
  };
}

export function initAppCheckIfConfigured() {
  const siteKey = getRecaptchaSiteKey();
  const enabled = isAppCheckEnabled();
  if (!enabled || !siteKey || appCheck) return;

  try {
    const firebaseApp = getFirebaseApp();
    const enterprise = import.meta.env.VITE_RECAPTCHA_ENTERPRISE === "true";
    const provider = enterprise
      ? new ReCaptchaEnterpriseProvider(siteKey)
      : new ReCaptchaV3Provider(siteKey);
    appCheck = initializeAppCheck(firebaseApp, {
      provider,
      isTokenAutoRefreshEnabled: true,
    });
  } catch (e) {
    console.warn("App Check init skipped:", e);
  }
}

export async function getAuthHeaders(): Promise<Record<string, string>> {
  const headers: Record<string, string> = {};
  const auth = getFirebaseAuth();
  const user = auth.currentUser;
  if (user) {
    try {
      const token = await user.getIdToken(/* forceRefresh */ false);
      if (token) headers.Authorization = `Bearer ${token}`;
    } catch (e) {
      console.warn("ID token failed", e);
    }
  }
  if (appCheck) {
    try {
      const t = await getToken(appCheck, false);
      if (t?.token) headers["X-Firebase-AppCheck"] = t.token;
    } catch {
      /* optional until App Check enforced */
    }
  }
  return headers;
}

export async function loginWithGoogle(): Promise<User | null> {
  await initFirebase();
  const auth = getFirebaseAuth();
  const provider = new GoogleAuthProvider();
  provider.addScope("profile");
  provider.addScope("email");
  provider.setCustomParameters({ prompt: "select_account" });

  const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  try {
    if (isMobile) {
      try {
        const res = await signInWithPopup(auth, provider);
        return res.user;
      } catch {
        await signInWithRedirect(auth, provider);
        return null;
      }
    }
    const res = await signInWithPopup(auth, provider);
    return res.user;
  } catch (err: any) {
    console.warn("Google login failed", err);
    throw err;
  }
}

export async function logoutGoogle() {
  localStorage.removeItem("krushi_user");
  try {
    await signOut(getFirebaseAuth());
  } catch {
    /* ignore */
  }
}

export function watchAuth(cb: (user: User | null) => void) {
  return onAuthStateChanged(getFirebaseAuth(), cb);
}

export function isLocalHost() {
  const h = window.location.hostname;
  return (
    h === "localhost" ||
    h === "127.0.0.1" ||
    h.startsWith("192.168.") ||
    h.startsWith("10.") ||
    h.endsWith(".local")
  );
}
