export type ThemeMode = "dark" | "dim" | "system";
export type LanguagePref = "mr" | "en" | "auto";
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
}

const KEY = "krushi_app_settings_v2";

export const DEFAULT_SETTINGS: AppSettings = {
  theme: "dark",
  language: "mr",
  density: "comfortable",
  enterToSend: true,
  showFollowUps: true,
  /** Off for new users — keep CoT hidden unless explicitly enabled */
  showReasoning: false,
  streamStyle: true,
  saveHistory: true,
  webSearchDefault: true,
  localLlmDefault: true,
  notifications: false,
};

export function loadSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { ...DEFAULT_SETTINGS };
    return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

export function saveSettings(s: AppSettings) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* ignore */
  }
}

export type SettingsTab =
  | "general"
  | "account"
  | "appearance"
  | "chat"
  | "data"
  | "about";

export const SETTINGS_NAV: { id: SettingsTab; label: string; icon: string }[] = [
  { id: "general", label: "General", icon: "⚙️" },
  { id: "account", label: "Account", icon: "👤" },
  { id: "appearance", label: "Appearance", icon: "🎨" },
  { id: "chat", label: "Chat", icon: "💬" },
  { id: "data", label: "Data controls", icon: "🗄️" },
  { id: "about", label: "About", icon: "ℹ️" },
];
