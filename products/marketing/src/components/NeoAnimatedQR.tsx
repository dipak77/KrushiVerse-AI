import { useState } from "react";
import { CHAT_URL } from "../lib/config";

export function NeoAnimatedQR({
  className = "",
  size = 240,
}: {
  className?: string;
  size?: number;
}) {
  const [copied, setCopied] = useState(false);
  const targetUrl = CHAT_URL || "https://chat.aikrushimitra.in";

  const handleCopy = () => {
    navigator.clipboard.writeText(targetUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2400);
  };

  return (
    <div className={`relative flex flex-col items-center select-none max-w-full overflow-hidden sm:overflow-visible px-2 ${className}`}>
      {/* ─── NEO CYBER CONTAINER WITH ROTATING RADAR ORBIT ─── */}
      <div className="relative group p-4 sm:p-6 rounded-[2rem] sm:rounded-[2.5rem] bg-gradient-to-b from-[#0e1d12] via-[#061008] to-[#020503] border border-emerald-500/30 shadow-[0_0_50px_rgba(0,201,80,0.18),inset_0_1px_0_rgba(255,255,255,0.12)] max-w-full">
        {/* Animated Rotating Radar Energy Ring - hidden on narrow mobile to avoid layout stretch */}
        <div className="hidden sm:block pointer-events-none absolute -inset-3 rounded-[3rem] border border-dashed border-emerald-400/25 animate-[spin_20s_linear_infinite]" />
        <div className="hidden sm:block pointer-events-none absolute -inset-5 rounded-[3.4rem] border border-dotted border-[#D6FF3A]/20 animate-[spin_30s_linear_infinite_reverse]" />

        {/* 4 Neon Cyber Corner Viewfinder Brackets */}
        <div className="pointer-events-none absolute top-3 left-3 h-4 w-4 sm:h-5 sm:w-5 border-t-2 border-l-2 border-[#D6FF3A] rounded-tl-lg shadow-[0_0_8px_#D6FF3A]" />
        <div className="pointer-events-none absolute top-3 right-3 h-4 w-4 sm:h-5 sm:w-5 border-t-2 border-r-2 border-[#D6FF3A] rounded-tr-lg shadow-[0_0_8px_#D6FF3A]" />
        <div className="pointer-events-none absolute bottom-3 left-3 h-4 w-4 sm:h-5 sm:w-5 border-b-2 border-l-2 border-[#D6FF3A] rounded-bl-lg shadow-[0_0_8px_#D6FF3A]" />
        <div className="pointer-events-none absolute bottom-3 right-3 h-4 w-4 sm:h-5 sm:w-5 border-b-2 border-r-2 border-[#D6FF3A] rounded-br-lg shadow-[0_0_8px_#D6FF3A]" />

        {/* QR Code Canvas Frame */}
        <div className="relative overflow-hidden rounded-2xl bg-white p-2.5 sm:p-3 border border-emerald-500/30 shadow-[0_0_30px_rgba(0,201,80,0.25)] mx-auto">
          {/* Active Laser Scan Beam Traversing QR */}
          <div className="laser-scan-line" />

          {/* Official AI Krushi Mitra QR Image */}
          <img
            src="/qr-code.png"
            alt="AI Krushi Mitra Chat QR Code"
            width={size}
            height={size}
            className="block aspect-square max-w-[200px] sm:max-w-[240px] w-full h-auto rounded-xl object-contain transition-transform duration-300 group-hover:scale-[1.02]"
          />
        </div>

        {/* Live Scan Telemetry Subtext */}
        <div className="mt-3 sm:mt-4 flex items-center justify-between px-1 text-[10px] sm:text-[11px] font-mono">
          <span className="flex items-center gap-1.5 text-emerald-400">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-ping" />
            <span className="font-bold">SCAN WITH PHONE</span>
          </span>
          <span className="rounded-full bg-emerald-500/15 border border-emerald-500/20 px-2 py-0.5 text-emerald-300 font-bold text-[9px] sm:text-[10px]">
            chat.aikrushimitra.in
          </span>
        </div>
      </div>


      {/* Copy / Direct Action Bar */}
      <div className="mt-4 flex items-center gap-2">
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.03] px-4 py-2 font-mono text-[12px] text-zinc-300 backdrop-blur transition hover:border-emerald-500/40 hover:bg-emerald-500/10 hover:text-white"
        >
          <span>{copied ? "✓ Copied!" : "🔗 Copy Chat Link"}</span>
        </button>
        <a
          href="/qr-code.png"
          download="AI-Krushi-Mitra-QR.png"
          className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.03] px-4 py-2 font-mono text-[12px] text-zinc-300 backdrop-blur transition hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-white"
        >
          <span>⬇ Save QR</span>
        </a>
      </div>
    </div>
  );
}
