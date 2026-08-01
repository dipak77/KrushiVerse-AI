import type { ChatResponse } from "../types";
import { formatSourceLabel, renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";

const FOLLOWUPS: Record<string, { text: string; query: string }[]> = {
  cotton: [
    { text: "कापूस बोंड अळी निंबोळी अर्क ५%", query: "कापूस बोंड अळीसाठी निंबोळी अर्क ५% कसा बनवावा?" },
    { text: "कापूस खत वेळापत्रक", query: "कापूस पिकासाठी खत डोस वेळापत्रक काय आहे?" },
    { text: "दुसरी फवारणी डोस", query: "कापूस पिकाची दुसरी फवारणी डोस प्रमाण काय असावे?" },
  ],
  weather: [
    { text: "पुढील ३ दिवस पाऊस?", query: "आगामी ३ दिवसांत पाऊस पडेल का?" },
    { text: "पाणी साचल्यास उपाय", query: "शेतात पावसाचे पाणी साचल्यास पीक संरक्षण उपाय" },
  ],
  default: [
    { text: "नमो शेतकरी योजना", query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?" },
    { text: "आजचे बाजार भाव", query: "महाराष्ट्रातील आजचे ताजे APMC बाजार भाव" },
    { text: "माती NPK", query: "माती परीक्षण कसे करावे व रिपोर्ट NPK प्रमाण?" },
  ],
};

function typeLabel(type?: string, meta?: { city?: string }) {
  switch (type) {
    case "identity":
      return "🏢 Identity";
    case "weather_weekly":
      return `🌤 Weather · ${meta?.city || "Pune"}`;
    case "market_price":
      return "📈 Market";
    case "scheme":
      return "🏛 Scheme";
    case "greeting":
      return "💬 Greeting";
    default:
      return "🌿 Agri Advisory";
  }
}

function typeChipClass(type?: string) {
  switch (type) {
    case "identity":
      return "border-amber-700/50 bg-amber-950/50 text-amber-300";
    case "weather_weekly":
      return "border-blue-700/50 bg-blue-950/50 text-blue-300";
    case "market_price":
      return "border-teal-700/50 bg-teal-950/50 text-teal-300";
    case "scheme":
      return "border-purple-700/50 bg-purple-950/50 text-purple-300";
    case "greeting":
      return "border-violet-700/50 bg-violet-950/50 text-violet-300";
    default:
      return "border-emerald-700/50 bg-emerald-950/70 text-emerald-400";
  }
}

function sectionClass(color?: string) {
  if (color === "blue") return "premium-section premium-blue";
  if (color === "amber") return "premium-section premium-amber";
  if (color === "purple") return "premium-section premium-purple";
  return "premium-section premium-green";
}

export function PremiumAnswer({
  data,
  onSend,
  showFollowUps = true,
  showReasoning = true,
}: {
  data?: ChatResponse | null;
  onSend: (q: string) => void;
  showFollowUps?: boolean;
  showReasoning?: boolean;
}) {
  const p = data?.premium;
  if (!p) {
    return (
      <div className="glass rounded-2xl px-4 py-3">
        <div className="whitespace-pre-wrap text-[15px] leading-relaxed text-zinc-100">
          {data?.answer || ""}
        </div>
      </div>
    );
  }

  const intent = (p.meta?.intent || p.type || "").toLowerCase();
  const crop = (p.meta?.crop || "").toLowerCase();
  const follow =
    crop.includes("cotton") || crop.includes("कापूस")
      ? FOLLOWUPS.cotton
      : intent.includes("weather")
        ? FOLLOWUPS.weather
        : FOLLOWUPS.default;

  const latencyClass =
    p.meta?.latency_class ||
    (p.meta?.latency_ms != null
      ? p.meta.latency_ms < 1000
        ? "fast"
        : p.meta.latency_ms < 3000
          ? "medium"
          : "slow"
      : "fast");

  return (
    <div className="space-y-3.5">
      {/* Meta strip */}
      <div className="flex flex-wrap items-center gap-2 border-b border-emerald-900/40 pb-2 text-xs">
        <span
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold shadow-sm",
            typeChipClass(p.type)
          )}
        >
          {typeLabel(p.type, p.meta)}
        </span>
        <span
          className={cn(
            "font-mono text-[11px]",
            latencyClass === "fast"
              ? "text-emerald-400"
              : latencyClass === "medium"
                ? "text-amber-400"
                : "text-red-400"
          )}
        >
          ⚡ {formatSourceLabel(p.meta)}
        </span>
        {p.meta?.neural === false && (
          <span className="rounded border border-zinc-700/80 bg-zinc-900/80 px-1.5 py-0.5 text-[10px] text-zinc-500">
            edge · no GPU
          </span>
        )}
      </div>

      {showReasoning && data?.think && (
        <details className="group overflow-hidden rounded-xl border border-[#0d2814] bg-[#071209] text-xs">
          <summary className="flex cursor-pointer items-center justify-between px-3.5 py-2.5 font-medium text-emerald-400/90 hover:bg-emerald-950/40">
            <span>🧠 CoT Reasoning {p.meta?.latency_ms != null ? `(${p.meta.latency_ms}ms)` : ""}</span>
            <span className="text-[10px] transition group-open:rotate-180">▼</span>
          </summary>
          <pre className="max-h-44 overflow-auto border-t border-[#0d2814] bg-[#030904] p-3.5 font-mono text-[11px] leading-relaxed text-emerald-300/80 whitespace-pre-wrap">
            {data.think}
          </pre>
        </details>
      )}

      {p.title && (
        <div className="flex items-center gap-2 text-sm font-bold text-white sm:text-base">
          <span>
            {p.type === "identity"
              ? "🏢"
              : p.type === "weather_weekly"
                ? "🌤"
                : p.type === "greeting"
                  ? "💬"
                  : "🌿"}
          </span>
          <span>{p.title}</span>
        </div>
      )}

      {p.direct_answer && (
        <div className="premium-section premium-green">
          <div className="flex gap-2.5">
            <span className="text-base">✅</span>
            <div className="flex-1">
              <div className="mb-1 text-[10px] font-bold uppercase tracking-wider text-emerald-400">
                थेट उत्तर
              </div>
              <div
                className="whitespace-pre-wrap text-[14px] font-semibold leading-relaxed text-slate-100 sm:text-[15px]"
                dangerouslySetInnerHTML={{ __html: renderSafeInline(p.direct_answer) }}
              />
            </div>
          </div>
        </div>
      )}

      {p.sections?.map((sec, i) => (
        <div key={i} className={sectionClass(sec.color)}>
          <div className="flex gap-2.5">
            <span className="text-base">{sec.icon || "📌"}</span>
            <div className="flex-1">
              <div className="mb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                {sec.title}
              </div>
              <div className="whitespace-pre-line text-[13px] leading-relaxed text-slate-200 sm:text-sm">
                {sec.content}
              </div>
            </div>
          </div>
        </div>
      ))}

      {showFollowUps && follow.length > 0 && (
        <div className="space-y-2 border-t border-emerald-900/40 pt-3">
          <div className="flex items-center gap-1.5 text-[11px] font-bold text-emerald-400">
            💡 AI शिफारसीत पुढील प्रश्न
          </div>
          <div className="flex flex-wrap gap-2">
            {follow.map((f) => (
              <button
                key={f.query}
                type="button"
                onClick={() => onSend(f.query)}
                className="rounded-xl border border-emerald-500/30 bg-slate-950/90 px-3 py-1.5 text-xs text-slate-200 shadow-sm transition hover:border-emerald-400 hover:bg-emerald-950/70"
              >
                {f.text}
              </button>
            ))}
          </div>
        </div>
      )}

      {p.reference && (
        <div className="flex items-center justify-between border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-500">
          <span>📌 {p.reference}</span>
          <span className="text-emerald-600/80">DipTech AI · Pune</span>
        </div>
      )}
    </div>
  );
}
