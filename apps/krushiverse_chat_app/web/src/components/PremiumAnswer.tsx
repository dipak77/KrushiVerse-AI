import type { ChatResponse } from "../types";
import { formatSourceLabel, renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";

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
    ];
  }
  if (intent.includes("market") || p?.type === "market_price") {
    return [
      { text: "कापूस भाव", query: "कापूस आजचे बाजार भाव सांगा" },
      { text: "सोयाबीन भाव", query: "सोयाबीन आजचे APMC भाव" },
    ];
  }
  if (intent.includes("scheme") || p?.type === "scheme") {
    return [
      { text: "PM-Kisan e-KYC", query: "पीएम किसान e-KYC कसे करावे?" },
      { text: "महाडीबीटी अनुदान", query: "महाडीबीटी ठिबक अनुदान अर्ज" },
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
  showReasoning = true,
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
  const showRecs = showFollowUps && isLatest && follow.length > 0 && !loadingish(data);

  if (!p) {
    return (
      <div className="space-y-3">
        <div className="whitespace-pre-wrap text-[14.5px] leading-[1.65] text-zinc-100 sm:text-[15.5px]">
          {data?.answer || ""}
        </div>
        {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
      </div>
    );
  }

  return (
    <div className="space-y-3 sm:space-y-3.5">
      {/* Compact meta — one clean row */}
      <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
        <span className="rounded-md bg-emerald-500/12 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-400/95 sm:text-[11px]">
          {typeLabel(p.type, p.meta)}
        </span>
        <span className="font-mono text-[10px] text-zinc-500 sm:text-[11px]">
          {formatSourceLabel(p.meta)}
        </span>
      </div>

      {p.title && (
        <h3 className="text-[15px] font-semibold leading-snug text-white sm:text-base">{p.title}</h3>
      )}

      {/* Main answer — primary focus */}
      {answerText && (
        <div
          className="whitespace-pre-wrap text-[14.5px] font-normal leading-[1.7] text-zinc-100 sm:text-[15.5px] sm:leading-[1.75]"
          dangerouslySetInnerHTML={{ __html: renderSafeInline(answerText) }}
        />
      )}

      {/* Secondary sections — quieter on mobile */}
      {p.sections && p.sections.length > 0 && (
        <div className="space-y-2 pt-0.5">
          {p.sections.map((sec, i) => (
            <div
              key={i}
              className={cn(
                "rounded-xl border px-3 py-2.5 sm:rounded-2xl sm:px-3.5 sm:py-3",
                sec.color === "blue"
                  ? "border-blue-500/20 bg-blue-500/[0.06]"
                  : sec.color === "amber"
                    ? "border-amber-500/20 bg-amber-500/[0.06]"
                    : "border-white/[0.06] bg-white/[0.03]"
              )}
            >
              <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-zinc-500 sm:text-[11px]">
                {sec.icon && <span className="text-sm normal-case">{sec.icon}</span>}
                <span>{sec.title}</span>
              </div>
              <div className="whitespace-pre-line text-[13px] leading-relaxed text-zinc-300 sm:text-[13.5px]">
                {sec.content}
              </div>
            </div>
          ))}
        </div>
      )}

      {showReasoning && data?.think && (
        <details className="rounded-xl border border-white/[0.06] bg-black/20 text-xs">
          <summary className="cursor-pointer px-3 py-2 text-zinc-500 hover:text-zinc-300">
            Reasoning details
          </summary>
          <pre className="max-h-36 overflow-auto border-t border-white/[0.05] p-3 font-mono text-[10px] leading-relaxed text-emerald-400/70 whitespace-pre-wrap sm:text-[11px]">
            {data.think}
          </pre>
        </details>
      )}

      {p.reference && (
        <p className="text-[10px] leading-relaxed text-zinc-600 sm:text-[11px]">📌 {p.reference}</p>
      )}

      {/* Recommendations only under latest response */}
      {showRecs && <FollowUpRow items={follow} onSend={onSend} />}
    </div>
  );
}

function loadingish(_data?: ChatResponse | null) {
  return false;
}

function FollowUpRow({
  items,
  onSend,
}: {
  items: { text: string; query: string }[];
  onSend: (q: string) => void;
}) {
  return (
    <div className="border-t border-white/[0.06] pt-3">
      <p className="mb-2 text-[11px] font-medium text-zinc-500">Suggested next</p>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        {items.map((f) => (
          <button
            key={f.query}
            type="button"
            onClick={() => onSend(f.query)}
            className="w-full rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2.5 text-left text-[12.5px] text-zinc-200 transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.07] active:scale-[0.99] sm:w-auto sm:py-2 sm:text-[13px]"
          >
            {f.text}
          </button>
        ))}
      </div>
    </div>
  );
}
