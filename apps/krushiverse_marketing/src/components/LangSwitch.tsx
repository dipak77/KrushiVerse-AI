import { useI18n } from "../i18n/context";
import { LANGS, type Lang } from "../i18n/types";
import { cn } from "../lib/cn";

export function LangSwitch({ className = "" }: { className?: string }) {
  const { lang, setLang } = useI18n();

  return (
    <div
      className={cn(
        "inline-flex items-center rounded-full border border-white/[0.08] bg-black/30 p-0.5",
        className
      )}
      role="group"
      aria-label="Language"
    >
      {LANGS.map((l) => (
        <button
          key={l.id}
          type="button"
          onClick={() => setLang(l.id as Lang)}
          title={l.label}
          className={cn(
            "min-w-[2.25rem] rounded-full px-2 py-1 text-[11px] font-bold transition sm:min-w-[2.5rem] sm:text-[12px]",
            lang === l.id
              ? "bg-emerald-500 text-black shadow-[0_0_16px_-4px_rgba(0,201,80,0.6)]"
              : "text-zinc-500 hover:text-zinc-200"
          )}
        >
          {l.short}
        </button>
      ))}
    </div>
  );
}
