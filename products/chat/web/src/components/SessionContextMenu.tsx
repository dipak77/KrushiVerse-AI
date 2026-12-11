import { useEffect, useRef } from "react";
import { cn } from "../lib/cn";
export function SessionContextMenu({ open, x, y, onClose, onRename, onDelete, onDuplicate }: { open: boolean; x: number; y: number; onClose: () => void; onRename: () => void; onDelete: () => void; onDuplicate: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const onDoc = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) onClose(); }; window.addEventListener("mousedown", onDoc); return () => window.removeEventListener("mousedown", onDoc); }, [open, onClose]);
  if (!open) return null;
  const items = [{ label: "Rename", icon: "✏️", fn: onRename }, { label: "Duplicate", icon: "📋", fn: onDuplicate }, { label: "Delete", icon: "🗑️", fn: onDelete, danger: true }];
  return (
    <div ref={ref} style={{ left: Math.min(x, window.innerWidth - 200), top: Math.min(y, window.innerHeight - 160) }} className="fixed z-[90] min-w-[180px] overflow-hidden rounded-[14px] border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] py-1.5 shadow-xl backdrop-blur-[24px]">
      {items.map((it) => (
        <button key={it.label} type="button" onClick={() => { it.fn(); onClose(); }} className={cn("group flex w-full items-center gap-3 px-3.5 py-2.5 text-left text-[13px] font-medium transition-all", it.danger ? "text-rose-600 hover:bg-rose-500/10" : "text-[var(--kv-ink-soft)] hover:bg-[var(--theme-raised)] hover:text-[var(--kv-ink)]")}>
          <span className="flex h-6 w-6 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[12px] transition-all group-hover:border-[var(--theme-primary)]/40">{it.icon}</span>{it.label}
        </button>
      ))}
    </div>
  );
}
