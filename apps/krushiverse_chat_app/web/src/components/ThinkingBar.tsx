export function ThinkingBar({
  active,
  cropPestAnimation = true,
  language = "mr",
}: {
  active: boolean;
  cropPestAnimation?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
}) {
  if (!active) return null;
  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";

  const pestText =
    langKey === "hi"
      ? "फसल कीट (Crop Pests / Ali) एवं स्प्रे विश्लेषण जारी है…"
      : langKey === "en"
      ? "Analyzing Crop Pests (Ali) & Agronomic Advisory…"
      : "पिकावरील अळी (Crop Pests / Ali) व कीड विश्लेषण सुरू आहे…";

  return (
    <div className="relative z-20 overflow-hidden border-b border-[#D6FF3A]/15 bg-[rgba(6,16,8,0.85)] backdrop-blur-[24px] backdrop-saturate-[160%]">
      <div className="pointer-events-none absolute inset-0">
        <div className="smoke-layer absolute inset-0 opacity-40" />
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-[#D6FF3A]/[0.05] to-transparent" />
      </div>
      <div className="relative z-10 mx-auto max-w-[760px] space-y-2.5 px-4 py-3 sm:px-6 sm:py-3.5">
        <div className="flex items-center justify-between gap-3">
          <span className="flex min-w-0 items-center gap-2.5 text-[12px] font-semibold tracking-wide">
            <span className="relative flex h-2 w-2">
              <span className="live-dot absolute inline-flex h-full w-full rounded-full bg-[#D6FF3A] opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-[#D6FF3A] shadow-[0_0_8px_rgba(214,255,58,0.6)]" />
            </span>
            <span className="brand-text truncate">Krushi Mitra • reasoning • multi-agent</span>
          </span>
          <span className="hidden shrink-0 items-center gap-1.5 rounded-full border border-emerald-500/15 bg-emerald-500/10 px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-wider text-emerald-400 backdrop-blur-xl sm:inline-flex">
            <span className="h-1 w-1 animate-pulse rounded-full bg-emerald-400" />
            edge neural
          </span>
        </div>

        {cropPestAnimation && (
          <div className="flex items-center justify-between gap-3 pt-0.5">
            <div className="pest-wave-container">
              <div className="pest-avatar">
                <span className="pest-caterpillar">🐛</span>
              </div>
              <span className="truncate text-[12px] font-bold tracking-tight text-zinc-100 animate-pulse sm:text-[13px]">
                {pestText}
              </span>
            </div>
            <span className="hidden font-mono text-[10px] font-medium text-[#D6FF3A]/70 sm:inline-block">
              Pest Advisory Live
            </span>
          </div>
        )}

        <div className="laser-track relative h-[2px] overflow-hidden rounded-full bg-white/[0.06]">
          <div className="laser-beam absolute inset-y-0 w-[45%] bg-gradient-to-r from-transparent via-[#D6FF3A] to-[#D6FF3A] shadow-[0_0_16px_rgba(214,255,58,0.8),0_0_32px_rgba(214,255,58,0.4)]" />
        </div>
      </div>
    </div>
  );
}
