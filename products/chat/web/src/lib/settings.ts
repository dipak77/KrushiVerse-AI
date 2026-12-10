
export type ThemeMode = "dark" | "emerald" | "light" | "oled" | "dim" | "system";
export type LanguagePref = "mr" | "hi" | "en" | "auto";
export type Density = "comfortable" | "compact";

export interface AppSettings {
  theme: ThemeMode;
  language: LanguagePref;
  density: Density;
  enterToSend: boolean;
  showFollowUps: boolean;
  showReasoning: boolean;
  streamStyle: boolean;
  saveHistory: boolean;
  webSearchDefault: boolean;
  localLlmDefault: boolean;
  notifications: boolean;
  soundEnabled?: boolean;
  autoLocation?: boolean;
  cropPestAnimation?: boolean;
}

const KEY = "krushi_app_settings_v4"; // bumped from v3 -> v4 for Milk Bright White Studio edition

export const DEFAULT_SETTINGS: AppSettings = {
  theme: "light",
  language: "auto",
  density: "comfortable",
  enterToSend: true,
  showFollowUps: true,
  showReasoning: false,
  streamStyle: true,
  saveHistory: true,
  webSearchDefault: true,
  localLlmDefault: true,
  notifications: false,
  soundEnabled: false,
  autoLocation: true,
  cropPestAnimation: true,
};

const VALID_THEMES: ThemeMode[] = ["dark", "emerald", "light", "oled", "dim", "system"];

function migrate(old: any): AppSettings {
  const base = { ...DEFAULT_SETTINGS };
  if (!old || typeof old !== "object") return base;
  // v2 -> v3 migration
  if (old.theme && !VALID_THEMES.includes(old.theme)) old.theme = "dark";
  if (old.language && !["mr","hi","en","auto"].includes(old.language)) old.language = "mr";
  if (typeof old.cropPestAnimation !== "boolean") old.cropPestAnimation = true;
  return { ...base, ...old };
}

export function loadSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(KEY) || localStorage.getItem("krushi_app_settings_v2");
    if (!raw) return { ...DEFAULT_SETTINGS };
    const parsed = JSON.parse(raw);
    const migrated = migrate(parsed);
    // Save migrated
    try { localStorage.setItem(KEY, JSON.stringify(migrated)); } catch {}
    return migrated;
  } catch { return { ...DEFAULT_SETTINGS }; }
}

export function saveSettings(s: AppSettings) {
  try {
    const clean = migrate(s);
    localStorage.setItem(KEY, JSON.stringify(clean));
  } catch (e: any) {
    if (e?.name === "QuotaExceededError") {
      // Try clearing old keys
      try { localStorage.removeItem("krushi_app_settings_v2"); localStorage.setItem(KEY, JSON.stringify(s)); } catch {}
    }
  }
}

export type SettingsTab = "general" | "account" | "appearance" | "chat" | "data" | "about";

export const SETTINGS_NAV: { id: SettingsTab; label: string; icon: string; desc: string }[] = [
  { id: "general", label: "General", icon: "⚙️", desc: "Language & behavior" },
  { id: "account", label: "Account", icon: "👤", desc: "Profile & sync" },
  { id: "appearance", label: "Appearance", icon: "🎨", desc: "Theme & density" },
  { id: "chat", label: "Chat", icon: "💬", desc: "Composer & AI" },
  { id: "data", label: "Data", icon: "🗄️", desc: "Privacy & export" },
  { id: "about", label: "About", icon: "ℹ️", desc: "Version & info" },
];
