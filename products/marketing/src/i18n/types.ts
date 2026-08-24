export type Lang = "mr" | "hi" | "en";

export const LANGS: { id: Lang; label: string; short: string }[] = [
  { id: "mr", label: "मराठी", short: "मराठी" },
  { id: "hi", label: "हिन्दी", short: "हिंदी" },
  { id: "en", label: "English", short: "EN" },
];

export const LANG_STORAGE_KEY = "kv_marketing_lang_v1";
