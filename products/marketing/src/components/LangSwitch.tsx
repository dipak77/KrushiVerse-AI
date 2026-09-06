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

export function MobileLangCards({ className = "" }: { className?: string }) {
  const { lang, setLang } = useI18n();
  const isMr = lang === "mr";
  const isHi = lang === "hi";

  return (
    <div className={cn("rounded-2xl border border-emerald-500/25 bg-gradient-to-b from-[#08180c] to-[#040c06] p-3 shadow-[0_4px_20px_rgba(0,0,0,0.4)]", className)}>
      <div className="flex items-center justify-between mb-2 px-1">
        <div className="flex items-center gap-1.5 text-[11px] font-mono text-zinc-300">
          <span className="text-[14px]">🌐</span>
          <span className="font-bold text-white">
            {isMr ? "भाषा निवडा" : isHi ? "भाषा चुनें" : "Choose Language"}
          </span>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2 py-0.5 text-[9.5px] font-mono text-emerald-300 font-semibold">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
          {lang === "mr" ? "मराठी सक्रिय" : lang === "hi" ? "हिंदी सक्रिय" : "English Active"}
        </span>
      </div>

      <div className="grid grid-cols-3 gap-2">
        {LANGS.map((l) => {
          const active = lang === l.id;
          return (
            <button
              key={l.id}
              type="button"
              onClick={() => setLang(l.id as Lang)}
              className={cn(
                "relative flex flex-col items-center justify-center rounded-xl py-2.5 px-2 transition-all text-center select-none active:scale-95",
                active
                  ? "bg-[#D6FF3A] text-black font-extrabold shadow-[0_0_20px_rgba(214,255,58,0.45)] ring-2 ring-[#D6FF3A]"
                  : "bg-white/[0.04] text-zinc-300 border border-white/[0.06] hover:bg-white/[0.08] hover:text-white hover:border-emerald-500/30"
              )}
            >
              <span className="text-[13.5px] font-bold leading-tight">
                {l.id === "mr" ? "मराठी" : l.id === "hi" ? "हिन्दी" : "English"}
              </span>
              <span className={cn(
                "text-[10px] font-mono mt-0.5",
                active ? "text-emerald-950 font-bold" : "text-zinc-500"
              )}>
                {l.id === "mr" ? "Default" : l.id === "hi" ? "Hindi" : "Global"}
              </span>
              {active && (
                <span className="absolute -top-1 -right-1 flex h-2.5 w-2.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                  <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-500 border border-white" />
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

