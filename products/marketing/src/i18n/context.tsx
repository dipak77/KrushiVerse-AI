import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { DICTS, TAGLINES, type Dict } from "./translations";
import { LANG_STORAGE_KEY, type Lang } from "./types";

type I18nCtx = {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: Dict;
  tagline: string;
};

const Ctx = createContext<I18nCtx | null>(null);

function detectInitial(): Lang {
  if (typeof window === "undefined") return "mr";
  try {
    const urlParams = new URLSearchParams(window.location.search);
    const qLang = urlParams.get("lang") as Lang | null;
    if (qLang === "en" || qLang === "mr" || qLang === "hi") return qLang;
  } catch {
    /* ignore */
  }
  try {
    const saved = (localStorage.getItem(LANG_STORAGE_KEY) || localStorage.getItem("kv_lang")) as Lang | null;
    if (saved === "en" || saved === "mr" || saved === "hi") return saved;
  } catch {
    /* ignore */
  }
  try {
    const nav = (navigator.language || "").toLowerCase();
    if (nav.startsWith("hi")) return "hi";
    if (nav.startsWith("mr")) return "mr";
  } catch {
    /* ignore */
  }
  return "mr";
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => detectInitial());

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem(LANG_STORAGE_KEY, l);
      localStorage.setItem("kv_lang", l);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const value = useMemo<I18nCtx>(
    () => ({
      lang,
      setLang,
      t: DICTS[lang],
      tagline: TAGLINES[lang],
    }),
    [lang, setLang]
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useI18n must be used within LanguageProvider");
  return v;
}
