export type Lang = "en" | "mr" | "hi";

export const LANGS: { id: Lang; label: string; short: string }[] = [
  { id: "en", label: "English", short: "EN" },
  { id: "mr", label: "मराठी", short: "मर" },
  { id: "hi", label: "हिन्दी", short: "हिं" },
];

export const LANG_STORAGE_KEY = "kv_marketing_lang_v1";
