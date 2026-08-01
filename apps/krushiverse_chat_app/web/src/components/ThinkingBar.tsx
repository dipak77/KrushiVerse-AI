export function ThinkingBar({ active }: { active: boolean }) {
  if (!active) return null;
  return (
    <div className="relative z-20 overflow-hidden border-b border-emerald-500/15 bg-[#050b07]/90 backdrop-blur-md">
      <div className="smoke-layer absolute inset-0 opacity-50" />
      <div className="relative z-10 mx-auto max-w-[720px] space-y-1.5 px-3 py-2 sm:px-5 sm:py-2.5">
        <div className="flex items-center justify-between gap-3 text-[11px] font-medium">
          <span className="flex min-w-0 items-center gap-2 text-emerald-300/95">
            <span className="live-dot h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
            <span className="truncate">Krushi Mitra · reasoning…</span>
          </span>
          <span className="hidden shrink-0 font-mono text-[10px] text-emerald-400/70 sm:inline">
            multi-agent
          </span>
        </div>
        <div className="laser-track h-1">
          <div className="laser-beam" />
        </div>
      </div>
    </div>
  );
}
