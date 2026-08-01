/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE?: string;
  readonly VITE_FIREBASE_API_KEY?: string;
  readonly VITE_FIREBASE_APP_ID?: string;
  readonly VITE_RECAPTCHA_SITE_KEY?: string;
  readonly VITE_ENABLE_APPCHECK?: string;
  readonly VITE_RECAPTCHA_ENTERPRISE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
