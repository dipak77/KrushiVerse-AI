import type { ChatResponse } from "../types";
import { formatSourceLabel, renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";
import { WeatherCard } from "./WeatherCard";

export function getFollowUpsForResponse(data?: ChatResponse | null): { text: string; query: string }[] {
  const p = data?.premium;
  const intent = (p?.meta?.intent || p?.type || "").toLowerCase();
  const crop = String(p?.meta?.crop || "").toLowerCase();
  if (crop.includes("cotton") || crop.includes("कापूस") || /कापूस|cotton/i.test(data?.answer || "")) {
    return [
      { text: "निंबोळी अर्क ५% कसा बनवावा?", query: "कापूस बोंड अळीसाठी निंबोळी अर्क ५% कसा बनवावा?" },
      { text: "दुसरी फवारणी डोस", query: "कापूस पिकाची दुसरी फवारणी डोस प्रमाण काय असावे?" },
      { text: "खत वेळापत्रक", query: "कापूस पिकासाठी खत डोस वेळापत्रक काय आहे?" },
    ];
  }
  if (intent.includes("weather") || p?.type === "weather_weekly") {
    return [
      { text: "पुढील ३ दिवस पाऊस?", query: "आगामी ३ दिवसांत पाऊस पडेल का?" },
      { text: "पाणी साचल्यास उपाय", query: "शेतात पावसाचे पाणी साचल्यास पीक संरक्षण उपाय" },
      { text: "फवारणी वेळ", query: "पावसानंतर फवारणी कधी करावी?" },
    ];
  }
  if (intent.includes("market") || p?.type === "market_price") {
    return [
      { text: "कापूस भाव", query: "कापूस आजचे बाजार भाव सांगा" },
      { text: "सोयाबीन भाव", query: "सोयाबीन आजचे APMC भाव" },
      { text: "कांदा भाव", query: "कांदा आजचे बाजार भाव" },
    ];
  }
  if (intent.includes("scheme") || p?.type === "scheme") {
    return [
      { text: "PM-Kisan e-KYC", query: "पीएम किसान e-KYC कसे करावे?" },
      { text: "महाडीबीटी अनुदान", query: "महाडीबीटी ठिबक अनुदान अर्ज" },
      { text: "नमो शेतकरी", query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?" },
    ];
  }
  return [
    { text: "नमो शेतकरी योजना", query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?" },
    { text: "आजचे बाजार भाव", query: "महाराष्ट्रातील आजचे ताजे APMC बाजार भाव" },
    { text: "माती NPK", query: "माती परीक्षण कसे करावे व NPK प्रमाण?" },
  ];
}

function typeLabel(type?: string, meta?: { city?: string }) {
  switch (type) {
    case "identity": return "Identity";
    case "weather_weekly": return meta?.city ? `Weather · ${meta.city}` : "Weather";
    case "market_price": return "Market";
    case "scheme": return "Scheme";
    case "greeting": return "Greeting";
    default: return "Advisory";
  }
}

export function PremiumAnswer({
  data,
  onSend,
  showFollowUps = true,
  showReasoning = false,
  isLatest = false,
}: {
  data?: ChatResponse | null;
  onSend: (q: string) => void;
  showFollowUps?: boolean;
  showReasoning?: boolean;
  isLatest?: boolean;
}) {
  const p = data?.premium;
  const answerText = p?.direct_answer || data?.answer || "";
  const follow = getFollowUpsForResponse(data);
  const showRecs = showFollowUps && isLatest && follow.length > 0;
  const isWeather = p?.type === "weather_weekly" || p?.meta?.intent === "weather_weekly" || Boolean((p?.meta as any)?.forecast);

  if (!p) {
    return (
      <div className="space-y-5">
        <div className="answer-body prose-kv whitespace-pre-wrap text-[15px] leading-[1.78] text-zinc-100 sm:text-[15.5px]">{data?.answer || ""}</div>
        {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
      </div>
    );
  }

  if (isWeather) {
    return (
      <div className="space-y-4">
        <WeatherCard data={data} />
        {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
      </div>
    );
  }

  return (
    <div className="space-y-4 sm:space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#D6FF3A]/20 bg-gradient-to-br from-[#D6FF3A]/15 to-emerald-500/10 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[#D6FF3A] shadow-[0_0_12px_-4px_rgba(214,255,58,0.3)] backdrop-blur-xl sm:text-[11px]">
          <span className="h-1 w-1 rounded-full bg-[#D6FF3A] animate-pulse" />
          {typeLabel(p.type, p.meta)}
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.06] bg-white/[0.04] px-2.5 py-1 font-mono text-[10px] text-zinc-400 backdrop-blur-xl sm:text-[11px]">
          {formatSourceLabel(p.meta)}
        </span>
      </div>

      {p.title && <h3 className="font-display text-[17px] font-bold leading-tight tracking-tight text-white sm:text-[18px]">{p.title}</h3>}

      {answerText && (
        <div className="answer-body prose-kv relative overflow-hidden rounded-[16px] border border-white/[0.06] bg-[rgba(0,0,0,0.2)] px-4 py-4 text-[15px] font-[450] leading-[1.75] text-zinc-100 backdrop-blur-xl sm:px-5 sm:py-5 sm:text-[15.5px] sm:leading-[1.8]" dangerouslySetInnerHTML={{ __html: renderSafeInline(answerText) }} />
      )}

      {p.sections && p.sections.length > 0 && (
        <div className="grid gap-2.5 sm:gap-3">
          {p.sections.map((sec, i) => (
            <div
              key={i}
              className={cn(
                "group relative overflow-hidden rounded-[16px] border px-4 py-3.5 backdrop-blur-xl transition-all duration-300 hover:scale-[1.01] sm:px-5 sm:py-4",
                sec.color === "blue"
                  ? "border-sky-500/20 bg-gradient-to-br from-sky-500/[0.08] to-blue-500/[0.04] shadow-[0_0_0_1px_rgba(14,165,233,0.08)_inset] hover:border-sky-400/30 hover:shadow-[0_8px_24px_-8px_rgba(14,165,233,0.2)]"
                  : sec.color === "amber"
                    ? "border-amber-500/20 bg-gradient-to-br from-amber-500/[0.08] to-orange-500/[0.04] shadow-[0_0_0_1px_rgba(245,158,11,0.08)_inset] hover:border-amber-400/30 hover:shadow-[0_8px_24px_-8px_rgba(245,158,11,0.2)]"
                    : "border-white/[0.06] bg-gradient-to-br from-white/[0.04] to-white/[0.02] shadow-[0_0_0_1px_rgba(255,255,255,0.04)_inset] hover:border-white/[0.1] hover:bg-gradient-to-br hover:from-white/[0.06] hover:to-white/[0.03]"
              )}
            >
              <div className="absolute inset-0 bg-gradient-to-br from-white/[0.03] to-transparent opacity-0 transition-opacity group-hover:opacity-100" />
              <div className="relative mb-2 flex items-center gap-2 text-[11px] font-bold uppercase tracking-wider text-zinc-400">
                {sec.icon && <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/[0.06] text-[12px]">{sec.icon}</span>}
                <span>{sec.title}</span>
              </div>
              <div className="relative whitespace-pre-line text-[13.5px] leading-relaxed text-zinc-300 sm:text-[14px]">{sec.content}</div>
            </div>
          ))}
        </div>
      )}

      {showReasoning && data?.think ? (
        <details className="group overflow-hidden rounded-[16px] border border-white/[0.06] bg-black/30 backdrop-blur-xl">
          <summary className="flex cursor-pointer select-none items-center justify-between px-4 py-3 text-[12px] font-medium text-zinc-400 transition hover:bg-white/[0.03] hover:text-zinc-200">
            <span className="flex items-center gap-2"><span>🧠</span> Reasoning details</span>
            <span className="text-[10px] transition-transform group-open:rotate-180">▼</span>
          </summary>
          <pre className="max-h-48 overflow-auto border-t border-white/[0.05] bg-black/20 p-4 font-mono text-[11px] leading-relaxed text-emerald-400/70 whitespace-pre-wrap">{data.think}</pre>
        </details>
      ) : null}

      {p.reference && <p className="flex items-center gap-1.5 text-[11px] leading-relaxed text-zinc-500 sm:text-[12px]"><span className="text-[12px]">📌</span> {p.reference}</p>}

      {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
    </div>
  );
}

function FollowUpRow({ items, onSend }: { items: { text: string; query: string }[]; onSend: (q: string) => void }) {
  return (
    <div className="follow-ups mt-2 border-t border-white/[0.06] pt-5">
      <div className="mb-3 flex items-center gap-3">
        <div className="h-px flex-1 bg-gradient-to-r from-[#D6FF3A]/20 via-emerald-500/10 to-transparent" />
        <p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.1em] text-zinc-500"><span className="text-[#D6FF3A]">✦</span> पुढील प्रश्न · Suggested</p>
        <div className="h-px flex-1 bg-gradient-to-l from-[#D6FF3A]/20 via-emerald-500/10 to-transparent" />
      </div>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        {items.map((f) => (
          <button
            key={f.query}
            type="button"
            onClick={() => onSend(f.query)}
            className="group relative flex w-full items-center justify-between gap-2 overflow-hidden rounded-[14px] border border-white/[0.08] bg-gradient-to-br from-white/[0.05] to-white/[0.02] px-4 py-3 text-left text-[13px] font-medium text-zinc-200 backdrop-blur-xl transition-all duration-300 hover:border-[#D6FF3A]/30 hover:from-[#D6FF3A]/10 hover:to-emerald-500/5 hover:text-white hover:shadow-[0_4px_20px_-8px_rgba(214,255,58,0.3)] hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.98] sm:w-auto sm:rounded-full sm:px-4 sm:py-2"
          >
            <span className="relative min-w-0 flex-1 leading-snug tracking-tight">{f.text}</span>
            <span className="relative flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-white/[0.06] text-[10px] text-zinc-500 transition-all group-hover:bg-[#D6FF3A] group-hover:text-black group-hover:shadow-[0_0_12px_rgba(214,255,58,0.5)]">→</span>
          </button>
        ))}
      </div>
    </div>
  );
}
