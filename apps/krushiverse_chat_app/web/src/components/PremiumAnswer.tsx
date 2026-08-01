import type { ChatResponse } from "../types";
import { formatSourceLabel, renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";

const FOLLOWUPS: Record<string, { text: string; query: string }[]> = {
  cotton: [
    { text: "कापूस बोंड अळी निंबोळी अर्क ५%", query: "कापूस बोंड अळीसाठी निंबोळी अर्क ५% कसा बनवावा?" },
    { text: "कापूस खत वेळापत्रक", query: "कापूस पिकासाठी खत डोस वेळापत्रक काय आहे?" },
  ],
  weather: [
    { text: "पुढील ३ दिवस पाऊस?", query: "आगामी ३ दिवसांत पाऊस पडेल का?" },
  ],
  default: [
    { text: "नमो शेतकरी योजना", query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?" },
    { text: "आजचे बाजार भाव", query: "महाराष्ट्रातील आजचे ताजे APMC बाजार भाव" },
  ],
};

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
      <div className="whitespace-pre-wrap text-[15px] leading-relaxed text-zinc-200">
        {data?.answer || ""}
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

  const sectionBorder = (color?: string) =>
    color === "blue"
      ? "border-blue-500/20 bg-blue-500/5"
      : color === "amber"
        ? "border-amber-500/20 bg-amber-500/5"
        : "border-emerald-500/20 bg-emerald-500/5";

  return (
    <div className="space-y-3.5">
      <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-500">
        <span className="rounded-full border border-zinc-700/80 bg-zinc-900/80 px-2.5 py-0.5 font-medium text-zinc-300">
          {p.type === "identity"
            ? "Identity"
            : p.type === "weather_weekly"
              ? `Weather · ${p.meta?.city || ""}`
              : p.type === "market_price"
                ? "Market"
                : p.type === "scheme"
                  ? "Scheme"
                  : p.type === "greeting"
                    ? "Greeting"
                    : "Advisory"}
        </span>
        <span className="font-mono text-[11px] text-zinc-500">{formatSourceLabel(p.meta)}</span>
        {p.meta?.neural === false && (
          <span className="rounded border border-zinc-700 px-1.5 py-0.5 text-[10px] text-zinc-500">no GPU</span>
        )}
      </div>

      {showReasoning && data?.think && (
        <details className="rounded-xl border border-zinc-800 bg-black/30 text-xs">
          <summary className="cursor-pointer px-3 py-2 text-zinc-400 hover:text-zinc-200">Reasoning</summary>
          <pre className="max-h-40 overflow-auto border-t border-zinc-800 p-3 font-mono text-[11px] text-emerald-400/80 whitespace-pre-wrap">
            {data.think}
          </pre>
        </details>
      )}

      {p.title && <h3 className="text-base font-semibold text-white">{p.title}</h3>}

      {p.direct_answer && (
        <div className="rounded-2xl border border-emerald-500/25 bg-emerald-500/[0.07] px-4 py-3">
          <div className="mb-1 text-[10px] font-bold uppercase tracking-wider text-emerald-400">Answer</div>
          <div
            className="whitespace-pre-wrap text-[15px] leading-relaxed text-zinc-100"
            dangerouslySetInnerHTML={{ __html: renderSafeInline(p.direct_answer) }}
          />
        </div>
      )}

      {p.sections?.map((sec, i) => (
        <div key={i} className={cn("rounded-2xl border px-4 py-3", sectionBorder(sec.color))}>
          <div className="mb-1 flex items-center gap-2 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
            <span>{sec.icon}</span>
            <span>{sec.title}</span>
          </div>
          <div className="whitespace-pre-line text-sm leading-relaxed text-zinc-200">{sec.content}</div>
        </div>
      ))}

      {showFollowUps && follow.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-1">
          {follow.map((f) => (
            <button
              key={f.query}
              type="button"
              onClick={() => onSend(f.query)}
              className="rounded-full border border-zinc-700/80 bg-zinc-900/60 px-3 py-1.5 text-xs text-zinc-300 transition hover:border-emerald-500/40 hover:text-white"
            >
              {f.text}
            </button>
          ))}
        </div>
      )}

      {p.reference && (
        <div className="border-t border-zinc-800/80 pt-2 text-[11px] text-zinc-500">📌 {p.reference}</div>
      )}
    </div>
  );
}
