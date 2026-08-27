
import type { PremiumMeta } from "../types";

export function formatSourceLabel(meta?: PremiumMeta | null): string {
  if (!meta) return "🌿 AI Krushi Mitra";
  if (meta.neural === false || meta.model_name === "node-fast-path" || meta.source === "node_gateway_fast_path") {
    const mode = meta.mode || "fast-path";
    const ms = meta.latency_ms != null ? `${meta.latency_ms}ms` : "";
    return `⚡ Edge • ${mode}${ms ? ` • ${ms}` : ""}`;
  }
  if (meta.source === "farmer_client_app" || meta.mode === "farmer_proxy") {
    const name = meta.model_variant || meta.model_name || "multi-agent";
    const ms = meta.latency_ms != null ? ` • ${meta.latency_ms}ms` : "";
    return `🧠 Agents • ${name}${ms}`;
  }
  const name = meta.model_name || meta.model_variant || "neural";
  const ms = meta.latency_ms != null ? ` • ${meta.latency_ms}ms` : "";
  return `🧠 ${name}${ms}`;
}

/** Hyper premium safe inline formatter: **bold**, *italic*, `code`, [link](url) - all escaped */
export function renderSafeInline(text: string): string {
  if (!text) return "";
  // Limit length to prevent DoS
  const limited = String(text).slice(0, 6000);
  const esc = limited
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

  return esc
    // inline code `code`
    .replace(/`([^`]+)`/g, "<code class='rounded bg-white/[0.08] px-1 py-0.5 font-mono text-[12px] text-[#D6FF3A] border border-white/[0.06]'>$1</code>")
    // bold **text**
    .replace(/\*\*([^*]+?)\*\*/g, "<strong class='font-bold text-white tracking-tight'>$1</strong>")
    // italic *text* (but not **) — NO lookbehind (iOS Safari <=16.3 throws SyntaxError
    // on lookbehind and white-screens the whole app). Consume the preceding char in a
    // group instead; bold is already replaced above, so leftover single stars are safe.
    .replace(/(^|[^*])\*([^*\n]+?)\*(?!\*)/g, "$1<em class='italic text-zinc-300'>$2</em>")
    // simple links [text](http...) - only http/https allowed
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, "<a href='$2' target='_blank' rel='noopener noreferrer' class='text-[#D6FF3A] underline underline-offset-2 hover:text-[#e8ff7a] transition-colors'>$1</a>");
}

export function formatRelativeTime(ts: number): string {
  const diff = Date.now() - ts;
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(ts).toLocaleDateString("en-IN", { month: "short", day: "numeric" });
}

export function formatMessageTime(ts?: number | string, lang: string = "mr"): string {
  if (!ts) return "";
  const d = typeof ts === "number" ? new Date(ts) : new Date(ts);
  if (isNaN(d.getTime())) return "";

  const hours = d.getHours();
  const minutes = d.getMinutes();
  const period = hours >= 12 ? (lang === "en" ? "PM" : "PM") : (lang === "en" ? "AM" : "AM");
  const formattedHours = hours % 12 || 12;
  const formattedMinutes = minutes < 10 ? `0${minutes}` : `${minutes}`;

  return `${formattedHours}:${formattedMinutes} ${period}`;
}

export function formatDateDivider(ts?: number | string, lang: string = "mr"): string {
  if (!ts) return "";
  const d = typeof ts === "number" ? new Date(ts) : new Date(ts);
  if (isNaN(d.getTime())) return "";

  const today = new Date();
  const isToday =
    d.getDate() === today.getDate() &&
    d.getMonth() === today.getMonth() &&
    d.getFullYear() === today.getFullYear();

  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  const isYesterday =
    d.getDate() === yesterday.getDate() &&
    d.getMonth() === yesterday.getMonth() &&
    d.getFullYear() === yesterday.getFullYear();

  if (isToday) {
    if (lang === "hi") return `आज · ${d.toLocaleDateString("hi-IN", { day: "numeric", month: "long" })}`;
    if (lang === "en") return `Today · ${d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}`;
    return `आज · ${d.toLocaleDateString("mr-IN", { day: "numeric", month: "long" })}`;
  }

  if (isYesterday) {
    if (lang === "hi") return "कल (Yesterday)";
    if (lang === "en") return "Yesterday";
    return "काल (Yesterday)";
  }

  const locale = lang === "hi" ? "hi-IN" : lang === "en" ? "en-IN" : "mr-IN";
  return d.toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric" });
}

export function isDifferentDay(ts1?: number, ts2?: number): boolean {
  if (!ts1 || !ts2) return true;
  const d1 = new Date(ts1);
  const d2 = new Date(ts2);
  return (
    d1.getDate() !== d2.getDate() ||
    d1.getMonth() !== d2.getMonth() ||
    d1.getFullYear() !== d2.getFullYear()
  );
}

export function formatTokenCount(text: string): string {
  const tokens = Math.ceil(text.length / 4);
  if (tokens < 1000) return `${tokens}`;
  return `${(tokens/1000).toFixed(1)}k`;
}

