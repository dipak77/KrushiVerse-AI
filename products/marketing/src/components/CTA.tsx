import { CHAT_URL, DASHBOARD_URL } from "../lib/config";

export function PrimaryCTA({ className = "", label = "Try AI Krushi Mitra Chat" }: { className?: string; label?: string }) {
  return (
    <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className={`group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full bg-[#0B6B45] px-7 py-3.5 text-[14px] font-bold text-white shadow-[0_12px_28px_-8px_rgba(11,107,69,0.38)] transition-all hover:bg-[#085436] hover:scale-[1.02] active:scale-[0.98] ${className}`}>
      <span className="absolute inset-0 bg-gradient-to-r from-transparent via-white/20 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
      <span className="relative">{label}</span>
      <span className="relative transition-transform group-hover:translate-x-0.5">→</span>
    </a>
  );
}

export function SecondaryCTA({ label = "Farmer dashboard (soon)", href = DASHBOARD_URL }: { label?: string; href?: string }) {
  return (
    <a href={href} className="group inline-flex items-center justify-center gap-2 rounded-full border border-[#DCE2D5] bg-white px-7 py-3.5 text-[14px] font-semibold text-[#0F1714] shadow-sm transition-all hover:border-[#0B6B45]/45 hover:bg-[#F3F8F5]">
      <span>{label}</span>
      <span className="opacity-60 transition group-hover:translate-x-0.5">↗</span>
    </a>
  );
}

export function VoiceCTA({ label = "🎤 Speak Now" }: { label?: string }) {
  return (
    <button className="inline-flex items-center gap-2 rounded-full border border-[#C6E0D0] bg-[#E8F4ED] px-5 py-2.5 text-[13px] font-semibold text-[#0B6B45] transition hover:bg-[#DDF0E5]">
      <span className="relative flex h-2 w-2"><span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#0B6B45] opacity-75" /><span className="relative inline-flex rounded-full h-2 w-2 bg-[#0B6B45]" /></span>
      {label}
    </button>
  );
}

export function WhatsAppCTA({ label = "Join on WhatsApp" }: { label?: string }) {
  return (
    <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 rounded-full border border-[#DCE2D5] bg-white px-5 py-2.5 text-[13px] font-medium text-[#3E4D45] shadow-sm transition hover:border-[#0B6B45]/40 hover:text-[#0F1714]">
      <span className="text-[14px]">💬</span> {label}
    </a>
  );
}
