import { useEffect, useRef } from "react";
import { cn } from "../lib/cn";

export function Composer({
  value,
  onChange,
  onSend,
  loading,
  disabled,
  enterToSend = true,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  loading?: boolean;
  disabled?: boolean;
  enterToSend?: boolean;
  placeholder?: string;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [value]);

  return (
    <div className="mx-auto w-full max-w-3xl px-3 pb-4 pt-2 sm:px-4">
      <div
        className={cn(
          "relative rounded-[26px] border border-emerald-500/25 bg-[#0a140b]/95 shadow-glass backdrop-blur-xl",
          "transition focus-within:border-emerald-400/45 focus-within:shadow-glow"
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
              if (value.trim() && !loading && !disabled) onSend();
            }
          }}
          placeholder={placeholder || "शेतीविषयक प्रश्न विचारा… Message Krushi Mitra"}
          className="max-h-[200px] w-full resize-none bg-transparent px-5 py-4 pr-16 text-[15px] leading-relaxed text-slate-100 outline-none placeholder:text-zinc-600 disabled:opacity-50"
        />
        <div className="absolute bottom-2.5 right-2.5 flex items-center gap-1">
          <button
            type="button"
            disabled={!value.trim() || loading || disabled}
            onClick={onSend}
            className={cn(
              "flex h-10 w-10 items-center justify-center rounded-full font-bold transition",
              value.trim() && !loading && !disabled
                ? "bg-emerald-500 text-black shadow-glow hover:bg-emerald-400"
                : "bg-zinc-800/80 text-zinc-600"
            )}
            aria-label="Send"
          >
            {loading ? (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-emerald-900 border-t-transparent" />
            ) : (
              <span className="text-lg leading-none">➤</span>
            )}
          </button>
        </div>
      </div>
      <p className="mt-2 text-center text-[10px] text-zinc-600 sm:text-[11px]">
        ⚠️ सामान्य मार्गदर्शन — लेबल दर व तज्ञ सल्ला पाळा ·{" "}
        {enterToSend ? "Enter send · Shift+Enter newline" : "Click send"}
      </p>
    </div>
  );
}
