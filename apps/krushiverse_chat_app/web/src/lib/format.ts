import type { PremiumMeta } from "../types";

export function formatSourceLabel(meta?: PremiumMeta | null): string {
  if (!meta) return "AI Krushi Mitra";
  if (meta.neural === false || meta.model_name === "node-fast-path" || meta.source === "node_gateway_fast_path") {
    const mode = meta.mode || "fast-path";
    const ms = meta.latency_ms != null ? `${meta.latency_ms}ms` : "";
    return `Edge · ${mode}${ms ? ` · ${ms}` : ""}`;
  }
  if (meta.source === "farmer_client_app" || meta.mode === "farmer_proxy") {
    const name = meta.model_variant || meta.model_name || "multi-agent";
    const ms = meta.latency_ms != null ? `${meta.latency_ms}ms` : "";
    return `Agents · ${name}${ms ? ` · ${ms}` : ""}`;
  }
  const name = meta.model_name || meta.model_variant || "neural";
  const ms = meta.latency_ms != null ? `${meta.latency_ms}ms` : "";
  return `${name}${ms ? ` · ${ms}` : ""}`;
}

/** Minimal safe markdown-ish: **bold** only, escape HTML first */
export function renderSafeInline(text: string): string {
  const esc = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
  return esc.replace(/\*\*(.+?)\*\*/g, "<strong class='text-grok-accent font-semibold'>$1</strong>");
}
