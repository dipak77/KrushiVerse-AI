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
      {/* ─── STUDIO CERAMIC QR FRAME ─── */}
      <div className="relative group p-4 sm:p-6 rounded-[2rem] sm:rounded-[2.5rem] bg-white border border-[#DCE2D5] shadow-[0_16px_44px_-14px_rgba(15,23,20,0.12)] max-w-full">
        {/* Animated Radar Ring */}
        <div className="hidden sm:block pointer-events-none absolute -inset-3 rounded-[3rem] border border-dashed border-[#0B6B45]/25 animate-[spin_20s_linear_infinite]" />
        <div className="hidden sm:block pointer-events-none absolute -inset-5 rounded-[3.4rem] border border-dotted border-emerald-500/20 animate-[spin_30s_linear_infinite_reverse]" />

        {/* 4 Emerald Studio Viewfinder Brackets */}
        <div className="pointer-events-none absolute top-3 left-3 h-4 w-4 sm:h-5 sm:w-5 border-t-2 border-l-2 border-[#0B6B45] rounded-tl-lg" />
        <div className="pointer-events-none absolute top-3 right-3 h-4 w-4 sm:h-5 sm:w-5 border-t-2 border-r-2 border-[#0B6B45] rounded-tr-lg" />
        <div className="pointer-events-none absolute bottom-3 left-3 h-4 w-4 sm:h-5 sm:w-5 border-b-2 border-l-2 border-[#0B6B45] rounded-bl-lg" />
        <div className="pointer-events-none absolute bottom-3 right-3 h-4 w-4 sm:h-5 sm:w-5 border-b-2 border-r-2 border-[#0B6B45] rounded-br-lg" />

        {/* QR Code Canvas Frame */}
        <div className="relative overflow-hidden rounded-2xl bg-[#FAFBF8] p-2.5 sm:p-3 border border-[#E2E7DC] shadow-inner mx-auto">
          <div className="laser-scan-line" />

          <img
            src="/qr-code.png"
            alt="AI Krushi Mitra QR Code"
            width={size}
            height={size}
            className="block aspect-square max-w-[200px] sm:max-w-[240px] w-full h-auto rounded-xl object-contain transition-transform duration-300 group-hover:scale-[1.02]"
          />
        </div>

        {/* Live Scan Telemetry Subtext */}
        <div className="mt-3 sm:mt-4 flex items-center justify-between px-1 text-[10px] sm:text-[11px] font-mono">
          <span className="flex items-center gap-1.5 text-[#0B6B45]">
            <span className="h-2 w-2 rounded-full bg-[#0B6B45] animate-ping" />
            <span className="font-bold">SCAN WITH PHONE</span>
          </span>
          <span className="rounded-full bg-[#E8F4ED] border border-[#C6E0D0] px-2 py-0.5 text-[#0B6B45] font-bold text-[9px] sm:text-[10px]">
            chat.aikrushimitra.in
          </span>
        </div>
      </div>

      {/* Copy / Direct Action Bar */}
      <div className="mt-4 flex items-center gap-2">
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-full border border-[#DCE2D5] bg-white px-4 py-2 font-mono text-[12px] text-[#3E4D45] shadow-sm transition hover:border-[#0B6B45]/45 hover:text-[#0F1714]"
        >
          <span>{copied ? "✓ Copied!" : "🔗 Copy Chat Link"}</span>
        </button>
        <a
          href="/qr-code.png"
          download="AI-Krushi-Mitra-QR.png"
          className="inline-flex items-center gap-1.5 rounded-full border border-[#DCE2D5] bg-white px-4 py-2 font-mono text-[12px] text-[#3E4D45] shadow-sm transition hover:border-[#0B6B45]/45 hover:text-[#0F1714]"
        >
          <span>⬇ Save QR</span>
        </a>
      </div>
    </div>
  );
}
