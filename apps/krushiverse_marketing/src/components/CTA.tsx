import { CHAT_URL, DASHBOARD_URL } from "../lib/config";

export function PrimaryCTA({
  className = "",
  label = "Try AI Krushi Mitra Chat",
}: {
  className?: string;
  label?: string;
}) {
  return (
    <a
      href={CHAT_URL}
      className={`inline-flex items-center justify-center gap-2 rounded-full bg-emerald-500 px-6 py-3.5 text-sm font-bold text-black shadow-[0_0_36px_-8px_rgba(0,201,80,0.75)] transition hover:bg-emerald-400 hover:scale-[1.02] active:scale-[0.98] ${className}`}
    >
      {label}
      <span aria-hidden>→</span>
    </a>
  );
}

export function SecondaryCTA({
  label = "Farmer dashboard (soon)",
  href = DASHBOARD_URL,
}: {
  label?: string;
  href?: string;
}) {
  return (
    <a
      href={href}
      className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.03] px-6 py-3.5 text-sm font-semibold text-zinc-200 transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.06]"
    >
      {label}
    </a>
  );
}
