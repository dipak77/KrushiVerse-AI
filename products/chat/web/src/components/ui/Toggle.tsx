
import { cn } from "../../lib/cn";
export function Toggle({ checked, onChange, label, description, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; description?: string; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        "group flex w-full items-center justify-between gap-4 rounded-[14px] border px-4 py-3.5 text-left transition-all duration-300",
        checked
          ? "border-[var(--theme-primary)]/25 bg-[var(--theme-primary)]/[0.06] hover:border-[var(--theme-primary)]/40 hover:bg-[var(--theme-primary)]/[0.09]"
          : "border-transparent bg-transparent hover:bg-[var(--theme-raised)]/60",
        disabled ? "opacity-50 pointer-events-none" : ""
      )}
    >
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2 text-[13.5px] font-semibold tracking-tight text-[var(--kv-ink)]">
          {checked && <span className="h-1.5 w-1.5 rounded-full bg-[var(--theme-primary)] shadow-[0_0_6px_var(--theme-primary-glow)]" />}
          {label}
        </div>
        {description && <div className="mt-1 text-[11.5px] leading-relaxed text-[var(--kv-ink-dim)] group-hover:text-[var(--kv-ink-soft)]">{description}</div>}
      </div>
      <span
        className={cn(
          "relative flex h-7 w-12 shrink-0 items-center rounded-full border p-0.5 transition-all duration-300",
          checked
            ? "border-[var(--theme-primary)]/40 bg-[var(--theme-primary)] shadow-[0_2px_10px_-2px_var(--theme-primary-glow)]"
            : "border-[var(--theme-line)] bg-[var(--theme-raised)]"
        )}
      >
        <span
          className={cn(
            "flex h-5 w-5 items-center justify-center rounded-full bg-white text-[10px] font-bold shadow-[0_2px_6px_rgba(15,23,20,0.2)] transition-all duration-300",
            checked ? "translate-x-5 text-[var(--theme-primary)]" : "translate-x-0 text-[var(--kv-ink-dim)]"
          )}
        />
      </span>
    </button>
  );
}
