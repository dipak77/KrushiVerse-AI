import { CHAT_URL, DASHBOARD_URL } from "../lib/config";

export function PrimaryCTA({
  className = "",
  label = "Try AI Krushi Mitra",
}: {
  className?: string;
  label?: string;
}) {
  return (
    <a
      href={CHAT_URL}
      className={`btn-solid-white inline-flex items-center justify-center gap-2 ${className}`}
    >
      <span>{label}</span>
      <span className="text-zinc-500 font-normal">→</span>
    </a>
  );
}

export function SecondaryCTA({
  label = "Learn more",
  href = "#features",
  className = "",
}: {
  label?: string;
  href?: string;
  className?: string;
}) {
  return (
    <a
      href={href}
      className={`btn-ghost-dark inline-flex items-center justify-center gap-2 ${className}`}
    >
      <span>{label}</span>
    </a>
  );
}
