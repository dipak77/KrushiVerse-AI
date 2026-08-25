
import { cn } from "../../lib/cn";
export function Toggle({ checked, onChange, label, description, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; description?: string; disabled?: boolean }) {
  return (
    <button type="button" role="switch" aria-checked={checked} disabled={disabled} onClick={() => onChange(!checked)} className={cn("group flex w-full items-center justify-between gap-4 rounded-[14px] border px-4 py-3.5 text-left transition-all duration-300", checked ? "border-[#D6FF3A]/15 bg-gradient-to-br from-[#D6FF3A]/[0.06] to-emerald-500/[0.04] hover:border-[#D6FF3A]/25 hover:from-[#D6FF3A]/[0.08] hover:to-emerald-500/[0.06]" : "border-white/[0.04] bg-transparent hover:border-white/[0.08] hover:bg-white/[0.03]", disabled ? "opacity-50 pointer-events-none" : "")}>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2 text-[13.5px] font-semibold tracking-tight text-zinc-100 group-hover:text-white">{checked && <span className="h-1 w-1 rounded-full bg-[#D6FF3A] shadow-[0_0_6px_rgba(214,255,58,0.5)]" />}{label}</div>
        {description && <div className="mt-1 text-[11.5px] leading-relaxed text-zinc-500 group-hover:text-zinc-400">{description}</div>}
      </div>
      <span className={cn("relative flex h-7 w-12 shrink-0 items-center rounded-full border p-0.5 transition-all duration-300 backdrop-blur-xl", checked ? "border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A] to-[#a3c534] shadow-[0_0_0_1px_rgba(214,255,58,0.15)_inset,0_0_16px_-4px_rgba(214,255,58,0.5)]" : "border-white/[0.08] bg-white/[0.06] shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]")}>
        <span className={cn("flex h-5 w-5 items-center justify-center rounded-full bg-white text-[10px] font-bold shadow-[0_2px_8px_-2px_rgba(0,0,0,0.4),0_1px_0_0_rgba(255,255,255,0.8)_inset] transition-all duration-300", checked ? "translate-x-5 text-black" : "translate-x-0 text-zinc-500")} />
      </span>
    </button>
  );
}
