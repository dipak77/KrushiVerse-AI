
export function SelectRow({ label, description, value, options, onChange }: { label: string; description?: string; value: string; options: { value: string; label: string }[]; onChange: (v: string) => void }) {
  const selectId = `sel_${label.replace(/[^a-zA-Z0-9]/g, "_").toLowerCase()}`;
  return (
    <div className="group flex items-center justify-between gap-4 rounded-[14px] border border-transparent px-4 py-3.5 transition-all duration-300 hover:bg-[var(--theme-raised)]/50">
      <div className="min-w-0 flex-1">
        <label htmlFor={selectId} className="text-[13.5px] font-semibold tracking-tight text-[var(--kv-ink)]">{label}</label>
        {description && <div id={`${selectId}_desc`} className="mt-1 text-[11.5px] leading-relaxed text-[var(--kv-ink-dim)]">{description}</div>}
      </div>
      <div className="relative shrink-0">
        <select
          id={selectId}
          aria-describedby={description ? `${selectId}_desc` : undefined}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="h-9 appearance-none rounded-full border border-[var(--theme-line)] bg-[var(--kv-menu-bg)] px-4 pr-8 text-[12px] font-semibold text-[var(--kv-ink)] shadow-sm outline-none transition-all hover:border-[var(--theme-primary)]/40 focus:border-[var(--theme-primary)]"
        >
          {options.map((o) => (
            <option key={o.value} value={o.value} className="bg-[var(--theme-surface)] text-[var(--kv-ink)]">
              {o.label}
            </option>
          ))}
        </select>
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[10px] text-[var(--kv-ink-dim)]" aria-hidden>▾</span>
      </div>
    </div>
  );
}
