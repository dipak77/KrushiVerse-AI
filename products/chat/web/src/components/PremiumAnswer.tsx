import type { ChatResponse, ResponseItem, ResponseModule } from "../types";
import { formatSourceLabel, renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";
import { WeatherCard } from "./WeatherCard";
import { SearchImageGallery } from "./SearchImageGallery";
import { safeWebUrl } from "../lib/responseLanguage";
import { PlantVisualGallery } from "./PlantVisualGallery";
import { getContextRecommendations } from "../lib/recommendations";
import { ClarificationCard } from "./ClarificationCard";

export function getFollowUpsForResponse(
  data?: ChatResponse | null,
  lang: "mr" | "hi" | "en" = "mr",
): { text: string; query: string }[] {
  if (data?.suggestions?.length) {
    return data.suggestions.slice(0, 4).map((suggestion) => ({
      text: suggestion.label,
      query: suggestion.query || suggestion.label,
    }));
  }

  const p = data?.premium;
  const graphFollowUps = (data as any)?.grounded_questions || p?.grounded_questions;
  if (Array.isArray(graphFollowUps) && graphFollowUps.length > 0) {
    return graphFollowUps.slice(0, 4).map((item) => ({ text: item.text, query: item.query || item.text }));
  }

  const answerText = p?.direct_answer || data?.answer || "";
  const queryText = data?.user_query || p?.title || "";
  return getContextRecommendations(queryText, answerText, lang).map((item) => ({ text: item.text, query: item.text }));
}

const kindLabels: Record<string, string> = {
  crop_disease: "Crop health",
  fertilizer: "Fertilizer plan",
  irrigation: "Irrigation",
  crop_advisory: "Crop advisory",
  weather: "Weather",
  market: "Market data",
  scheme: "Government scheme",
  identity: "About",
  greeting: "Assistant",
  general: "Answer",
};

const kindLabelsMr: Record<string, string> = {
  crop_disease: "पीक आरोग्य",
  fertilizer: "खत नियोजन",
  irrigation: "सिंचन",
  crop_advisory: "पीक सल्ला",
  weather: "हवामान",
  market: "बाजार माहिती",
  scheme: "शासकीय योजना",
  identity: "माहिती",
  greeting: "सहाय्यक",
  general: "उत्तर",
};

// D2 fix: Hindi users were served Marathi labels (kindLabelsMr handled both).
const kindLabelsHi: Record<string, string> = {
  crop_disease: "फ़सल स्वास्थ्य",
  fertilizer: "उर्वरक योजना",
  irrigation: "सिंचाई",
  crop_advisory: "फ़सल सलाह",
  weather: "मौसम",
  market: "ब़ाज़ार जानकारी",
  scheme: "सरकारी योजना",
  identity: "जानकारी",
  greeting: "सहायक",
  general: "उत्तर",
};

function legacyTypeLabel(type?: string) {
  switch (type) {
    case "agri_grounded": return "Verified advisory";
    case "agri_skill": return "Crop advisory";
    case "weather_weekly": return "Weather";
    case "market_price": return "Market data";
    case "scheme": return "Government scheme";
    default: return "Advisory";
  }
}

function confidenceText(data: ChatResponse, language: string) {
  const confidence = data.summary?.confidence;
  if (!confidence?.level) return "";
  if (confidence.level === "references") return language === "hi" ? "संदर्भ मिले" : language === "mr" ? "संदर्भ मिळाले" : "References retrieved";
  if (language === "hi") {
    // D2: Hindi confidence wording (was inheriting Marathi)
    if (confidence.basis === "live_data") return "लाइव डेटा";
    if (confidence.level === "supported") return "स्रोत-समर्थित";
    if (confidence.level === "guidance") return "सामान्य मार्गदर्शन";
    return confidence.level === "high" ? "उच्च विश्वास" : confidence.level === "moderate" ? "मध्यम विश्वास" : "कम विश्वास";
  }
  if (language !== "en") {
    if (confidence.basis === "live_data") return "थेट माहिती";
    if (confidence.level === "supported") return "स्रोत-आधारित";
    if (confidence.level === "guidance") return "सामान्य मार्गदर्शन";
    return confidence.level === "high" ? "उच्च विश्वास" : confidence.level === "moderate" ? "मध्यम विश्वास" : "कमी विश्वास";
  }
  const label = confidence.level === "supported" ? "Source supported" : confidence.level === "guidance" ? "General guidance" : `${confidence.level} confidence`;
  return confidence.basis === "live_data" ? "Live data" : label;
}

export function PremiumAnswer({
  data,
  onSend,
  showFollowUps = true,
  showReasoning = false,
  isLatest = false,
  language = "mr",
}: {
  data?: ChatResponse | null;
  onSend: (query: string) => void;
  showFollowUps?: boolean;
  showReasoning?: boolean;
  isLatest?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
}) {
  const p = data?.premium;
  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const isClarification =
    data?.outcome === "INTERRUPTED" ||
    data?.status === "needs_context" ||
    Boolean((data as any)?.interrupt) ||
    Boolean((data as any)?.clarification_prompt);

  const clarificationPrompt =
    (data as any)?.clarification_prompt ||
    (data as any)?.interrupt?.prompt ||
    (data as any)?.interrupt?.clarification_prompt ||
    "";

  const clarificationField =
    (data as any)?.interrupt?.field ||
    (data as any)?.interrupt?.clarification_type ||
    (data?.context?.location ? "crop" : "location");

  const followUps = getFollowUpsForResponse(data, data?.language === "en" || data?.language === "hi" || data?.language === "mr" ? data.language : langKey);
  const showRecommendations = showFollowUps && isLatest && followUps.length > 0 && !isClarification;
  const isWeather = data?.kind === "weather" || p?.type === "weather_weekly" || Boolean(p?.meta?.forecast);

  if (!data) return null;

  const answerText = data.summary?.answer || p?.direct_answer || data.answer || "";
  const title = data.summary?.title || p?.title;
  const responseLanguage = data.language || langKey;
  // D2: per-language labels — hi no longer falls back to Marathi text
  const labels =
    responseLanguage === "en" ? kindLabels
    : responseLanguage === "hi" ? kindLabelsHi
    : kindLabelsMr;
  const kindLabel = data.kind ? labels[data.kind] || labels.general : legacyTypeLabel(p?.type);
  const sourceLabel = data.trace?.model || formatSourceLabel(p?.meta);
  const canonicalModules = data.schema_version === "2.0" ? data.modules || [] : [];

  if (isWeather) {
    return (
      <div className="space-y-4">
        <ResponseHeader kind={kindLabel} source={sourceLabel} confidence={confidenceText(data, responseLanguage)} />
        <WeatherCard data={data} />
        {isClarification && (
          <ClarificationCard
            prompt={clarificationPrompt}
            field={clarificationField}
            language={responseLanguage}
            onSelect={onSend}
          />
        )}
        <Sources data={data} language={responseLanguage} />
        {showRecommendations && <FollowUpRow items={followUps} onSend={onSend} language={responseLanguage} />}
      </div>
    );
  }

  return (
    <div className="space-y-0">
      <ResponseHeader kind={kindLabel} source={sourceLabel} confidence={confidenceText(data, responseLanguage)} />

      <header className="pb-5 pt-3">
        {title && <h3 className="text-[17px] font-semibold leading-snug text-white sm:text-[18px]">{title}</h3>}
        {answerText && (
          <div
            className="answer-body prose-kv mt-3 whitespace-pre-wrap text-[15px] leading-[1.75] text-zinc-100 sm:text-[15.5px]"
            dangerouslySetInnerHTML={{ __html: renderSafeInline(answerText) }}
          />
        )}
        {data.summary?.confidence?.note && (
          <p className="mt-3 border-l-2 border-sky-400/50 pl-3 text-[11px] leading-relaxed text-zinc-400">
            {data.summary.confidence.note}
          </p>
        )}
      </header>

      {isClarification && (
        <ClarificationCard
          prompt={clarificationPrompt}
          field={clarificationField}
          language={responseLanguage}
          onSelect={onSend}
        />
      )}

      {data.safety?.level === "caution" && <SafetyNotice safety={data.safety} language={responseLanguage} />}

      {canonicalModules.length > 0 ? (
        <div>
          {!canonicalModules.some((m) => m.type === "stage_gallery") && ((data.images && data.images.length > 0) || (p?.images && p.images.length > 0)) && (
            <PlantVisualGallery images={p?.images?.length ? p.images : data.images || []} language={responseLanguage} />
          )}
          {canonicalModules.map((module) => <ModuleView key={module.id} module={module} language={responseLanguage} />)}
        </div>
      ) : (
        <LegacyContent data={data} />
      )}

      {Boolean(data.search_images?.length) && <SearchImageGallery images={data.search_images || []} language={responseLanguage} />}
      <Sources data={data} language={responseLanguage} />

      {showReasoning && data.trace && (
        <details className="border-t border-white/[0.08] py-4">
          <summary className="cursor-pointer select-none text-[11px] font-medium uppercase text-zinc-500 hover:text-zinc-300">{responseLanguage === "en" ? "Execution details" : responseLanguage === "hi" ? "निष्पादन विवरण" : "कार्यवाही तपशील"}</summary>
          <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-[11px] sm:grid-cols-4">
            <Meta label="Search" value={data.grounding?.status} />
            <Meta label="Graph" value={data.outcome} />
            <Meta label="Mode" value={data.trace.mode} />
            <Meta label="Model" value={data.trace.model} />
            <Meta label="Latency" value={data.trace.latency_ms != null ? `${Math.round(data.trace.latency_ms)} ms` : undefined} />
            <Meta label="Cache" value={data.trace.cached ? "Hit" : "Miss"} />
          </dl>
        </details>
      )}

      {showRecommendations && <FollowUpRow items={followUps} onSend={onSend} language={responseLanguage} />}
    </div>
  );
}

function ResponseHeader({ kind, source, confidence }: { kind: string; source?: string; confidence?: string }) {
  return (
    <div className="flex min-h-7 flex-wrap items-center gap-x-3 gap-y-1 border-b border-white/[0.08] pb-2 text-[10px] uppercase">
      <span className="font-semibold text-[#D6FF3A]">{kind}</span>
      {confidence && <span className="text-zinc-400">{confidence}</span>}
      {source && <span className="max-w-full truncate font-mono text-zinc-600" title={source}>{source}</span>}
    </div>
  );
}

function SafetyNotice({ safety, language }: { safety: NonNullable<ChatResponse["safety"]>; language: string }) {
  return (
    <aside className="border-y border-amber-400/25 bg-amber-400/[0.05] py-4" aria-label="Safety notice">
      <h4 className="text-[12px] font-semibold text-amber-200">{language === "en" ? "Safety before application" : language === "hi" ? "उपयोग से पहले सुरक्षा" : "वापरापूर्वी सुरक्षा"}</h4>
      <ul className="mt-2 space-y-1.5">
        {safety.notices?.slice(0, 3).map((notice, index) => (
          <li key={index} className="flex gap-2 text-[11.5px] leading-relaxed text-zinc-300">
            <span className="mt-[7px] h-1 w-1 shrink-0 bg-amber-300" />
            <span>{notice}</span>
          </li>
        ))}
      </ul>
      {safety.escalation && <p className="mt-2 text-[11.5px] leading-relaxed text-amber-100/80">{safety.escalation}</p>}
    </aside>
  );
}

function ModuleView({ module, language }: { module: ResponseModule; language: string }) {
  if (module.type === "stage_gallery") {
    return <PlantVisualGallery stages={module.stages || []} title={module.title} summary={module.summary} language={language} />;
  }

  if (module.type === "action_plan") {
    return (
      <ModuleShell module={module}>
        <ol className="grid border-l border-t border-white/[0.08] sm:grid-cols-3">
          {(module.items || []).map((item, index) => (
            <li key={item.id} className="min-w-0 border-b border-r border-white/[0.08] px-3 py-3">
              <div className="flex items-center gap-2">
                <span className="font-mono text-[10px] text-[#D6FF3A]">{String(index + 1).padStart(2, "0")}</span>
                {item.timing && <span className="text-[10px] font-semibold uppercase text-zinc-400">{item.timing}</span>}
              </div>
              <SafeText value={item.detail} className="mt-2 text-[12px] leading-relaxed text-zinc-300" />
            </li>
          ))}
        </ol>
      </ModuleShell>
    );
  }

  if (module.type === "treatment_options") {
    const groups = groupItems(module.items || []);
    return (
      <ModuleShell module={module}>
        <div className="divide-y divide-white/[0.08] border-y border-white/[0.08]">
          {groups.map(([category, items]) => (
            <div key={category} className="grid gap-2 py-3 sm:grid-cols-[150px_1fr]">
              <p className="text-[10px] font-semibold uppercase text-zinc-500">{categoryLabel(category, language)}</p>
              <ItemList items={items} />
            </div>
          ))}
        </div>
      </ModuleShell>
    );
  }

  if (module.type === "nutrition_plan") {
    return (
      <ModuleShell module={module}>
        <div className="overflow-x-auto border-y border-white/[0.08]">
          <table className="w-full table-fixed text-left">
            <tbody className="divide-y divide-white/[0.08]">
              {(module.items || []).map((item) => (
                <tr key={item.id}>
                  <th className="w-28 align-top px-2 py-3 text-[10px] font-semibold uppercase text-emerald-300 sm:w-36">{item.timing || item.label || "Plan"}</th>
                  <td className="px-2 py-3 text-[12px] leading-relaxed text-zinc-300">
                    <SafeText value={item.detail || [item.value, item.unit].filter(Boolean).join(" ")} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </ModuleShell>
    );
  }

  return (
    <ModuleShell module={module}>
      <ItemList items={module.items || []} numbered={module.type === "eligibility_steps"} />
    </ModuleShell>
  );
}

function ModuleShell({ module, children }: { module: ResponseModule; children: React.ReactNode }) {
  const id = `section-${module.id || module.type}`;
  return (
    <section id={id} className="border-t border-white/[0.08] py-5 scroll-mt-20">
      <div className="mb-3">
        <h4 className="text-[13px] font-semibold text-zinc-100">{module.title}</h4>
        {module.summary && <p className="mt-1 max-w-2xl text-[11.5px] leading-relaxed text-zinc-400">{module.summary}</p>}
      </div>
      {children}
    </section>
  );
}

function ItemList({ items, numbered = false }: { items: ResponseItem[]; numbered?: boolean }) {
  return (
    <ul className="space-y-2">
      {items.map((item, index) => (
        <li key={item.id} className="flex gap-2.5 text-[12px] leading-relaxed text-zinc-300">
          <span className={cn("mt-[7px] shrink-0", numbered ? "mt-0 font-mono text-[10px] text-zinc-500" : "h-1 w-1 bg-zinc-600")}>
            {numbered ? String(index + 1).padStart(2, "0") : ""}
          </span>
          <div className="min-w-0">
            {item.label && <p className="mb-0.5 text-[11px] font-semibold text-zinc-200">{item.label}</p>}
            <SafeText value={item.detail || [item.value, item.unit].filter(Boolean).join(" ")} />
            {item.caution && <p className="mt-1 text-[10.5px] text-amber-200/80">{item.caution}</p>}
          </div>
        </li>
      ))}
    </ul>
  );
}

function SafeText({ value, className }: { value?: string; className?: string }) {
  if (!value) return null;
  return <div className={className} dangerouslySetInnerHTML={{ __html: renderSafeInline(value) }} />;
}

function groupItems(items: ResponseItem[]): [string, ResponseItem[]][] {
  const order = ["management", "cultural_biological", "chemical", "safety"];
  const groups = new Map<string, ResponseItem[]>();
  items.forEach((item) => {
    const category = item.category || "management";
    groups.set(category, [...(groups.get(category) || []), item]);
  });
  return [...groups.entries()].sort(([a], [b]) => order.indexOf(a) - order.indexOf(b));
}

function categoryLabel(category: string, language: string) {
  if (language !== "en") {
    if (category === "cultural_biological") return "जैविक / सांस्कृतिक";
    if (category === "chemical") return "रासायनिक, लेबल तपासा";
    if (category === "safety") return "सुरक्षा";
    return "शेत व्यवस्थापन";
  }
  if (category === "cultural_biological") return "Cultural / biological";
  if (category === "chemical") return "Chemical, label check";
  if (category === "safety") return "Safety";
  return "Field management";
}

function LegacyContent({ data }: { data: ChatResponse }) {
  const p = data.premium;
  const images = p?.images?.length ? p.images : data.images || [];
  return (
    <>
      {images.length > 0 && <PlantVisualGallery images={images} />}
      {p?.sections?.map((section, index) => (
        <section key={index} className="border-t border-white/[0.08] py-4">
          <h4 className="text-[12px] font-semibold text-zinc-200">{section.title}</h4>
          <SafeText value={section.content} className="mt-2 whitespace-pre-line text-[12px] leading-relaxed text-zinc-300" />
        </section>
      ))}
      {!p && data.answer && <SafeText value={data.answer} className="pb-4 text-[15px] leading-[1.75] text-zinc-100" />}
      {p?.reference && <p className="border-t border-white/[0.08] py-3 text-[10.5px] text-zinc-500">{p.reference}</p>}
    </>
  );
}

function Sources({ data, language }: { data: ChatResponse; language: string }) {
  if (!data.sources?.length) return null;
  return (
    <section className="border-t border-white/[0.08] pt-4 pb-2">
      <div className="flex items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
          {language === "en" ? "Sources & references" : language === "hi" ? "स्रोत और संदर्भ" : "स्रोत व संदर्भ"} ({data.sources.length})
        </span>
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {data.sources.map((source, index) => {
          const sourceUrl = safeWebUrl(source.url);
          let domain = "";
          if (source.url) {
            try {
              domain = new URL(source.url).hostname.replace(/^www\./, "");
            } catch {
              domain = "web";
            }
          }
          return (
            <div
              key={source.id || index}
              className="group flex flex-col justify-between rounded-lg border border-white/[0.08] bg-white/[0.02] p-2.5 transition hover:border-emerald-500/30 hover:bg-white/[0.04]"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="line-clamp-2 text-[12px] font-medium leading-snug text-zinc-200 group-hover:text-emerald-300">
                  {source.title}
                </span>
                {sourceUrl && (
                  <a
                    href={sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="shrink-0 rounded p-1 text-zinc-400 transition hover:text-emerald-300"
                    title="Open research publication"
                  >
                    <span className="text-xs">↗</span>
                  </a>
                )}
              </div>
              {source.excerpt && <p className="mt-2 text-xs leading-relaxed text-zinc-400">{source.excerpt}</p>}
              {source.fetched_at && <p className="mt-1 text-[10px] text-zinc-500">{language === "hi" ? "प्राप्त" : language === "mr" ? "मिळवले" : "Retrieved"}: {source.fetched_at}</p>}
              <div className="mt-2 flex items-center justify-between gap-2 text-[10.5px] text-zinc-400">
                {domain ? (
                  <span className="inline-flex items-center gap-1 rounded bg-white/[0.05] px-1.5 py-0.5 font-mono text-[10px] text-sky-400">
                    🌐 {domain}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded bg-white/[0.05] px-1.5 py-0.5 text-[10px] text-zinc-400">
                    📚 {source.publisher || "Source"}
                  </span>
                )}
                {sourceUrl && (
                  <a
                    href={sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="text-[10px] text-sky-400/80 hover:underline"
                  >
                    View publication
                  </a>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function Meta({ label, value }: { label: string; value?: string }) {
  if (!value) return null;
  return <div><dt className="text-zinc-600">{label}</dt><dd className="mt-0.5 break-words font-mono text-zinc-300">{value}</dd></div>;
}

function FollowUpRow({ items, onSend, language }: { items: { text: string; query: string }[]; onSend: (query: string) => void; language: string }) {
  return (
    <section className="border-t border-white/[0.08] pt-5">
      <h4 className="mb-2 text-[10px] font-semibold uppercase text-zinc-500">{language === "en" ? "Continue with" : language === "hi" ? "आगे पूछें" : "पुढे विचारा"}</h4>
      <div className="grid gap-2 sm:grid-cols-2">
        {items.map((item) => (
          <button
            key={item.query}
            type="button"
            onClick={() => onSend(item.query)}
            className="group flex min-h-11 w-full items-center justify-between gap-3 rounded-[6px] border border-white/[0.09] bg-white/[0.025] px-3 py-2.5 text-left text-[12px] leading-snug text-zinc-300 transition hover:border-[#D6FF3A]/35 hover:bg-[#D6FF3A]/[0.05] hover:text-white"
          >
            <span>{item.text}</span>
            <span aria-hidden="true" className="shrink-0 text-zinc-600 group-hover:text-[#D6FF3A]">→</span>
          </button>
        ))}
      </div>
    </section>
  );
}
