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
    <div className="mx-auto w-full max-w-3xl px-3 pb-5 pt-2 sm:px-4">
      <div
        className={cn(
          "relative rounded-[28px] border border-white/10 bg-[#212121] transition focus-within:border-white/20",
          "shadow-[0_0_0_1px_rgba(0,0,0,0.4),0_8px_30px_rgba(0,0,0,0.35)]"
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
          placeholder={placeholder || "Message Krushi Mitra…"}
          className="max-h-[200px] w-full resize-none bg-transparent px-5 py-4 pr-16 text-[15px] leading-relaxed text-zinc-100 outline-none placeholder:text-zinc-500 disabled:opacity-50"
        />
        <div className="absolute bottom-2.5 right-2.5 flex items-center gap-1">
          <button
            type="button"
            disabled={!value.trim() || loading || disabled}
            onClick={onSend}
            className={cn(
              "flex h-9 w-9 items-center justify-center rounded-full transition",
              value.trim() && !loading && !disabled
                ? "bg-white text-black hover:bg-zinc-200"
                : "bg-zinc-700/50 text-zinc-500"
            )}
            aria-label="Send message"
          >
            {loading ? (
              <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-zinc-400 border-t-transparent" />
            ) : (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path
                  d="M12 19V5M12 5l-6 6M12 5l6 6"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            )}
          </button>
        </div>
      </div>
      <p className="mt-2.5 text-center text-[11px] text-zinc-600">
        Krushi Mitra can make mistakes. Check labels & local experts.{" "}
        {enterToSend ? "Enter to send · Shift+Enter newline" : "Click send"}
      </p>
    </div>
  );
}
