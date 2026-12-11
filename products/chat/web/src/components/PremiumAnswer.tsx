import DOMPurify from "dompurify";
import type { ChatResponse, ResponseItem, ResponseModule } from "../types";
import { formatSourceLabel, renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";
import { WeatherCard } from "./WeatherCard";
import { SearchImageGallery } from "./SearchImageGallery";
import { safeWebUrl } from "../lib/responseLanguage";
import { PlantVisualGallery } from "./PlantVisualGallery";
import { getContextRecommendations } from "../lib/recommendations";
import { ClarificationCard } from "./ClarificationCard";
import { VisionScanCard } from "./VisionScanCard";

export function getFollowUpsForResponse(
  data?: ChatResponse | null,
  lang: "mr" | "hi" | "en" = "mr",
): { text: string; query: string; icon?: string; image?: string }[] {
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
  return getContextRecommendations(queryText, answerText, lang).map((item) => ({
    text: item.text,
    query: item.text,
    icon: item.icon,
    image: item.image,
  }));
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
    <div className="space-y-3">
      <ResponseHeader
        kind={kindLabel}
        source={sourceLabel}
        confidence={confidenceText(data, responseLanguage)}
        trustStatus={
          data.photo_quality === "poor"
            ? (responseLanguage === "hi" ? "फ़ोटो पुनः लें" : responseLanguage === "en" ? "Retake photo" : "फोटो पुन्हा काढा")
            : data.offline_fallback
            ? (responseLanguage === "hi" ? "ऑफलाइन स्कैन" : responseLanguage === "en" ? "Offline scan" : "ऑफलाइन स्कॅन")
            : data.is_vision_diagnosis && !data.is_neural_cv
            ? (responseLanguage === "hi" ? "प्राथमिक स्कैन" : responseLanguage === "en" ? "Spectral scan" : "प्राथमिक स्कॅन")
            : "Verified"
        }
      />

      <VisionScanCard data={data} language={responseLanguage} />

      <header className="premium-card grain-subtle relative overflow-hidden p-5 sm:p-6">
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[var(--theme-primary)]/[0.03] via-transparent to-emerald-500/[0.02]" />
        <div className="relative">
          {title && <h3 className="font-display text-[17px] font-bold leading-snug tracking-tight text-[var(--kv-ink)] sm:text-[18.5px]">{title}</h3>}
          {answerText && (
            <div
              className="answer-body prose-kv mt-3 whitespace-pre-wrap text-[15px] leading-[1.78] text-[var(--kv-ink)] sm:text-[15.5px]"
              dangerouslySetInnerHTML={{ __html: renderSafeInline(answerText) }}
            />
          )}
          {data.summary?.confidence?.note && (
            <p className="mt-4 rounded-xl border border-sky-500/20 bg-sky-500/10 px-3 py-2 text-[11px] leading-relaxed text-[var(--kv-ink-soft)] backdrop-blur-xl">
              {data.summary.confidence.note}
            </p>
          )}
        </div>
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
        <div className="space-y-3">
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
        <details className="premium-card p-4">
          <summary className="cursor-pointer select-none text-[11px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)] hover:text-[var(--kv-ink)]">{responseLanguage === "en" ? "Execution details" : responseLanguage === "hi" ? "निष्पादन विवरण" : "कार्यवाही तपशील"}</summary>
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

function ResponseHeader({
  kind,
  source,
  confidence,
  trustStatus = "Verified",
}: {
  kind: string;
  source?: string;
  confidence?: string;
  trustStatus?: string;
}) {
  const isVerified = trustStatus === "Verified";
  return (
    <div className="relative overflow-hidden rounded-2xl border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] px-4 py-2.5 shadow-sm backdrop-blur-xl transition-all duration-300 hover:border-[#059669]/35 hover:shadow-[0_6px_20px_-8px_rgba(11,107,69,0.16)]">
      <div className="kv-hairline-shimmer pointer-events-none absolute inset-x-4 top-0 h-[1.5px] rounded-full bg-gradient-to-r from-transparent via-[#059669]/45 via-[#0D9488]/45 to-transparent" />
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#0B6B45]/[0.05] via-[#0D9488]/[0.03] to-[#D97706]/[0.04]" />
      <div className="relative flex flex-wrap items-center gap-2 text-[10.5px] font-bold uppercase tracking-wider">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#0B6B45]/30 bg-gradient-to-r from-[#0B6B45] via-[#059669] to-[#0D9488] px-3 py-1 text-white shadow-[0_2px_8px_-2px_rgba(11,107,69,0.32)]">
          <span className="h-1.5 w-1.5 rounded-full bg-white/90" />
          {kind}
        </span>
        {confidence && <span className="rounded-full border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] px-2.5 py-1 font-semibold text-[var(--kv-ink-soft)] backdrop-blur-xl">{confidence}</span>}
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 font-mono text-[9.5px]",
            isVerified
              ? "overview-badge-emerald"
              : "kv-chip--amber bg-amber-500/10"
          )}
        >
          <span className={cn("h-1 w-1 rounded-full", isVerified ? "bg-emerald-500" : "bg-amber-500")} />
          {trustStatus}
        </span>
        {source && <span className="ml-auto max-w-[46%] truncate rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] px-2.5 py-1 font-mono text-[10px] font-medium normal-case tracking-normal text-[var(--kv-ink-soft)] backdrop-blur-xl" title={source}>{source}</span>}
      </div>
    </div>
  );
}

