import { initializeApp, getApps, type FirebaseApp } from "firebase/app";
import {
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  signInWithRedirect,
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
import type { UserInfo } from "../types";

const fallbackConfig = {
  apiKey: (import.meta as any).env?.VITE_FIREBASE_API_KEY || undefined,
  authDomain: "aikrushimitrav1.firebaseapp.com",
  projectId: "aikrushimitrav1",
  storageBucket: "aikrushimitrav1.appspot.com",
};

function resolveConfig() {
  // Firebase Hosting injects via /__/firebase/init.js into global firebase.SDK_VERSION apps
  // For modular SDK we use env or fallback project ids
  return {
    apiKey: fallbackConfig.apiKey || "demo-key-replace-in-env",
    authDomain: fallbackConfig.authDomain,
    projectId: fallbackConfig.projectId,
    storageBucket: fallbackConfig.storageBucket,
    appId: (import.meta as any).env?.VITE_FIREBASE_APP_ID,
  };
}

let app: FirebaseApp | null = null;
let appCheck: AppCheck | null = null;

export function getFirebaseApp(): FirebaseApp {
  if (app) return app;
  if (!getApps().length) {
    app = initializeApp(resolveConfig());
  } else {
    app = getApps()[0]!;
  }
  return app;
}

export function getFirebaseAuth() {
  return getAuth(getFirebaseApp());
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
  const siteKey =
    (import.meta as any).env?.VITE_RECAPTCHA_SITE_KEY ||
    (typeof window !== "undefined" && (window as any).__RECAPTCHA_SITE_KEY__) ||
    "";
  const enabled =
    (import.meta as any).env?.VITE_ENABLE_APPCHECK === "true" ||
    (typeof window !== "undefined" && (window as any).__KRUSHI_ENABLE_APPCHECK__ === true);

  if (!enabled || !siteKey || appCheck) return;

  try {
    const firebaseApp = getFirebaseApp();
    // Prefer V3 provider for most web setups; Enterprise if explicitly requested
    const enterprise = (import.meta as any).env?.VITE_RECAPTCHA_ENTERPRISE === "true";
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
      const token = await user.getIdToken(false);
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
      /* optional */
    }
  }
  return headers;
}

export async function loginWithGoogle(): Promise<User | null> {
  const auth = getFirebaseAuth();
  const provider = new GoogleAuthProvider();
  provider.addScope("profile");
  provider.addScope("email");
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
