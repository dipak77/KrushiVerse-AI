import { CHAT_URL, DASHBOARD_URL } from "../lib/config";

export function PrimaryCTA({ className = "", label = "Try AI Krushi Mitra Chat" }: { className?: string; label?: string }) {
  return (
    <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className={`group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full bg-[#D6FF3A] px-7 py-3.5 text-[14px] font-bold text-black shadow-[0_0_36px_-8px_rgba(214,255,58,0.6)] transition-all hover:shadow-[0_0_50px_-8px_rgba(214,255,58,0.8)] hover:scale-[1.02] active:scale-[0.98] ${className}`}>
      <span className="absolute inset-0 bg-gradient-to-r from-transparent via-white/30 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
      <span className="relative">{label}</span>
      <span className="relative transition-transform group-hover:translate-x-0.5">→</span>
    </a>
  );
}

export function SecondaryCTA({ label = "Farmer dashboard (soon)", href = DASHBOARD_URL }: { label?: string; href?: string }) {
  return (
    <a href={href} className="group inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.04] px-7 py-3.5 text-[14px] font-semibold text-zinc-200 backdrop-blur transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] hover:text-white">
      <span>{label}</span>
      <span className="opacity-60 transition group-hover:translate-x-0.5">↗</span>
    </a>
  );
}

export function VoiceCTA({ label = "🎤 Speak Now" }: { label?: string }) {
  return (
    <button className="inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-5 py-2.5 text-[13px] font-semibold text-emerald-300 backdrop-blur hover:bg-emerald-500/15 hover:border-emerald-500/30 transition">
      <span className="relative flex h-2 w-2"><span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" /><span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-400" /></span>
      {label}
    </button>
  );
}

export function WhatsAppCTA({ label = "Join on WhatsApp" }: { label?: string }) {
  return (
    <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-5 py-2.5 text-[13px] font-medium text-zinc-300 backdrop-blur hover:bg-white/[0.08] hover:text-white transition">
      <span className="text-[14px]">💬</span> {label}
    </a>
  );
}
