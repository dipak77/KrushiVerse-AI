export function ThinkingBar({ active }: { active: boolean }) {
  if (!active) return null;
  return (
    <div className="relative z-20 overflow-hidden border-b border-emerald-500/25 bg-[#061208]">
      <div className="smoke-layer absolute inset-0 opacity-70" />
      <div className="relative z-10 mx-auto max-w-3xl space-y-2 px-4 py-2.5">
        <div className="flex items-center justify-between text-[11px] font-bold">
          <span className="flex items-center gap-2 text-emerald-300">
            <span className="live-dot h-2 w-2 rounded-full bg-emerald-400" />
            <span>🧠 KrushiVerse AI · reasoning step-by-step…</span>
          </span>
          <span className="font-mono text-emerald-400/90 animate-pulse">Neural / multi-agent path</span>
        </div>
        <div className="laser-track">
          <div className="laser-beam" />
        </div>
      </div>
    </div>
  );
}
