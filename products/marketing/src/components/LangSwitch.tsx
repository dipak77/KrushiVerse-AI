import { useI18n } from "../i18n/context";
import { LANGS, type Lang } from "../i18n/types";
import { cn } from "../lib/cn";

export function LangSwitch({ className = "" }: { className?: string }) {
  const { lang, setLang } = useI18n();

  return (
    <div className={cn("relative inline-flex items-center rounded-full border border-white/[0.08] bg-[#0a0f0a]/80 p-1 backdrop-blur-xl shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]", className)} role="group" aria-label="Language">
      <div className="pointer-events-none absolute inset-0 rounded-full bg-gradient-to-b from-white/[0.06] to-transparent" />
      {LANGS.map((l) => {
        const active = lang === l.id;
        return (
          <button
            key={l.id}
            type="button"
            onClick={() => setLang(l.id as Lang)}
            title={l.label}
            className={cn(
              "relative min-w-[2.6rem] rounded-full px-3 py-1.5 text-[12px] font-bold tracking-wide transition-all",
              active
                ? "bg-[#D6FF3A] text-black shadow-[0_0_20px_rgba(214,255,58,0.4)]"
                : "text-zinc-500 hover:text-zinc-200 hover:bg-white/[0.06]"
            )}
          >
            {l.short}
            {active && <span className="absolute -right-0.5 -top-0.5 h-1.5 w-1.5 rounded-full bg-emerald-500 border border-[#D6FF3A] animate-pulse" />}
          </button>
        );
      })}
    </div>
  );
}
