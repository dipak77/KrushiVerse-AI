export function BrandLogo({
  size = "md",
  showText = true,
  className = "",
}: {
  size?: "sm" | "md" | "lg";
  showText?: boolean;
  className?: string;
}) {
  const sizeMap = {
    sm: { box: 30, icon: 16, title: "text-[13.5px]", sub: "text-[10px]" },
    md: { box: 36, icon: 20, title: "text-[14.5px]", sub: "text-[11px]" },
    lg: { box: 44, icon: 24, title: "text-[16.5px]", sub: "text-[12px]" },
  };

  const { box, icon, title, sub } = sizeMap[size];

  return (
    <div className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      {/* ─── SLEEK MINIMALIST LEAF EMBLEM ─── */}
      <div
        style={{ width: `${box}px`, height: `${box}px` }}
        className="flex items-center justify-center rounded-xl bg-zinc-900 border border-white/[0.1] text-emerald-400 shadow-sm transition-colors group-hover:border-white/20"
      >
        <svg
          width={icon}
          height={icon}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="text-emerald-400"
        >
          {/* Symmetrical Minimalist Geometric Sprout/Leaf */}
          <path d="M12 22V12" />
          <path d="M12 12C12 7 7 4 2 4C2 9 5 14 12 14" />
          <path d="M12 12C12 7 17 4 22 4C22 9 19 14 12 14" />
        </svg>
      </div>

      {/* ─── CRISP LINEAR-STYLE WORDMARK ─── */}
      {showText && (
        <div className="flex flex-col text-left">
          <div className="flex items-center gap-1.5 leading-none">
            <span className={`font-semibold tracking-tight ${title} text-white`}>
              AI Krushi Mitra
            </span>
            <span className="rounded bg-emerald-500/10 border border-emerald-500/20 px-1 py-0.2 text-[9px] font-mono font-medium text-emerald-400">
              v2.0
            </span>
          </div>
          <span className={`mt-1 font-mono ${sub} text-zinc-500`}>
            by DipTech AI
          </span>
        </div>
      )}
    </div>
  );
}
