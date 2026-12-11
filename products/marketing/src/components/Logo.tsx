export function BrandLogo({
  size = "md",
  showText = true,
  className = "",
  variant = "light",
}: {
  size?: "sm" | "md" | "lg" | "xl" | "responsive";
  showText?: boolean;
  className?: string;
  variant?: "light" | "dark";
}) {
  const isDark = variant === "dark";
  const isResponsive = size === "responsive";
  const dimensionMap = {
    sm: { box: 36, icon: 22, textTitle: "text-[14px]", textSub: "text-[9.5px]" },
    responsive: { box: 36, icon: 22, textTitle: "text-[14px] sm:text-[16px]", textSub: "text-[9px] sm:text-[10.5px]" },
    md: { box: 44, icon: 26, textTitle: "text-[16px]", textSub: "text-[10.5px]" },
    lg: { box: 56, icon: 34, textTitle: "text-[19px]", textSub: "text-[11.5px]" },
    xl: { box: 76, icon: 48, textTitle: "text-[26px]", textSub: "text-[13px]" },
  };

  const { box, icon, textTitle, textSub } = dimensionMap[size];

  return (
    <div className={`group inline-flex items-center ${isResponsive ? "gap-2 sm:gap-3" : "gap-3"} select-none ${className}`}>
      {/* ─── ICON EMBLEM ─── */}
      <div className="relative flex items-center justify-center shrink-0">
        {/* Soft Botanical Aura */}
        <div
          className={`absolute -inset-1.5 rounded-2xl blur-md transition-all duration-500 ${
            isDark
              ? "bg-gradient-to-tr from-[#4ADE80]/30 via-[#22C55E]/20 to-[#A3E635]/20 opacity-80 group-hover:opacity-100"
              : "bg-gradient-to-tr from-[#0B6B45]/20 via-emerald-400/20 to-teal-300/15 opacity-75 group-hover:opacity-100"
          }`}
        />

        {/* Outer Emerald Precision Shield */}
        <div
          style={isResponsive ? undefined : { width: `${box}px`, height: `${box}px` }}
          className={`relative flex items-center justify-center rounded-2xl border transition-all duration-300 ${
            isDark
              ? "border-emerald-400/35 bg-gradient-to-br from-[#0F3F24] via-[#0A2D19] to-[#061D10] shadow-[0_6px_20px_-4px_rgba(74,222,128,0.28),inset_0_1px_0_rgba(255,255,255,0.14)] group-hover:border-[#4ADE80]/60 group-hover:shadow-[0_10px_26px_-4px_rgba(74,222,128,0.4)]"
              : "border-[#BBDAC8] bg-gradient-to-br from-[#FFFFFF] via-[#F3FAF6] to-[#E3F3EA] shadow-[0_6px_18px_-6px_rgba(11,107,69,0.22),inset_0_1px_0_rgba(255,255,255,0.95)] group-hover:border-[#0B6B45] group-hover:shadow-[0_10px_24px_-6px_rgba(11,107,69,0.3)]"
          } ${isResponsive ? "w-[36px] h-[36px] sm:w-[44px] sm:h-[44px]" : ""}`}
        >
          {/* Master Vector Neural-Leaf SVG */}
          <svg
            width={isResponsive ? undefined : icon}
            height={isResponsive ? undefined : icon}
            viewBox="0 0 48 48"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            className={`transition-transform duration-300 group-hover:scale-105 ${
              isResponsive ? "w-[22px] h-[22px] sm:w-[26px] sm:h-[26px]" : ""
            }`}
          >
            <defs>
              {/* Primary Leaf Emerald Gradient */}
              <linearGradient id="leafGradPrimary" x1="4" y1="44" x2="40" y2="8" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#059669" />
                <stop offset="45%" stopColor="#00E55B" />
                <stop offset="100%" stopColor="#D6FF3A" />
              </linearGradient>

              {/* Secondary Petal Shimmer */}
              <linearGradient id="leafGradSecondary" x1="12" y1="40" x2="36" y2="12" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#047857" stopOpacity="0.8" />
                <stop offset="60%" stopColor="#10B981" stopOpacity="0.9" />
                <stop offset="100%" stopColor="#6EE7B7" />
              </linearGradient>

              {/* Neural Circuit Gradient */}
              <linearGradient id="neuralGrad" x1="10" y1="38" x2="38" y2="10" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#F59E0B" />
                <stop offset="50%" stopColor="#D6FF3A" />
                <stop offset="100%" stopColor="#FFFFFF" />
              </linearGradient>

              {/* Core Star Drop Glow */}
              <filter id="coreGlow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="1.2" result="blur" />
                <feComposite in="SourceGraphic" in2="blur" operator="over" />
              </filter>
            </defs>

            {/* Left Biomorphic Leaf Petal */}
            <path
              d="M24 44C24 44 8 36 6 22C4 8 20 4 24 4C24 4 16 16 18 28C19.5 37 24 44 24 44Z"
              fill="url(#leafGradSecondary)"
              opacity="0.85"
            />

            {/* Right Ascending Main Apex Leaf */}
            <path
              d="M24 44C24 44 40 36 42 20C44 6 26 4 24 4C24 4 30 16 28 28C26.5 37 24 44 24 44Z"
              fill="url(#leafGradPrimary)"
            />

            {/* Inner Neural Circuit Stem Line */}
            <path
              d="M24 42V26M24 26L16 18M24 26L32 18M24 16V6"
              stroke="url(#neuralGrad)"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
              opacity="0.95"
            />

            {/* Neural Synapse Nodes */}
            <circle cx="16" cy="18" r="2.2" fill="#D6FF3A" filter="url(#coreGlow)" />
            <circle cx="32" cy="18" r="2.2" fill="#00E55B" filter="url(#coreGlow)" />
            <circle cx="24" cy="6" r="2.4" fill="#FFFFFF" filter="url(#coreGlow)" />

            {/* Central Diamond Nucleus Spark */}
            <path
              d="M24 22L26 26L24 30L22 26Z"
              fill="#F59E0B"
              filter="url(#coreGlow)"
            />
          </svg>

          {/* Corner Status Beacon */}
          <span className="absolute -top-1 -right-1 flex h-3 w-3">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
            <span
              className={`relative inline-flex rounded-full h-3 w-3 border-2 ${
                isDark ? "bg-[#4ADE80] border-[#062213]" : "bg-[#0B6B45] border-[#FAFBF8]"
              }`}
            />
          </span>
        </div>
      </div>

      {/* ─── TYPOGRAPHY BRAND WORDMARK ─── */}
      {showText && (
        <div className="flex flex-col text-left min-w-0">
          <div className="flex items-center gap-1.5">
            {isDark ? (
              <span className={`font-display font-extrabold tracking-tight ${textTitle} text-white transition-all duration-300 truncate`}>
                <span className="text-[#4ADE80]">AI</span> KRUSHI MITRA
              </span>
            ) : (
              <span className={`font-display font-extrabold tracking-tight ${textTitle} bg-gradient-to-r from-[#0F1714] via-[#123828] to-[#0B6B45] bg-clip-text text-transparent group-hover:from-[#0B6B45] group-hover:via-[#059669] group-hover:to-[#0D9488] transition-all duration-300 truncate`}>
                AI KRUSHI MITRA
              </span>
            )}
            <span
              className={`hidden sm:inline-flex rounded-full px-1.5 py-0.5 text-[9px] font-bold tracking-wider uppercase shadow-sm ${
                isDark
                  ? "bg-[#4ADE80]/15 text-[#4ADE80] border border-[#4ADE80]/30"
                  : "bg-gradient-to-r from-[#0B6B45] via-[#059669] to-[#0D9488] text-white"
              }`}
            >
              V2.0
            </span>
          </div>

          <div className={`flex items-center gap-1.5 font-mono ${textSub} transition truncate ${isDark ? "text-emerald-200/75" : "text-[#66756D]"}`}>
            <span className={`font-semibold shrink-0 ${isDark ? "text-[#4ADE80]" : "text-[#0B6B45]"}`}>DipTech AI</span>
            <span className={`hidden sm:inline ${isDark ? "text-emerald-300/35" : "text-[#C8D1BE]"}`}>•</span>
            <span className={`hidden sm:inline truncate ${isDark ? "text-emerald-200/75" : "text-[#4E5E56]"}`}>18.12M Edge Intelligence</span>
          </div>
        </div>
      )}
    </div>

  );
}
