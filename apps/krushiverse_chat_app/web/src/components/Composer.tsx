import { useRef, useEffect } from "react";
import { cn } from "../lib/cn";

export function Composer({
  value,
  onChange,
  onSend,
  loading,
  disabled,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  loading?: boolean;
  disabled?: boolean;
  placeholder?: string;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 160) + "px";
  }, [value]);

  return (
    <div className="mx-auto w-full max-w-3xl px-3 pb-4 pt-2 sm:px-4">
      <div className="composer-shadow relative rounded-[28px] border border-zinc-800/90 bg-zinc-900/90 backdrop-blur-xl">
        <textarea
          ref={ref}
          rows={1}
          value={value}
          disabled={disabled || loading}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (value.trim() && !loading && !disabled) onSend();
            }
          }}
          placeholder={placeholder || "शेतीविषयक प्रश्न विचारा…"}
          className="max-h-40 w-full resize-none bg-transparent px-5 py-4 pr-16 text-[15px] text-zinc-100 outline-none placeholder:text-zinc-600 disabled:opacity-50"
        />
        <button
          type="button"
          disabled={!value.trim() || loading || disabled}
          onClick={onSend}
          className={cn(
            "absolute bottom-2.5 right-2.5 flex h-10 w-10 items-center justify-center rounded-full transition",
            value.trim() && !loading && !disabled
              ? "bg-emerald-500 text-black hover:bg-emerald-400"
              : "bg-zinc-800 text-zinc-600"
          )}
          aria-label="Send"
        >
          {loading ? (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-zinc-500 border-t-transparent" />
          ) : (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
              <path
                d="M5 12h14M13 6l6 6-6 6"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          )}
        </button>
      </div>
      <p className="mt-2 text-center font-mono text-[10px] text-zinc-600">
        Enter send · Shift+Enter newline · General guidance, not a prescription
      </p>
    </div>
  );
}
