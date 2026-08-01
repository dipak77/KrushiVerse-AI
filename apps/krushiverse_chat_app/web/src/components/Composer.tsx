import { useEffect, useRef, useState, useMemo } from "react";
import { cn } from "../lib/cn";

const PLACEHOLDERS_MR = [
  "कापूस बोंड अळी फवारणी डोस विचारा…",
  "या आठवड्याचा हवामान अंदाज…",
  "नमो शेतकरी योजना अर्ज कसा…",
  "सोयाबीन खत मात्रा किती…",
  "आजचे APMC बाजार भाव…",
  "माती NPK परीक्षण कसे…",
];

const PLACEHOLDERS_EN = [
  "Ask about crop spray dose…",
  "Weekly weather forecast…",
  "Government scheme steps…",
  "Soil NPK and fertilizer…",
  "Today’s APMC market rates…",
  "Pest control for cotton…",
];

export function Composer({
  value,
  onChange,
  onSend,
  loading,
  disabled,
  enterToSend = true,
  language = "mr",
  placeholder: placeholderProp,
}: {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  loading?: boolean;
  disabled?: boolean;
  enterToSend?: boolean;
  language?: "mr" | "en" | "auto";
  placeholder?: string;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const rotating = useMemo(
    () => (language === "en" ? PLACEHOLDERS_EN : PLACEHOLDERS_MR),
    [language]
  );
  const [phIndex, setPhIndex] = useState(0);
  const [phFade, setPhFade] = useState(true);

  // Rotate placeholder only when input is empty
  useEffect(() => {
    if (value.trim() || placeholderProp) return;
    const id = window.setInterval(() => {
      setPhFade(false);
      window.setTimeout(() => {
        setPhIndex((i) => (i + 1) % rotating.length);
        setPhFade(true);
      }, 180);
    }, 4200);
    return () => clearInterval(id);
  }, [value, rotating.length, placeholderProp]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [value]);

  const canSend = Boolean(value.trim()) && !loading && !disabled;
  const activePlaceholder =
    placeholderProp || rotating[phIndex % rotating.length] || "Message Krushi Mitra…";

  return (
    <div className="composer-shell relative shrink-0">
      {/* Soft fade into chat */}
      <div className="pointer-events-none absolute inset-x-0 -top-10 h-10 bg-gradient-to-t from-[#040805] to-transparent" />

      <div className="safe-bottom mx-auto w-full max-w-[720px] px-3 pb-2.5 pt-1 sm:px-5 sm:pb-4 sm:pt-1.5">
        <div
          className={cn(
            "composer-box relative flex items-end gap-1.5 rounded-[22px] border px-2 py-1.5 transition-all duration-200 sm:gap-2 sm:rounded-[26px] sm:px-2.5 sm:py-2",
            "border-white/[0.09] bg-[#0b120e]/90 shadow-[0_8px_40px_rgba(0,0,0,0.45)] backdrop-blur-2xl",
            "focus-within:border-emerald-500/45 focus-within:shadow-[0_0_0_1px_rgba(0,201,80,0.18),0_12px_48px_rgba(0,0,0,0.5)]"
          )}
        >
          <div className="relative min-w-0 flex-1">
            {/* Animated placeholder overlay when empty */}
            {!value && !placeholderProp && (
              <div
                className={cn(
                  "pointer-events-none absolute inset-0 flex items-center px-2.5 py-2.5 text-[14.5px] transition-opacity duration-200 sm:px-3 sm:text-[15px]",
                  phFade ? "opacity-100" : "opacity-0",
                  "text-zinc-600"
                )}
                aria-hidden
              >
                <span className="truncate">{activePlaceholder}</span>
              </div>
            )}
            <textarea
              ref={ref}
              rows={1}
              value={value}
              disabled={disabled || loading}
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && enterToSend) {
                  e.preventDefault();
                  if (canSend) onSend();
                }
              }}
              placeholder={placeholderProp || (value ? "" : " ")}
              aria-label="Message"
              className="max-h-[168px] min-h-[44px] w-full resize-none bg-transparent px-2.5 py-2.5 text-[14.5px] leading-relaxed text-zinc-100 outline-none placeholder:text-zinc-600 disabled:opacity-50 sm:min-h-[48px] sm:px-3 sm:text-[15px]"
            />
          </div>

          <button
            type="button"
            disabled={!canSend}
            onClick={onSend}
            className={cn(
              "mb-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition-all duration-200 sm:mb-1 sm:h-11 sm:w-11",
              canSend
                ? "bg-emerald-500 text-black shadow-[0_0_24px_-4px_rgba(0,201,80,0.65)] hover:bg-emerald-400 hover:scale-105 active:scale-95"
                : "bg-zinc-800/80 text-zinc-600"
            )}
            aria-label="Send"
          >
            {loading ? (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-zinc-500 border-t-transparent" />
            ) : (
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path
                  d="M12 19V5M12 5l-7 7M12 5l7 7"
                  stroke="currentColor"
                  strokeWidth="2.25"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            )}
          </button>
        </div>

        <p className="mt-2 px-1 text-center text-[10px] leading-snug text-zinc-600 sm:mt-2.5 sm:text-[11px]">
          <span className="hidden sm:inline">
            General agri guidance · label rates & local experts ·{" "}
            {enterToSend ? "Enter to send · Shift+Enter new line" : "Click send"}
          </span>
          <span className="sm:hidden">मार्गदर्शन · लेबल डोस तपासा</span>
        </p>
      </div>
    </div>
  );
}
