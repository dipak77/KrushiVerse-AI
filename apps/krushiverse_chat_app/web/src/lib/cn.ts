
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// Hyper premium extra helpers
export function glassCn(variant: "default" | "strong" | "lime" | "emerald" = "default") {
  const base = "backdrop-blur-[24px] backdrop-saturate-[140%] border shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06)]";
  switch(variant) {
    case "strong": return cn(base, "bg-[rgba(8,18,12,0.88)] border-white/[0.08] backdrop-blur-[32px] backdrop-saturate-[160%] shadow-[0_16px_48px_-16px_rgba(0,0,0,0.6),inset_0_1px_0_0_rgba(255,255,255,0.06)]");
    case "lime": return cn(base, "bg-gradient-to-br from-[#D6FF3A]/[0.08] to-emerald-500/[0.04] border-[#D6FF3A]/20 shadow-[0_0_20px_-8px_rgba(214,255,58,0.3)]");
    case "emerald": return cn(base, "bg-emerald-500/10 border-emerald-500/20 shadow-[0_0_20px_-8px_rgba(16,185,129,0.3)]");
    default: return cn(base, "bg-white/[0.04] border-white/[0.06]");
  }
}

export function focusRing() {
  return "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D6FF3A]/40 focus-visible:ring-offset-2 focus-visible:ring-offset-[#040a05]";
}
