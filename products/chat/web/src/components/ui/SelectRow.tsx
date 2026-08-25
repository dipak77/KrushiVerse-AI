
export function SelectRow({ label, description, value, options, onChange }: { label: string; description?: string; value: string; options: { value: string; label: string }[]; onChange: (v: string) => void }) {
  const selectId = `sel_${label.replace(/[^a-zA-Z0-9]/g, "_").toLowerCase()}`;
  return (
    <div className="group flex items-center justify-between gap-4 rounded-[14px] border border-white/[0.04] px-4 py-3.5 transition-all duration-300 hover:border-white/[0.08] hover:bg-white/[0.03]">
      <div className="min-w-0 flex-1">
        <label htmlFor={selectId} className="text-[13.5px] font-semibold tracking-tight text-zinc-100 group-hover:text-white">{label}</label>
        {description && <div id={`${selectId}_desc`} className="mt-1 text-[11.5px] leading-relaxed text-zinc-500">{description}</div>}
      </div>
      <div className="relative shrink-0">
        <select id={selectId} aria-describedby={description ? `${selectId}_desc` : undefined} value={value} onChange={(e) => onChange(e.target.value)} className="h-9 appearance-none rounded-full border border-white/[0.08] bg-[rgba(0,0,0,0.3)] px-4 pr-8 text-[12px] font-semibold text-zinc-200 outline-none backdrop-blur-xl transition-all hover:border-white/[0.12] hover:bg-black/40 focus:border-[#D6FF3A]/30 focus:bg-black/50 focus:shadow-[0_0_0_1px_rgba(214,255,58,0.1)_inset]">
          {options.map((o) => (<option key={o.value} value={o.value} className="bg-zinc-900 text-zinc-200">{o.label}</option>))}
        </select>
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[10px] text-zinc-500" aria-hidden>▾</span>
      </div>
    </div>
  );
}
