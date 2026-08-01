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
    case "identity":
      return "Identity";
    case "weather_weekly":
      return meta?.city ? `Weather · ${meta.city}` : "Weather";
    case "market_price":
      return "Market";
    case "scheme":
      return "Scheme";
    case "greeting":
      return "Greeting";
    default:
      return "Advisory";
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
  /** Only the latest assistant message shows recommendations */
  isLatest?: boolean;
}) {
  const p = data?.premium;
  const answerText = p?.direct_answer || data?.answer || "";
  const follow = getFollowUpsForResponse(data);
  const showRecs = showFollowUps && isLatest && follow.length > 0;
  const isWeather =
    p?.type === "weather_weekly" ||
    p?.meta?.intent === "weather_weekly" ||
    Boolean((p?.meta as { forecast?: unknown } | undefined)?.forecast);

  if (!p) {
    return (
      <div className="space-y-4">
        <div className="answer-body whitespace-pre-wrap text-[15px] leading-[1.72] text-zinc-100 sm:text-[15.5px] sm:leading-[1.78]">
          {data?.answer || ""}
        </div>
        {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
      </div>
    );
  }

  // Premium weather card (Google Weather–style) — no section spam / no reasoning
  if (isWeather) {
    return (
      <div className="space-y-3.5 sm:space-y-4">
        <WeatherCard data={data} />
        {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
      </div>
    );
  }

  return (
    <div className="space-y-3.5 sm:space-y-4">
      {/* Meta chips */}
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="inline-flex items-center rounded-full bg-emerald-500/12 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-400 sm:text-[11px]">
          {typeLabel(p.type, p.meta)}
        </span>
        <span className="font-mono text-[10px] text-zinc-500 sm:text-[11px]">
          {formatSourceLabel(p.meta)}
        </span>
      </div>

      {p.title && (
        <h3 className="font-display text-[16px] font-semibold leading-snug tracking-tight text-white sm:text-[17px]">
          {p.title}
        </h3>
      )}

      {/* Primary answer */}
      {answerText && (
        <div
          className="answer-body whitespace-pre-wrap text-[15px] font-normal leading-[1.72] text-zinc-100 sm:text-[15.5px] sm:leading-[1.78]"
          dangerouslySetInnerHTML={{ __html: renderSafeInline(answerText) }}
        />
      )}

      {/* Secondary cards — skip for weather (handled above) */}
      {p.sections && p.sections.length > 0 && (
        <div className="grid gap-2 sm:gap-2.5">
          {p.sections.map((sec, i) => (
            <div
              key={i}
              className={cn(
                "rounded-2xl border px-3.5 py-3 sm:px-4 sm:py-3.5",
                sec.color === "blue"
                  ? "border-blue-500/20 bg-blue-500/[0.06]"
                  : sec.color === "amber"
                    ? "border-amber-500/20 bg-amber-500/[0.06]"
                    : "border-white/[0.06] bg-white/[0.03]"
              )}
            >
              <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-zinc-500 sm:text-[11px]">
                {sec.icon && <span className="text-sm normal-case">{sec.icon}</span>}
                <span>{sec.title}</span>
              </div>
              <div className="whitespace-pre-line text-[13.5px] leading-relaxed text-zinc-300 sm:text-[14px]">
                {sec.content}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Reasoning hidden by default (settings → Chat → Show reasoning) */}
      {showReasoning && data?.think ? (
        <details className="group rounded-2xl border border-white/[0.06] bg-black/25 text-xs">
          <summary className="cursor-pointer select-none px-3.5 py-2.5 text-zinc-500 transition hover:text-zinc-300">
            Reasoning details
          </summary>
          <pre className="max-h-40 overflow-auto border-t border-white/[0.05] p-3.5 font-mono text-[10px] leading-relaxed text-emerald-400/75 whitespace-pre-wrap sm:text-[11px]">
            {data.think}
          </pre>
        </details>
      ) : null}

      {p.reference && (
        <p className="text-[11px] leading-relaxed text-zinc-600 sm:text-[12px]">📌 {p.reference}</p>
      )}

      {/* Recommended next questions — only under latest response */}
      {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
    </div>
  );
}

function FollowUpRow({
  items,
  onSend,
}: {
  items: { text: string; query: string }[];
  onSend: (q: string) => void;
}) {
  return (
    <div className="follow-ups mt-1 border-t border-white/[0.07] pt-4">
      <div className="mb-2.5 flex items-center gap-2">
        <span className="h-px flex-1 bg-gradient-to-r from-emerald-500/30 to-transparent sm:hidden" />
        <p className="text-[11px] font-medium tracking-wide text-zinc-500 sm:text-[12px]">
          <span className="text-emerald-400/90">✦</span> पुढील प्रश्न · Suggested
        </p>
        <span className="h-px flex-1 bg-gradient-to-l from-emerald-500/30 to-transparent sm:hidden" />
      </div>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        {items.map((f) => (
          <button
            key={f.query}
            type="button"
            onClick={() => onSend(f.query)}
            className="group flex w-full items-center justify-between gap-2 rounded-2xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-3 text-left text-[13px] text-zinc-200 transition duration-200 hover:border-emerald-400/40 hover:bg-emerald-500/[0.08] active:scale-[0.985] sm:w-auto sm:max-w-full sm:rounded-full sm:py-2 sm:text-[13px]"
          >
            <span className="min-w-0 flex-1 leading-snug">{f.text}</span>
            <span className="shrink-0 text-zinc-600 transition group-hover:text-emerald-400">→</span>
          </button>
        ))}
      </div>
    </div>
  );
}
