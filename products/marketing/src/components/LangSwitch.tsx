import { useI18n } from "../i18n/context";
import { LANGS, type Lang } from "../i18n/types";
import { cn } from "../lib/cn";

export function LangSwitch({ className = "" }: { className?: string }) {
  const { lang, setLang } = useI18n();

  return (
    <div className={cn("relative inline-flex items-center rounded-full border border-[#DCE2D5] bg-white p-1 shadow-sm", className)} role="group" aria-label="Language">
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
                ? "bg-[#0B6B45] text-white shadow-sm"
                : "text-[#4E5E56] hover:text-[#0F1714] hover:bg-[#F2F5EE]"
            )}
          >
            {l.short}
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
    <div className={cn("rounded-2xl border border-[#E2E7DC] bg-white p-3 shadow-sm", className)}>
      <div className="flex items-center justify-between mb-2 px-1">
        <div className="flex items-center gap-1.5 text-[11px] font-mono text-[#415149]">
          <span className="text-[14px]">🌐</span>
          <span className="font-bold text-[#0F1714]">
            {isMr ? "भाषा निवडा" : isHi ? "भाषा चुनें" : "Choose Language"}
          </span>
        </div>
        <span className="badge-pill-emerald text-[9.5px] font-mono">
          <span className="h-1.5 w-1.5 rounded-full bg-[#0B6B45] animate-pulse" />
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
                  ? "bg-[#0B6B45] text-white font-bold shadow-sm"
                  : "bg-[#FAFBF8] text-[#3E4D45] border border-[#E2E7DC] hover:border-[#0B6B45]/40 hover:text-[#0F1714]"
              )}
            >
              <span className="text-[13.5px] font-bold leading-tight">
                {l.id === "mr" ? "मराठी" : l.id === "hi" ? "हिन्दी" : "English"}
              </span>
              <span className={cn(
                "text-[10px] font-mono mt-0.5",
                active ? "text-emerald-100 font-semibold" : "text-[#66756D]"
              )}>
                {l.id === "mr" ? "Default" : l.id === "hi" ? "Hindi" : "Global"}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