function SafetyNotice({ safety, language }: { safety: NonNullable<ChatResponse["safety"]>; language: string }) {
  return (
    <aside className="kv-safety-banner relative overflow-hidden rounded-2xl border border-amber-500/30 bg-amber-500/[0.07] p-4 shadow-sm backdrop-blur-xl" aria-label="Safety notice">
      <h4 className="relative flex items-center gap-1.5 text-[12px] font-bold tracking-tight text-[var(--kv-ink)]"><span className="flex h-5 w-5 items-center justify-center rounded-full border border-amber-500/30 bg-amber-500/15 text-[11px]">⚠️</span>{language === "en" ? "Safety before application" : language === "hi" ? "उपयोग से पहले सुरक्षा" : "वापरापूर्वी सुरक्षा"}</h4>
      <ul className="relative mt-3 space-y-2">
        {safety.notices?.slice(0, 3).map((notice, index) => (
          <li key={index} className="flex gap-2.5 rounded-xl border border-amber-500/15 bg-[var(--kv-menu-bg)] px-3 py-2 text-[11.5px] leading-relaxed text-[var(--kv-ink-soft)] backdrop-blur-xl">
            <span className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
            <span>{notice}</span>
          </li>
        ))}
      </ul>
      {safety.escalation && <p className="relative mt-3 rounded-xl border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-[11.5px] leading-relaxed text-[var(--kv-ink)]">{safety.escalation}</p>}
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
        <ol className="grid gap-2 sm:grid-cols-3">
          {(module.items || []).map((item, index) => (
            <li key={item.id} className="group/item relative overflow-hidden rounded-2xl border border-[var(--kv-menu-border)] bg-[var(--kv-panel-bg)] p-3.5 backdrop-blur-xl transition hover:border-[var(--theme-primary)]/35 hover:bg-[var(--kv-menu-bg)]">
              <div className="flex items-center gap-2">
                <span className="flex h-6 w-6 items-center justify-center rounded-full border border-[var(--theme-primary)]/25 bg-[var(--theme-primary)]/10 font-mono text-[10px] font-bold text-[var(--theme-primary)]">{String(index + 1).padStart(2, "0")}</span>
                {item.timing && <span className="rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[var(--kv-ink-soft)]">{item.timing}</span>}
              </div>
              <SafeText value={item.detail} className="mt-2.5 text-[12.5px] leading-relaxed text-[var(--kv-ink-soft)]" />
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
        <div className="space-y-3">
          {groups.map(([category, items]) => (
            <div key={category} className="rounded-2xl border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] p-3.5 backdrop-blur-xl">
              <p className="mb-2 flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]"><span className="h-1 w-1 rounded-full bg-emerald-400" />{categoryLabel(category, language)}</p>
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
        <div className="overflow-hidden rounded-2xl border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] backdrop-blur-xl">
          <table className="w-full table-fixed text-left">
            <tbody className="divide-y divide-[var(--kv-menu-border)]">
              {(module.items || []).map((item) => (
                <tr key={item.id} className="transition hover:bg-[var(--kv-menu-bg)]">
                  <th className="w-28 align-top bg-[var(--kv-panel-bg)] px-3 py-3.5 text-[10px] font-bold uppercase tracking-wider text-emerald-300 sm:w-36 border-r border-[var(--kv-menu-border)]">{item.timing || item.label || "Plan"}</th>
                  <td className="px-3 py-3.5 text-[12.5px] leading-relaxed text-[var(--kv-ink-soft)]">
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

function moduleToneClass(module: ResponseModule): string {
  const tone = (module.tone || "").toLowerCase();
  if (module.type === "notice" || tone === "caution" || tone === "warning") return "kv-module-amber";
  if (module.type === "forecast" || module.type === "checklist") return "kv-module-sky";
  if (module.type === "action_plan" || module.type === "eligibility_steps" || module.type === "key_points") return "kv-module-violet";
  return "kv-module-emerald";
}

function ModuleShell({ module, children }: { module: ResponseModule; children: React.ReactNode }) {
  const id = `section-${module.id || module.type}`;
  return (
    <section id={id} className={cn("premium-card grain-subtle group relative overflow-hidden p-5 sm:p-6 scroll-mt-20 transition-premium hover:border-[#059669]/30", moduleToneClass(module))}>
      <div className="pointer-events-none absolute inset-x-5 top-0 h-[2px] rounded-full bg-gradient-to-r from-transparent via-[#059669]/55 via-[#0D9488]/55 to-transparent opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
      <div className="kv-module-wash pointer-events-none absolute inset-0 bg-gradient-to-br from-[#0B6B45]/[0.035] via-transparent to-[#0D9488]/[0.045] opacity-0 transition duration-500 group-hover:opacity-100" />
      <div className="relative mb-4 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h4 className="flex items-center gap-2 text-[13.5px] font-bold tracking-tight text-[var(--kv-ink)]">
            <span className="kv-module-icon flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border border-[#0B6B45]/25 bg-gradient-to-br from-[#0B6B45]/12 via-[#059669]/10 to-[#0D9488]/12 text-[11px] text-[#0B6B45] shadow-sm transition-transform duration-300 group-hover:scale-105 group-hover:border-[#059669]/45">✦</span>
            <span className="truncate">{module.title}</span>
          </h4>
          {module.summary && <p className="mt-1.5 max-w-2xl text-[12.5px] leading-relaxed text-[var(--kv-ink-soft)] line-clamp-3">{module.summary}</p>}
        </div>
        <span className="kv-module-badge hidden shrink-0 rounded-full border border-[#0B6B45]/20 bg-gradient-to-r from-[#0B6B45]/[0.06] to-[#0D9488]/[0.06] px-2.5 py-1 font-mono text-[10px] font-semibold text-[var(--kv-ink-soft)] backdrop-blur-xl sm:inline-block">{module.type}</span>
      </div>
      <div className="relative">{children}</div>
    </section>
  );
}

function ItemList({ items, numbered = false }: { items: ResponseItem[]; numbered?: boolean }) {
  return (
    <ul className="space-y-2">
      {items.map((item, index) => (
        <li key={item.id} className="flex gap-2.5 rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] px-3 py-2.5 text-[12.5px] leading-relaxed text-[var(--kv-ink-soft)] backdrop-blur-xl transition hover:border-[var(--kv-panel-border)] hover:bg-[var(--kv-menu-bg)]">
          <span className={cn("mt-1 shrink-0 flex h-5 w-5 items-center justify-center rounded-full border text-[10px] font-bold", numbered ? "border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] font-mono text-[var(--kv-ink-soft)]" : "border-emerald-500/20 bg-emerald-500/10 text-emerald-400")}>
            {numbered ? String(index + 1).padStart(2, "0") : "•"}
          </span>
          <div className="min-w-0 flex-1">
            {item.label && <p className="mb-1 text-[12px] font-bold tracking-tight text-[var(--kv-ink)]">{item.label}</p>}
            <SafeText value={item.detail || [item.value, item.unit].filter(Boolean).join(" ")} className="text-[12.5px] leading-relaxed text-[var(--kv-ink-soft)]" />
            {item.caution && <p className="mt-2 rounded-lg border border-amber-500/15 bg-amber-500/10 px-2.5 py-1.5 text-[11px] leading-relaxed text-amber-200/90">{item.caution}</p>}
          </div>
        </li>
      ))}
    </ul>
  );
}

function safeSanitize(html: string): string {
  try {
    const anyPurify: any = DOMPurify as any;
    const fn = anyPurify?.sanitize ?? anyPurify?.default?.sanitize;
    if (typeof fn === "function") {
      const ctx = anyPurify?.sanitize ? anyPurify : anyPurify?.default;
      return fn.call(ctx, html);
    }
    return html;
  } catch {
    return html;
  }
}

function SafeText({ value, className }: { value?: string; className?: string }) {
  if (!value) return null;
  return <div className={className} dangerouslySetInnerHTML={{ __html: safeSanitize(renderSafeInline(value)) }} />;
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
    <div className="space-y-3">
      {images.length > 0 && <PlantVisualGallery images={images} />}
      {p?.sections?.map((section, index) => (
        <section key={index} className="premium-card p-4">
          <h4 className="flex items-center gap-2 text-[12.5px] font-bold tracking-tight text-[var(--kv-ink)]"><span className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A]" />{section.title}</h4>
          <SafeText value={section.content} className="mt-2 whitespace-pre-line text-[13px] leading-relaxed text-[var(--kv-ink-soft)]" />
        </section>
      ))}
      {!p && data.answer && <div className="premium-card p-4"><SafeText value={data.answer} className="text-[15px] leading-[1.75] text-[var(--kv-ink)]" /></div>}
      {p?.reference && <p className="rounded-xl border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] px-3 py-2.5 text-[10.5px] leading-relaxed text-[var(--kv-ink-dim)] backdrop-blur-xl">{p.reference}</p>}
    </div>
  );
}

function Sources({ data, language }: { data: ChatResponse; language: string }) {
  if (!data.sources?.length) return null;
  return (
    <section className="premium-card p-4">
      <div className="flex items-center justify-between gap-2 text-[11px] font-bold uppercase tracking-wider text-[var(--kv-ink-soft)]">
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]"></span>
          {language === "en" ? "Sources & references" : language === "hi" ? "स्रोत और संदर्भ" : "स्रोत व संदर्भ"} ({data.sources.length})
        </span>
        <span className="rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] px-2 py-0.5 font-mono text-[10px] normal-case tracking-normal text-[var(--kv-ink-dim)]">verified</span>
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
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-[var(--kv-menu-border)] bg-[var(--kv-panel-bg)] p-3.5 backdrop-blur-xl transition hover:border-emerald-500/20 hover:bg-[var(--kv-menu-bg)] hover:shadow-[0_8px_24px_-12px_rgba(0,201,80,0.18)]"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="line-clamp-2 text-[12.5px] font-semibold leading-snug text-[var(--kv-ink)] group-hover:text-[var(--kv-ink)]">
                  {source.title}
                </span>
                {sourceUrl && (
                  <a
                    href={sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="flex h-7 w-7 shrink-0 items-center justify-center rounded-xl border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] text-[var(--kv-ink-soft)] backdrop-blur-xl transition hover:border-emerald-500/20 hover:bg-emerald-500/15 hover:text-emerald-300"
                    title="Open research publication"
                  >
                    <span className="text-xs">↗</span>
                  </a>
                )}
              </div>
              {source.excerpt && <p className="mt-2 line-clamp-3 text-[12px] leading-relaxed text-[var(--kv-ink-soft)]">{source.excerpt}</p>}
              {source.fetched_at && <p className="mt-1.5 text-[10px] font-mono text-[var(--kv-ink-dim)]">{language === "hi" ? "प्राप्त" : language === "mr" ? "मिळवले" : "Retrieved"}: {source.fetched_at}</p>}
              <div className="mt-3 flex items-center justify-between gap-2 text-[10.5px] text-[var(--kv-ink-soft)]">
                {domain ? (
                  <span className="inline-flex items-center gap-1 rounded-full border border-sky-500/20 bg-sky-500/10 px-2 py-0.5 font-mono text-[10px] font-bold text-sky-300">
                    🌐 {domain}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] px-2 py-0.5 text-[10px] text-[var(--kv-ink-soft)]">
                    📚 {source.publisher || "Source"}
                  </span>
                )}
                {sourceUrl && (
                  <a
                    href={sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-panel-bg)] px-2 py-0.5 text-[10px] font-bold text-sky-300 hover:bg-sky-500/15"
                  >
                    View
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
  return <div><dt className="text-[var(--kv-ink-dim)]">{label}</dt><dd className="mt-0.5 break-words font-mono text-[var(--kv-ink-soft)]">{value}</dd></div>;
}

function FollowUpRow({
  items,
  onSend,
  language,
}: {
  items: { text: string; query: string; icon?: string; image?: string }[];
  onSend: (query: string) => void;
  language: string;
}) {
  return (
    <section className="premium-card p-4">
      <h4 className="mb-3 flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-[var(--kv-ink-dim)]">
        <span className="h-1 w-1 rounded-full bg-[var(--theme-primary)]" />
        {language === "en" ? "Continue with" : language === "hi" ? "आगे पूछें" : "पुढे विचारा"}
      </h4>
      <div className="grid gap-2 sm:grid-cols-2">
        {items.map((item) => (
          <button
            key={item.query}
            type="button"
            onClick={() => onSend(item.query)}
            className="group flex min-h-12 w-full items-center justify-between gap-3 rounded-2xl border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] p-2.5 sm:px-3.5 sm:py-3 text-left text-[12.5px] font-medium leading-snug text-[var(--kv-ink-soft)] shadow-sm backdrop-blur-xl transition hover:border-[var(--theme-primary)] hover:bg-[var(--kv-menu-bg)] hover:text-[var(--kv-ink)]"
          >
            <div className="flex items-center gap-2.5 min-w-0 flex-1">
              {item.image ? (
                <span className="relative flex h-8 w-8 sm:h-9 sm:w-9 shrink-0 overflow-hidden rounded-xl border border-[var(--theme-primary)]/30 shadow-sm">
                  <img
                    src={item.image}
                    alt=""
                    loading="lazy"
                    className="h-full w-full object-cover"
                    style={{ width: "36px", height: "36px", maxWidth: "36px", maxHeight: "36px" }}
                    onError={(e) => {
                      e.currentTarget.parentElement?.classList.add("hidden");
                    }}
                  />
                </span>
              ) : item.icon ? (
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--kv-chip-bg)] text-sm">
                  {item.icon}
                </span>
              ) : null}
              <span className="truncate">{item.text}</span>
            </div>
            <span aria-hidden="true" className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] text-[var(--kv-ink-dim)] backdrop-blur-xl transition group-hover:border-[var(--theme-primary)] group-hover:bg-[var(--theme-primary)] group-hover:text-[var(--theme-primary-fg)]">
              →
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
