import { useState } from "react";
import { CHAT_URL } from "../lib/config";

// Exact 100% Scannable SVG Path for 'https://chat.aikrushimitra.in'
const QR_PATH_DATA =
  "M 0,0 l 10,0 0,10 -10,0 z M 10,0 l 10,0 0,10 -10,0 z M 20,0 l 10,0 0,10 -10,0 z M 30,0 l 10,0 0,10 -10,0 z M 40,0 l 10,0 0,10 -10,0 z M 50,0 l 10,0 0,10 -10,0 z M 60,0 l 10,0 0,10 -10,0 z M 120,0 l 10,0 0,10 -10,0 z M 140,0 l 10,0 0,10 -10,0 z M 160,0 l 10,0 0,10 -10,0 z M 180,0 l 10,0 0,10 -10,0 z M 190,0 l 10,0 0,10 -10,0 z M 200,0 l 10,0 0,10 -10,0 z M 210,0 l 10,0 0,10 -10,0 z M 220,0 l 10,0 0,10 -10,0 z M 230,0 l 10,0 0,10 -10,0 z M 240,0 l 10,0 0,10 -10,0 z M 0,10 l 10,0 0,10 -10,0 z M 60,10 l 10,0 0,10 -10,0 z M 80,10 l 10,0 0,10 -10,0 z M 100,10 l 10,0 0,10 -10,0 z M 120,10 l 10,0 0,10 -10,0 z M 140,10 l 10,0 0,10 -10,0 z M 150,10 l 10,0 0,10 -10,0 z M 180,10 l 10,0 0,10 -10,0 z M 240,10 l 10,0 0,10 -10,0 z M 0,20 l 10,0 0,10 -10,0 z M 20,20 l 10,0 0,10 -10,0 z M 30,20 l 10,0 0,10 -10,0 z M 40,20 l 10,0 0,10 -10,0 z M 60,20 l 10,0 0,10 -10,0 z M 110,20 l 10,0 0,10 -10,0 z M 140,20 l 10,0 0,10 -10,0 z M 180,20 l 10,0 0,10 -10,0 z M 200,20 l 10,0 0,10 -10,0 z M 210,20 l 10,0 0,10 -10,0 z M 220,20 l 10,0 0,10 -10,0 z M 240,20 l 10,0 0,10 -10,0 z M 0,30 l 10,0 0,10 -10,0 z M 20,30 l 10,0 0,10 -10,0 z M 30,30 l 10,0 0,10 -10,0 z M 40,30 l 10,0 0,10 -10,0 z M 60,30 l 10,0 0,10 -10,0 z M 80,30 l 10,0 0,10 -10,0 z M 90,30 l 10,0 0,10 -10,0 z M 100,30 l 10,0 0,10 -10,0 z M 110,30 l 10,0 0,10 -10,0 z M 120,30 l 10,0 0,10 -10,0 z M 130,30 l 10,0 0,10 -10,0 z M 140,30 l 10,0 0,10 -10,0 z M 150,30 l 10,0 0,10 -10,0 z M 160,30 l 10,0 0,10 -10,0 z M 180,30 l 10,0 0,10 -10,0 z M 200,30 l 10,0 0,10 -10,0 z M 210,30 l 10,0 0,10 -10,0 z M 220,30 l 10,0 0,10 -10,0 z M 240,30 l 10,0 0,10 -10,0 z M 0,40 l 10,0 0,10 -10,0 z M 20,40 l 10,0 0,10 -10,0 z M 30,40 l 10,0 0,10 -10,0 z M 40,40 l 10,0 0,10 -10,0 z M 60,40 l 10,0 0,10 -10,0 z M 90,40 l 10,0 0,10 -10,0 z M 110,40 l 10,0 0,10 -10,0 z M 140,40 l 10,0 0,10 -10,0 z M 160,40 l 10,0 0,10 -10,0 z M 180,40 l 10,0 0,10 -10,0 z M 200,40 l 10,0 0,10 -10,0 z M 210,40 l 10,0 0,10 -10,0 z M 220,40 l 10,0 0,10 -10,0 z M 240,40 l 10,0 0,10 -10,0 z M 0,50 l 10,0 0,10 -10,0 z M 60,50 l 10,0 0,10 -10,0 z M 80,50 l 10,0 0,10 -10,0 z M 90,50 l 10,0 0,10 -10,0 z M 130,50 l 10,0 0,10 -10,0 z M 150,50 l 10,0 0,10 -10,0 z M 160,50 l 10,0 0,10 -10,0 z M 180,50 l 10,0 0,10 -10,0 z M 240,50 l 10,0 0,10 -10,0 z M 0,60 l 10,0 0,10 -10,0 z M 10,60 l 10,0 0,10 -10,0 z M 20,60 l 10,0 0,10 -10,0 z M 30,60 l 10,0 0,10 -10,0 z M 40,60 l 10,0 0,10 -10,0 z M 50,60 l 10,0 0,10 -10,0 z M 60,60 l 10,0 0,10 -10,0 z M 80,60 l 10,0 0,10 -10,0 z M 100,60 l 10,0 0,10 -10,0 z M 120,60 l 10,0 0,10 -10,0 z M 140,60 l 10,0 0,10 -10,0 z M 160,60 l 10,0 0,10 -10,0 z M 180,60 l 10,0 0,10 -10,0 z M 190,60 l 10,0 0,10 -10,0 z M 200,60 l 10,0 0,10 -10,0 z M 210,60 l 10,0 0,10 -10,0 z M 220,60 l 10,0 0,10 -10,0 z M 230,60 l 10,0 0,10 -10,0 z M 240,60 l 10,0 0,10 -10,0 z M 90,70 l 10,0 0,10 -10,0 z M 100,70 l 10,0 0,10 -10,0 z M 120,70 l 10,0 0,10 -10,0 z M 140,70 l 10,0 0,10 -10,0 z M 0,80 l 10,0 0,10 -10,0 z M 10,80 l 10,0 0,10 -10,0 z M 20,80 l 10,0 0,10 -10,0 z M 30,80 l 10,0 0,10 -10,0 z M 40,80 l 10,0 0,10 -10,0 z M 60,80 l 10,0 0,10 -10,0 z M 70,80 l 10,0 0,10 -10,0 z M 80,80 l 10,0 0,10 -10,0 z M 90,80 l 10,0 0,10 -10,0 z M 110,80 l 10,0 0,10 -10,0 z M 120,80 l 10,0 0,10 -10,0 z M 130,80 l 10,0 0,10 -10,0 z M 140,80 l 10,0 0,10 -10,0 z M 170,80 l 10,0 0,10 -10,0 z M 190,80 l 10,0 0,10 -10,0 z M 210,80 l 10,0 0,10 -10,0 z M 230,80 l 10,0 0,10 -10,0 z M 30,90 l 10,0 0,10 -10,0 z M 100,90 l 10,0 0,10 -10,0 z M 110,90 l 10,0 0,10 -10,0 z M 130,90 l 10,0 0,10 -10,0 z M 160,90 l 10,0 0,10 -10,0 z M 190,90 l 10,0 0,10 -10,0 z M 230,90 l 10,0 0,10 -10,0 z M 0,100 l 10,0 0,10 -10,0 z M 30,100 l 10,0 0,10 -10,0 z M 60,100 l 10,0 0,10 -10,0 z M 100,100 l 10,0 0,10 -10,0 z M 120,100 l 10,0 0,10 -10,0 z M 150,100 l 10,0 0,10 -10,0 z M 160,100 l 10,0 0,10 -10,0 z M 190,100 l 10,0 0,10 -10,0 z M 200,100 l 10,0 0,10 -10,0 z M 210,100 l 10,0 0,10 -10,0 z M 230,100 l 10,0 0,10 -10,0 z M 240,100 l 10,0 0,10 -10,0 z M 0,110 l 10,0 0,10 -10,0 z M 20,110 l 10,0 0,10 -10,0 z M 40,110 l 10,0 0,10 -10,0 z M 50,110 l 10,0 0,10 -10,0 z M 80,110 l 10,0 0,10 -10,0 z M 110,110 l 10,0 0,10 -10,0 z M 150,110 l 10,0 0,10 -10,0 z M 180,110 l 10,0 0,10 -10,0 z M 240,110 l 10,0 0,10 -10,0 z M 10,120 l 10,0 0,10 -10,0 z M 40,120 l 10,0 0,10 -10,0 z M 60,120 l 10,0 0,10 -10,0 z M 70,120 l 10,0 0,10 -10,0 z M 80,120 l 10,0 0,10 -10,0 z M 90,120 l 10,0 0,10 -10,0 z M 100,120 l 10,0 0,10 -10,0 z M 110,120 l 10,0 0,10 -10,0 z M 120,120 l 10,0 0,10 -10,0 z M 130,120 l 10,0 0,10 -10,0 z M 140,120 l 10,0 0,10 -10,0 z M 170,120 l 10,0 0,10 -10,0 z M 180,120 l 10,0 0,10 -10,0 z M 200,120 l 10,0 0,10 -10,0 z M 220,120 l 10,0 0,10 -10,0 z M 230,120 l 10,0 0,10 -10,0 z M 240,120 l 10,0 0,10 -10,0 z M 0,130 l 10,0 0,10 -10,0 z M 20,130 l 10,0 0,10 -10,0 z M 40,130 l 10,0 0,10 -10,0 z M 80,130 l 10,0 0,10 -10,0 z M 90,130 l 10,0 0,10 -10,0 z M 110,130 l 10,0 0,10 -10,0 z M 120,130 l 10,0 0,10 -10,0 z M 130,130 l 10,0 0,10 -10,0 z M 160,130 l 10,0 0,10 -10,0 z M 190,130 l 10,0 0,10 -10,0 z M 210,130 l 10,0 0,10 -10,0 z M 230,130 l 10,0 0,10 -10,0 z M 0,140 l 10,0 0,10 -10,0 z M 30,140 l 10,0 0,10 -10,0 z M 50,140 l 10,0 0,10 -10,0 z M 60,140 l 10,0 0,10 -10,0 z M 70,140 l 10,0 0,10 -10,0 z M 150,140 l 10,0 0,10 -10,0 z M 160,140 l 10,0 0,10 -10,0 z M 180,140 l 10,0 0,10 -10,0 z M 190,140 l 10,0 0,10 -10,0 z M 200,140 l 10,0 0,10 -10,0 z M 210,140 l 10,0 0,10 -10,0 z M 230,140 l 10,0 0,10 -10,0 z M 240,140 l 10,0 0,10 -10,0 z M 0,150 l 10,0 0,10 -10,0 z M 20,150 l 10,0 0,10 -10,0 z M 30,150 l 10,0 0,10 -10,0 z M 50,150 l 10,0 0,10 -10,0 z M 70,150 l 10,0 0,10 -10,0 z M 90,150 l 10,0 0,10 -10,0 z M 100,150 l 10,0 0,10 -10,0 z M 120,150 l 10,0 0,10 -10,0 z M 140,150 l 10,0 0,10 -10,0 z M 150,150 l 10,0 0,10 -10,0 z M 170,150 l 10,0 0,10 -10,0 z M 180,150 l 10,0 0,10 -10,0 z M 190,150 l 10,0 0,10 -10,0 z M 200,150 l 10,0 0,10 -10,0 z M 240,150 l 10,0 0,10 -10,0 z M 0,160 l 10,0 0,10 -10,0 z M 30,160 l 10,0 0,10 -10,0 z M 60,160 l 10,0 0,10 -10,0 z M 70,160 l 10,0 0,10 -10,0 z M 90,160 l 10,0 0,10 -10,0 z M 120,160 l 10,0 0,10 -10,0 z M 130,160 l 10,0 0,10 -10,0 z M 140,160 l 10,0 0,10 -10,0 z M 150,160 l 10,0 0,10 -10,0 z M 160,160 l 10,0 0,10 -10,0 z M 170,160 l 10,0 0,10 -10,0 z M 180,160 l 10,0 0,10 -10,0 z M 190,160 l 10,0 0,10 -10,0 z M 200,160 l 10,0 0,10 -10,0 z M 220,160 l 10,0 0,10 -10,0 z M 80,170 l 10,0 0,10 -10,0 z M 90,170 l 10,0 0,10 -10,0 z M 100,170 l 10,0 0,10 -10,0 z M 110,170 l 10,0 0,10 -10,0 z M 130,170 l 10,0 0,10 -10,0 z M 150,170 l 10,0 0,10 -10,0 z M 160,170 l 10,0 0,10 -10,0 z M 200,170 l 10,0 0,10 -10,0 z M 210,170 l 10,0 0,10 -10,0 z M 0,180 l 10,0 0,10 -10,0 z M 10,180 l 10,0 0,10 -10,0 z M 20,180 l 10,0 0,10 -10,0 z M 30,180 l 10,0 0,10 -10,0 z M 40,180 l 10,0 0,10 -10,0 z M 50,180 l 10,0 0,10 -10,0 z M 60,180 l 10,0 0,10 -10,0 z M 80,180 l 10,0 0,10 -10,0 z M 90,180 l 10,0 0,10 -10,0 z M 100,180 l 10,0 0,10 -10,0 z M 120,180 l 10,0 0,10 -10,0 z M 140,180 l 10,0 0,10 -10,0 z M 160,180 l 10,0 0,10 -10,0 z M 180,180 l 10,0 0,10 -10,0 z M 200,180 l 10,0 0,10 -10,0 z M 220,180 l 10,0 0,10 -10,0 z M 230,180 l 10,0 0,10 -10,0 z M 240,180 l 10,0 0,10 -10,0 z M 0,190 l 10,0 0,10 -10,0 z M 60,190 l 10,0 0,10 -10,0 z M 110,190 l 10,0 0,10 -10,0 z M 120,190 l 10,0 0,10 -10,0 z M 140,190 l 10,0 0,10 -10,0 z M 160,190 l 10,0 0,10 -10,0 z M 200,190 l 10,0 0,10 -10,0 z M 210,190 l 10,0 0,10 -10,0 z M 230,190 l 10,0 0,10 -10,0 z M 240,190 l 10,0 0,10 -10,0 z M 0,200 l 10,0 0,10 -10,0 z M 20,200 l 10,0 0,10 -10,0 z M 30,200 l 10,0 0,10 -10,0 z M 40,200 l 10,0 0,10 -10,0 z M 60,200 l 10,0 0,10 -10,0 z M 80,200 l 10,0 0,10 -10,0 z M 130,200 l 10,0 0,10 -10,0 z M 140,200 l 10,0 0,10 -10,0 z M 150,200 l 10,0 0,10 -10,0 z M 160,200 l 10,0 0,10 -10,0 z M 170,200 l 10,0 0,10 -10,0 z M 180,200 l 10,0 0,10 -10,0 z M 190,200 l 10,0 0,10 -10,0 z M 200,200 l 10,0 0,10 -10,0 z M 220,200 l 10,0 0,10 -10,0 z M 230,200 l 10,0 0,10 -10,0 z M 0,210 l 10,0 0,10 -10,0 z M 20,210 l 10,0 0,10 -10,0 z M 30,210 l 10,0 0,10 -10,0 z M 40,210 l 10,0 0,10 -10,0 z M 60,210 l 10,0 0,10 -10,0 z M 80,210 l 10,0 0,10 -10,0 z M 90,210 l 10,0 0,10 -10,0 z M 110,210 l 10,0 0,10 -10,0 z M 130,210 l 10,0 0,10 -10,0 z M 150,210 l 10,0 0,10 -10,0 z M 160,210 l 10,0 0,10 -10,0 z M 170,210 l 10,0 0,10 -10,0 z M 180,210 l 10,0 0,10 -10,0 z M 200,210 l 10,0 0,10 -10,0 z M 210,210 l 10,0 0,10 -10,0 z M 220,210 l 10,0 0,10 -10,0 z M 230,210 l 10,0 0,10 -10,0 z M 240,210 l 10,0 0,10 -10,0 z M 0,220 l 10,0 0,10 -10,0 z M 20,220 l 10,0 0,10 -10,0 z M 30,220 l 10,0 0,10 -10,0 z M 40,220 l 10,0 0,10 -10,0 z M 60,220 l 10,0 0,10 -10,0 z M 80,220 l 10,0 0,10 -10,0 z M 90,220 l 10,0 0,10 -10,0 z M 100,220 l 10,0 0,10 -10,0 z M 120,220 l 10,0 0,10 -10,0 z M 160,220 l 10,0 0,10 -10,0 z M 170,220 l 10,0 0,10 -10,0 z M 210,220 l 10,0 0,10 -10,0 z M 220,220 l 10,0 0,10 -10,0 z M 240,220 l 10,0 0,10 -10,0 z M 0,230 l 10,0 0,10 -10,0 z M 60,230 l 10,0 0,10 -10,0 z M 80,230 l 10,0 0,10 -10,0 z M 140,230 l 10,0 0,10 -10,0 z M 150,230 l 10,0 0,10 -10,0 z M 160,230 l 10,0 0,10 -10,0 z M 170,230 l 10,0 0,10 -10,0 z M 180,230 l 10,0 0,10 -10,0 z M 190,230 l 10,0 0,10 -10,0 z M 200,230 l 10,0 0,10 -10,0 z M 210,230 l 10,0 0,10 -10,0 z M 240,230 l 10,0 0,10 -10,0 z M 0,240 l 10,0 0,10 -10,0 z M 10,240 l 10,0 0,10 -10,0 z M 20,240 l 10,0 0,10 -10,0 z M 30,240 l 10,0 0,10 -10,0 z M 40,240 l 10,0 0,10 -10,0 z M 50,240 l 10,0 0,10 -10,0 z M 60,240 l 10,0 0,10 -10,0 z M 80,240 l 10,0 0,10 -10,0 z M 100,240 l 10,0 0,10 -10,0 z M 130,240 l 10,0 0,10 -10,0 z M 140,240 l 10,0 0,10 -10,0 z M 150,240 l 10,0 0,10 -10,0 z M 180,240 l 10,0 0,10 -10,0 z M 190,240 l 10,0 0,10 -10,0 z M 200,240 l 10,0 0,10 -10,0 z M 210,240 l 10,0 0,10 -10,0 z M 220,240 l 10,0 0,10 -10,0 z M 230,240 l 10,0 0,10 -10,0 z M 240,240 l 10,0 0,10 -10,0 z";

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
    <div className={`relative flex flex-col items-center select-none ${className}`}>
      
      {/* ─── NEO CYBER CONTAINER WITH ROTATING RADAR ORBIT ─── */}
      <div className="relative group p-6 rounded-[2.5rem] bg-gradient-to-b from-[#0e1d12] via-[#061008] to-[#020503] border border-emerald-500/30 shadow-[0_0_50px_rgba(0,201,80,0.18),inset_0_1px_0_rgba(255,255,255,0.12)]">
        
        {/* Animated Rotating Radar Energy Ring */}
        <div className="pointer-events-none absolute -inset-3 rounded-[3rem] border border-dashed border-emerald-400/25 animate-[spin_20s_linear_infinite]" />
        <div className="pointer-events-none absolute -inset-5 rounded-[3.4rem] border border-dotted border-[#D6FF3A]/20 animate-[spin_30s_linear_infinite_reverse]" />

        {/* 4 Neon Cyber Corner Viewfinder Brackets */}
        <div className="pointer-events-none absolute top-3 left-3 h-5 w-5 border-t-2 border-l-2 border-[#D6FF3A] rounded-tl-lg shadow-[0_0_8px_#D6FF3A]" />
        <div className="pointer-events-none absolute top-3 right-3 h-5 w-5 border-t-2 border-r-2 border-[#D6FF3A] rounded-tr-lg shadow-[0_0_8px_#D6FF3A]" />
        <div className="pointer-events-none absolute bottom-3 left-3 h-5 w-5 border-b-2 border-l-2 border-[#D6FF3A] rounded-bl-lg shadow-[0_0_8px_#D6FF3A]" />
        <div className="pointer-events-none absolute bottom-3 right-3 h-5 w-5 border-b-2 border-r-2 border-[#D6FF3A] rounded-br-lg shadow-[0_0_8px_#D6FF3A]" />

        {/* QR Code Canvas Frame */}
        <div className="relative overflow-hidden rounded-2xl bg-black p-3.5 border border-emerald-500/20 shadow-inner">
          
          {/* Active Laser Scan Beam Traversing QR */}
          <div className="laser-scan-line" />

          {/* SVG QR Code (100% Mathematically Scannable) */}
          <svg
            viewBox="0 0 250 250"
            width={size}
            height={size}
            className="transition-transform duration-300 group-hover:scale-[1.02]"
            xmlns="http://www.w3.org/2000/svg"
          >
            <defs>
              {/* Vibrant Neo Green Gradient for QR Modules */}
              <linearGradient id="qrNeonGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#D6FF3A" />
                <stop offset="50%" stopColor="#00E55B" />
                <stop offset="100%" stopColor="#10B981" />
              </linearGradient>

              {/* Glowing Drop Shadow Filter */}
              <filter id="neonGlow" x="-10%" y="-10%" width="120%" height="120%">
                <feDropShadow dx="0" dy="0" stdDeviation="1.5" floodColor="#00E55B" floodOpacity="0.6" />
              </filter>
            </defs>

            {/* Dark Void Base */}
            <rect width="250" height="250" fill="#030804" rx="12" />

            {/* Rendered Modules Path */}
            <path
              d={QR_PATH_DATA}
              fill="url(#qrNeonGrad)"
              filter="url(#neonGlow)"
            />

            {/* Center Iconic Holographic Emblem */}
            <g transform="translate(100, 100)">
              {/* Badge Frame */}
              <rect x="0" y="0" width="50" height="50" rx="14" fill="#030804" stroke="#D6FF3A" strokeWidth="2.5" />
              <rect x="3" y="3" width="44" height="44" rx="11" fill="url(#qrNeonGrad)" fillOpacity="0.18" />
              {/* Glowing Leaf Icon */}
              <text x="25" y="32" fontSize="24" textAnchor="middle" dominantBaseline="central">
                🌿
              </text>
            </g>
          </svg>
        </div>

        {/* Live Scan Telemetry Subtext */}
        <div className="mt-3.5 flex items-center justify-between px-1 text-[11px] font-mono">
          <span className="flex items-center gap-1.5 text-emerald-400">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-ping" />
            <span className="font-bold">SCAN WITH PHONE</span>
          </span>
          <span className="text-zinc-500">v2.0 · Live</span>
        </div>
      </div>

      {/* ─── INTERACTIVE CONTROLS ─── */}
      <div className="mt-4 flex items-center gap-2.5">
        <button
          type="button"
          onClick={handleCopy}
          className="flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-4 py-2 text-[12px] font-semibold text-zinc-200 backdrop-blur hover:bg-white/[0.08] hover:border-emerald-500/30 transition active:scale-95"
        >
          <span>{copied ? "✅ लिंक कॉपी केली!" : "📋 लिंक कॉपी करा"}</span>
        </button>

        <a
          href={targetUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-1 rounded-full bg-[#D6FF3A] px-4 py-2 text-[12px] font-bold text-black shadow-[0_0_20px_rgba(214,255,58,0.3)] hover:scale-105 transition active:scale-95"
        >
          <span>थेट उघडा</span>
          <span>↗</span>
        </a>
      </div>

      <p className="mt-2 text-center text-[11px] text-zinc-500">
        कॅमेऱ्याने स्कॅन करा किंवा <a href={targetUrl} className="text-emerald-400 underline hover:text-emerald-300">chat.aikrushimitra.in</a> वर जा
      </p>
    </div>
  );
}
