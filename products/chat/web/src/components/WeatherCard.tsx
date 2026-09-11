import type { ChatResponse } from "../types";
import { cn } from "../lib/cn";
import { renderSafeInline } from "../lib/format";
type ForecastDay = { date?: string; max_temp?: number | null; min_temp?: number | null; precipitation?: number | null; precip_prob?: number | null; wind_max?: number | null; condition?: string; weathercode?: number | null; };
type Forecast = { city?: string; region?: string; current_temp?: number | null; current_condition?: string; weathercode?: number | null; high?: number | null; low?: number | null; precip_today_mm?: number | null; precip_prob_today?: number | null; wind_kmh?: number | null; total_rain_mm?: number | null; rainy_days?: number | null; days?: ForecastDay[]; narrative?: string; farm_tip?: string; provider?: string; };

function cleanWeatherNarrative(text?: string, lang = "en"): string {
  if (!text) return "";
  const str = text.trim();
  // Format legacy unformatted single-line text with dates
  if (str.includes("Forecast rainfall") && /\d{4}-\d{2}-\d{2}:/.test(str)) {
    const totalRainMatch = str.match(/(?:Forecast rainfall|अंदाजित पाऊस|अनुमानित वर्षा)[:\s]*([\d.]+\s*mm)/i);
    const totalRain = totalRainMatch ? totalRainMatch[1] : null;
    const dateRegex = /(\d{4}-\d{2}-\d{2}):\s*(?:Temperature|तापमान)?\s*([\d.–-]+)\s*°?C?;\s*(?:Forecast rainfall|अंदाजित पाऊस|अनुमानित वर्षा)\s*([\d.]+\s*mm)?/gi;
    const items: string[] = [];
    let match: RegExpExecArray | null;
    while ((match = dateRegex.exec(str)) !== null) {
      items.push(`• **${match[1].slice(5)}:** ${match[2]}°C | 🌧️ ${match[3] || "0 mm"}`);
    }
    const rainLabel = lang === "hi" ? "कुल अनुमानित वर्षा" : lang === "mr" ? "एकूण अंदाजित पाऊस" : "Total estimated rainfall";
    const header = totalRain ? `• **${rainLabel}:** ${totalRain}` : "";
    return [header, ...items].filter(Boolean).join("\n");
  }
  return str;
}
function iconForCode(code?: number | null, condition?: string): string {
  if (code == null) { if (condition?.includes("🌧") || condition?.includes("⛈")) return "🌧️"; if (condition?.includes("⛅") || condition?.includes("☁")) return "⛅"; if (condition?.includes("🌫")) return "🌫️"; return "🌤️"; }
  if (code === 0) return "☀️"; if (code <= 2) return "⛅"; if (code === 3) return "☁️"; if (code >= 45 && code <= 48) return "🌫️"; if (code >= 51 && code <= 67) return "🌧️"; if (code >= 71 && code <= 77) return "❄️"; if (code >= 80 && code <= 82) return "🌦️"; if (code >= 95) return "⛈️"; return "🌤️";
}
function weekdayLabel(iso?: string, language = "en"): string { if (!iso) return "—"; try { const d = new Date(iso + "T12:00:00"); return d.toLocaleDateString(`${language}-IN`, { weekday: "short" }); } catch { return iso.slice(5); } }
function longDayLabel(iso?: string, language = "en"): string { if (!iso) return ""; try { const d = new Date(iso + "T12:00:00"); return d.toLocaleDateString(`${language}-IN`, { weekday: "long" }); } catch { return iso; } }
function n(v: number | null | undefined, digits = 0): string { if (v == null || Number.isNaN(Number(v))) return "—"; return Number(v).toFixed(digits); }
export function WeatherCard({ data }: { data?: ChatResponse | null }) {
  const lang = data?.language === "hi" ? "hi" : data?.language === "mr" ? "mr" : "en";
  const t = lang === "hi" ? {weather:"मौसम", forecast:"मौसम पूर्वानुमान", high:"अधिकतम", low:"न्यूनतम", rain:"वर्षा", tip:"कृषि सलाह", days:"दिन", city:"अपना शहर या जिला बताएं।", outlook:"साप्ताहिक मौसम दृष्टिकोण"} : lang === "mr" ? {weather:"हवामान", forecast:"हवामान अंदाज", high:"कमाल", low:"किमान", rain:"पाऊस", tip:"कृषी सल्ला", days:"दिवस", city:"आपले शहर किंवा जिल्हा सांगा.", outlook:"साप्ताहिक अंदाज दृष्टिक्षेप"} : {weather:"Weather", forecast:"Weather forecast", high:"High", low:"Low", rain:"Precipitation", tip:"Farm tip", days:"days", city:"Please provide your city or district.", outlook:"Weekly Weather Outlook"};
  if (data?.status === "needs_context" || data?.status === "unavailable" || data?.status === "error") return <p className="whitespace-pre-wrap text-sm">{data.summary?.answer || data.answer || t.city}</p>;
  const p = data?.premium;
  const meta = (p?.meta || {}) as Record<string, unknown>;
  const forecast = (meta.forecast || null) as Forecast | null;
  let days: ForecastDay[] = forecast?.days || [];

  // Fallback: Parse days from sections if forecast.days is not available
  if (days.length === 0 && Array.isArray(p?.sections)) {
    days = p.sections
      .filter((s: any) => s.title && String(s.title).includes("📅"))
      .map((s: any) => {
        const date = String(s.title).replace(/^📅\s*/, "").trim();
        const content = String(s.content || "");
        const tempMatch = content.match(/([\d.]+)\s*°?C?\s*-\s*([\d.]+)/);
        const rainMatch = content.match(/पाऊस:\s*([\d.]+)/i) || content.match(/([\d.]+)\s*mm/i);
        const condLine = content.split("\n")[0] || "";
        return {
          date,
          min_temp: tempMatch ? parseFloat(tempMatch[1]) : null,
          max_temp: tempMatch ? parseFloat(tempMatch[2]) : null,
          precipitation: rainMatch ? parseFloat(rainMatch[1]) : null,
          condition: condLine,
        };
      });
  }

  const city = forecast?.city || String(meta.city || "—");
  const region = forecast?.region || "";
  const d0 = days[0];
  const temp = forecast?.current_temp ?? (meta.current_temp as number) ?? d0?.max_temp;
  const high = forecast?.high ?? (meta.high as number) ?? d0?.max_temp;
  const low = forecast?.low ?? (meta.low as number) ?? d0?.min_temp;
  const cond = forecast?.current_condition || (meta.current_condition as string) || d0?.condition || "—";
  const code = forecast?.weathercode ?? (meta.weathercode as number) ?? d0?.weathercode;
  const precipProb = forecast?.precip_prob_today ?? (meta.precip_prob_today as number) ?? d0?.precip_prob;
  const narrative = forecast?.narrative || p?.direct_answer || data?.answer || "";
  const tip = forecast?.farm_tip || String(meta.farm_tip || "");
  const askCity = Boolean(meta.ask_city_hint);
  return (
    <div className="weather-card group relative overflow-hidden rounded-[24px] border border-white/[0.08] bg-gradient-to-b from-[rgba(12,20,14,0.9)] to-[rgba(7,11,8,0.9)] backdrop-blur-[24px] shadow-[0_16px_48px_-16px_rgba(0,0,0,0.6),inset_0_1px_0_0_rgba(255,255,255,0.06)]">
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-emerald-500/[0.04] via-transparent to-[#D6FF3A]/[0.02]" />
      <div className="relative flex items-center justify-between gap-2 px-5 pt-5 sm:px-6">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-gradient-to-br from-emerald-500/15 to-emerald-600/10 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-300 shadow-[0_0_12px_-4px_rgba(16,185,129,0.4)] backdrop-blur-xl"><span className="h-1 w-1 animate-pulse rounded-full bg-emerald-400" /> {t.forecast}</span>
        <span className="rounded-full border border-white/[0.08] bg-white/[0.04] px-3.5 py-1.5 text-[11px] font-semibold tracking-tight text-zinc-300 backdrop-blur-xl">{city} {t.weather}</span>
      </div>
      <div className="relative px-6 pb-2 pt-6 sm:px-7 sm:pt-7">
        <p className="text-[12px] font-medium tracking-wide text-zinc-500">{longDayLabel(d0?.date, lang)} <span className="text-zinc-600">•</span> {city}{region ? `, ${region}` : ""}</p>
        <div className="mt-4 flex flex-wrap items-end gap-4 sm:gap-5">
          <span className="text-6xl leading-none drop-shadow-[0_0_20px_rgba(255,255,255,0.15)] sm:text-7xl" aria-hidden>{iconForCode(code as number | null, cond)}</span>
          <div className="flex items-baseline gap-1.5"><span className="font-display text-6xl font-bold tracking-tighter text-white sm:text-7xl">{n(temp as number)}</span><span className="text-xl font-medium text-zinc-500 sm:text-2xl">°C</span></div>
        </div>
        <p className="mt-4 text-[18px] font-bold tracking-tight text-zinc-100 sm:text-[20px]">{String(cond).replace(/^[\p{Emoji}\s]+/u, "") || cond}</p>
        <div className="mt-2 flex flex-wrap gap-3 text-[12px] font-medium text-zinc-500"><span className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.06] bg-white/[0.04] px-2.5 py-1 backdrop-blur-xl">{t.high}: {n(high as number)}°</span><span className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.06] bg-white/[0.04] px-2.5 py-1 backdrop-blur-xl">{t.low}: {n(low as number)}°</span><span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 backdrop-blur-xl", precipProb != null && Number(precipProb) > 40 ? "border-sky-500/20 bg-sky-500/10 text-sky-300" : "border-white/[0.06] bg-white/[0.04] text-zinc-500")}>{t.rain}: {precipProb != null ? `${n(precipProb as number, 0)}%` : "—"}</span></div>
      </div>
      <div className="no-scrollbar mt-5 flex gap-2 overflow-x-auto px-4 pb-3 sm:px-5">
        {days.map((d, i) => {
          const wet = Number(d.precipitation || 0) >= 1 || Number(d.precip_prob || 0) >= 40;
          return (
            <div key={d.date || i} className={cn("group/day relative flex w-[5rem] shrink-0 flex-col items-center gap-1.5 rounded-[16px] border px-2 py-3.5 backdrop-blur-xl transition-all duration-300 sm:w-[5.25rem]", i === 0 ? "border-[#D6FF3A]/20 bg-gradient-to-b from-[#D6FF3A]/15 to-emerald-500/10 shadow-[0_0_20px_-8px_rgba(214,255,58,0.3),inset_0_1px_0_0_rgba(255,255,255,0.08)]" : "border-white/[0.04] bg-white/[0.02] hover:border-white/[0.08] hover:bg-white/[0.05]")}>
              <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 group-[.group\/day]:text-zinc-400">{weekdayLabel(d.date, lang)}</span>
              <span className="text-2xl leading-none drop-shadow-sm">{iconForCode(d.weathercode, d.condition)}</span>
              {d.precip_prob != null && <span className={cn("rounded-full px-1.5 py-0.5 text-[10px] font-bold", wet ? "bg-sky-500/15 text-sky-400" : "text-zinc-600")}>{n(d.precip_prob, 0)}%</span>}
              <span className="text-[14px] font-bold tracking-tight text-zinc-100">{n(d.max_temp as number)}°</span>
              <span className="text-[11px] font-medium text-zinc-500">{n(d.min_temp as number)}°</span>
              {d.precipitation != null && Number(d.precipitation) > 0 && <span className="rounded-full bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-bold text-sky-400">{n(d.precipitation as number, 1)}mm</span>}
            </div>
          );
        })}
      </div>
      <p className="px-6 pt-1 text-[10px] font-medium tracking-wide text-zinc-600 sm:px-7">{forecast?.provider || "Open-Meteo"} • {days.length} {t.days} • Asia/Kolkata {meta.total_rain_mm != null && <span> • Total ~{String(meta.total_rain_mm)}mm • {String(meta.rainy_days ?? "—")} wet</span>}</p>
      {narrative && (
        <div className="mx-5 mt-4 rounded-[16px] border border-white/[0.08] bg-gradient-to-br from-black/40 via-black/20 to-black/30 p-5 backdrop-blur-xl sm:mx-6 shadow-inner">
          <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-wider text-sky-400 mb-2.5">
            <span className="text-sm">🌤️</span>
            <span>{t.outlook}</span>
          </div>
          <div
            className="text-[13.5px] leading-relaxed text-zinc-200 sm:text-[14px] whitespace-pre-line"
            dangerouslySetInnerHTML={{ __html: renderSafeInline(cleanWeatherNarrative(narrative, lang)) }}
          />
        </div>
      )}
      {tip && <div className="mx-5 mt-3 rounded-[16px] border border-emerald-500/20 bg-gradient-to-br from-emerald-500/[0.08] to-emerald-600/[0.04] px-5 py-4 backdrop-blur-xl shadow-[0_0_20px_-8px_rgba(16,185,129,0.2),inset_0_1px_0_0_rgba(255,255,255,0.04)] sm:mx-6"><p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-400"><span>🌾</span> {t.tip}</p><p className="mt-2 text-[13px] leading-relaxed text-zinc-300">{tip}</p></div>}
      {askCity && <p className="px-6 pb-2 pt-4 text-[11px] font-medium text-amber-300/70 sm:px-7">{t.city}</p>}
      <div className="h-5" />
    </div>
  );
}
