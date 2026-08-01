import { useEffect, useRef, useMemo } from "react";
import { cn } from "../lib/cn";

const PLACEHOLDERS_MR = [
  "कापूस बोंड अळी फवारणी डोस विचारा…",
  "या आठवड्याचा हवामान अंदाज…",
  "नमो शेतकरी योजना अर्ज…",
  "सोयाबीन खत मात्रा…",
];

const PLACEHOLDERS_EN = [
  "Ask about crop spray dose…",
  "Weekly weather forecast…",
  "Government scheme steps…",
  "Soil NPK and fertilizer…",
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
  const tick = useRef(0);

  const rotating = useMemo(() => {
    const list = language === "en" ? PLACEHOLDERS_EN : PLACEHOLDERS_MR;
    return list;
  }, [language]);

  // Stable placeholder for session (not jumping every keystroke)
  const placeholder =
    placeholderProp ||
    rotating[Math.abs(tick.current) % rotating.length] ||
    "Message Krushi Mitra…";

  useEffect(() => {
    // Rotate empty-field placeholder every 5s when idle
    if (value.trim()) return;
    const id = window.setInterval(() => {
      tick.current = (tick.current + 1) % rotating.length;
      // force re-render via dummy state not available — use data attribute on el
      if (ref.current && !value) {
        ref.current.placeholder = rotating[tick.current] || placeholder;
      }
    }, 5000);
    return () => clearInterval(id);
  }, [value, rotating, placeholder]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [value]);

  const canSend = Boolean(value.trim()) && !loading && !disabled;

  return (
    <div className="safe-bottom mx-auto w-full max-w-[720px] px-3 pb-3 pt-1 sm:px-5 sm:pb-5 sm:pt-2">
      <div
        className={cn(
          "relative flex items-end gap-2 rounded-[22px] border bg-[#0c1410]/95 px-2 py-2 shadow-[0_8px_32px_rgba(0,0,0,0.35)] backdrop-blur-xl transition sm:gap-2.5 sm:rounded-[26px] sm:px-3 sm:py-2.5",
          "border-white/[0.08] focus-within:border-emerald-500/40 focus-within:shadow-[0_0_0_1px_rgba(0,201,80,0.15),0_12px_40px_rgba(0,0,0,0.4)]"
        )}
      >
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
          placeholder={placeholder}
          className="max-h-[160px] min-h-[44px] flex-1 resize-none bg-transparent px-2.5 py-2.5 text-[14.5px] leading-relaxed text-zinc-100 outline-none placeholder:text-zinc-600 disabled:opacity-50 sm:min-h-[48px] sm:px-3 sm:text-[15px]"
        />
        <button
          type="button"
          disabled={!canSend}
          onClick={onSend}
          className={cn(
            "mb-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition sm:h-11 sm:w-11",
            canSend
              ? "bg-emerald-500 text-black shadow-[0_0_20px_-4px_rgba(0,201,80,0.55)] hover:bg-emerald-400"
              : "bg-zinc-800/90 text-zinc-600"
          )}
          aria-label="Send"
        >
          {loading ? (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-zinc-600 border-t-transparent" />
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
      <p className="mt-2 hidden text-center text-[10px] text-zinc-600 sm:block">
        General guidance only · label rates & local experts ·{" "}
        {enterToSend ? "Enter to send" : "Click send"}
      </p>
    </div>
  );
}
