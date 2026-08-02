import { useEffect, useRef } from "react";
import { cn } from "../lib/cn";
export function SessionContextMenu({ open, x, y, onClose, onRename, onDelete, onDuplicate }: { open: boolean; x: number; y: number; onClose: () => void; onRename: () => void; onDelete: () => void; onDuplicate: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const onDoc = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) onClose(); }; window.addEventListener("mousedown", onDoc); return () => window.removeEventListener("mousedown", onDoc); }, [open, onClose]);
  if (!open) return null;
  const items = [{ label: "Rename", icon: "✏️", fn: onRename }, { label: "Duplicate", icon: "📋", fn: onDuplicate }, { label: "Delete", icon: "🗑️", fn: onDelete, danger: true }];
  return (
    <div ref={ref} style={{ left: Math.min(x, window.innerWidth - 200), top: Math.min(y, window.innerHeight - 160) }} className="fixed z-[90] min-w-[180px] overflow-hidden rounded-[14px] border border-white/[0.08] bg-[rgba(12,16,14,0.94)] py-1.5 shadow-[0_16px_40px_-12px_rgba(0,0,0,0.7),0_0_0_1px_rgba(255,255,255,0.06)_inset] backdrop-blur-[24px] backdrop-saturate-[160%]">
      {items.map((it) => (
        <button key={it.label} type="button" onClick={() => { it.fn(); onClose(); }} className={cn("group flex w-full items-center gap-3 px-3.5 py-2.5 text-left text-[13px] font-medium transition-all", it.danger ? "text-red-300 hover:bg-red-500/10 hover:text-red-200" : "text-zinc-300 hover:bg-white/[0.06] hover:text-white")}>
          <span className="flex h-6 w-6 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-[12px] backdrop-blur-xl transition-all group-hover:border-white/[0.1] group-hover:bg-white/[0.08]">{it.icon}</span>{it.label}
        </button>
      ))}
    </div>
  );
}
