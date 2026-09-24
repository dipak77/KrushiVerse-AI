
import DOMPurify from "dompurify";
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

/** Hyper premium safe markdown & inline formatter: headers, bullets, **bold**, *italic*, `code`, [link](url) - all safely escaped */
export function renderSafeInline(text: string): string {
  if (!text) return "";
  // Limit length to prevent DoS
  const limited = String(text).slice(0, 10000);
  const esc = limited
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

  // Format line-by-line for rich markdown structure
  const lines = esc.split("\n");
  const formattedLines = lines.map((line) => {
    const trimmed = line.trim();

    // Horizontal rule
    if (/^---+$/.test(trimmed)) {
      return "<hr class='my-3 border-0 border-t border-white/[0.1]' />";
    }

    // Headings
    if (/^####\s+(.+)$/.test(trimmed)) {
      return trimmed.replace(/^####\s+(.+)$/, "<h4 class='text-[14.5px] sm:text-[15px] font-semibold text-emerald-300 mt-3.5 mb-1.5 tracking-tight flex items-center gap-1.5'>$1</h4>");
    }
    if (/^###\s+(.+)$/.test(trimmed)) {
      return trimmed.replace(/^###\s+(.+)$/, "<h3 class='text-[16px] sm:text-[17px] font-bold text-white mt-4 mb-2 tracking-tight flex items-center gap-2 pb-1 border-b border-white/[0.08]'>$1</h3>");
    }
    if (/^##\s+(.+)$/.test(trimmed)) {
      return trimmed.replace(/^##\s+(.+)$/, "<h2 class='text-[18px] sm:text-[19px] font-bold text-[#D6FF3A] mt-5 mb-2.5 tracking-tight flex items-center gap-2 pb-1.5 border-b border-[#D6FF3A]/20'>$1</h2>");
    }

    // Bullets (• or -)
    if (/^[•\-]\s+(.+)$/.test(trimmed)) {
      return trimmed.replace(/^[•\-]\s+(.+)$/, "<div class='flex items-start gap-2.5 my-1.5 pl-1 text-[13.5px] sm:text-[14px] leading-relaxed text-zinc-200'><span class='text-[#D6FF3A] font-bold text-[14px] leading-relaxed select-none shrink-0'>•</span><div class='min-w-0 flex-1'>$1</div></div>");
    }

    // Numbered points with bold prefix e.g. **1. Something**
    if (/^(\*\*[0-9०-९]+[\.\)]\s*[^*]+?\*\*)\s*(.*)$/.test(trimmed)) {
      return trimmed.replace(/^(\*\*[0-9०-९]+[\.\)]\s*[^*]+?\*\*)\s*(.*)$/, "<div class='mt-3.5 mb-1.5 text-[14px] sm:text-[14.5px] font-bold text-emerald-300 tracking-tight'>$1</div><div class='pl-1 text-[13.5px] sm:text-[14px] leading-relaxed text-zinc-200'>$2</div>");
    }

    // Plain empty line -> spacing break
    if (!trimmed) {
      return "<div class='h-2'></div>";
    }

    return `<div class='my-1 text-[13.5px] sm:text-[14px] leading-relaxed text-zinc-200'>${trimmed}</div>`;
  });

  const processed = formattedLines.join("");

  const html = processed
    // inline code `code`
    .replace(/`([^`]+)`/g, "<code class='rounded bg-white/[0.08] px-1 py-0.5 font-mono text-[12px] text-[#D6FF3A] border border-white/[0.06]'>$1</code>")
    // bold **text**
    .replace(/\*\*([^*]+?)\*\*/g, "<strong class='font-bold text-white tracking-tight'>$1</strong>")
    // italic *text* (but not **)
    .replace(/(^|[^*])\*([^*\n]+?)\*(?!\*)/g, "$1<em class='italic text-zinc-300'>$2</em>")
    // simple links [text](http...) - only http/https allowed
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, "<a href='$2' target='_blank' rel='noopener noreferrer' class='text-[#D6FF3A] underline underline-offset-2 hover:text-[#e8ff7a] transition-colors'>$1</a>");

  // DOMPurify final sanitization — defense-in-depth even though we escaped earlier
  try {
    const anyPurify: any = DOMPurify as any;
    const fn = anyPurify?.sanitize ?? anyPurify?.default?.sanitize;
    if (typeof fn === "function") {
      const ctx = anyPurify?.sanitize ? anyPurify : anyPurify?.default;
      return fn.call(ctx, html, {
        ALLOWED_TAGS: ["div", "h2", "h3", "h4", "strong", "em", "code", "a", "hr", "span", "br"],
        ALLOWED_ATTR: ["class", "href", "target", "rel"],
        ALLOW_DATA_ATTR: false,
      });
    }
    return html;
  } catch {
    return html;
  }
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

