import DOMPurify from "dompurify";
import { useState } from "react";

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
import type { ChatResponse } from "../types";
import { cn } from "../lib/cn";
import { renderSafeInline } from "../lib/format";
import { WeatherChart, type ForecastDay } from "./WeatherChart";
import { RealisticWeatherAtmosphere } from "./weather/RealisticWeatherAtmosphere";
import { RealisticWeatherHero } from "./weather/RealisticWeatherHero";
import { WeatherTelemetryGrid } from "./weather/WeatherTelemetryGrid";
import { detectWeatherState, getLocalizedCondition } from "./weather/weatherStateDetector";

type Forecast = {
  city?: string;
  region?: string;
  current_temp?: number | null;
  current_condition?: string;
  weathercode?: number | null;
  high?: number | null;
  low?: number | null;
  precip_today_mm?: number | null;
  precip_prob_today?: number | null;
  wind_kmh?: number | null;
  total_rain_mm?: number | null;
  rainy_days?: number | null;
  humidity?: number | null;
  apparent_temp?: number | null;
  hours?: Array<{
    time?: string; temp?: number | null; rain?: number | null; code?: number | null;
    precip_prob?: number | null; precip_mm?: number | null; weathercode?: number | null;
  }>;
  days?: ForecastDay[];
  narrative?: string;
  farm_tip?: string;
  provider?: string;
};

function getAdvisoryNarrative(text?: string): string | null {
  if (!text) return null;
  const str = text.trim();
  // If it's the legacy raw string with ISO dates, omit text since the graph visualizes it
  if (str.includes("Forecast rainfall") && /\d{4}-\d{2}-\d{2}:/.test(str)) {
    return null;
  }
  // If it contains the full markdown answer table, extract the clean outlook bullet
  if (str.includes("| :--- |") || str.includes("### ⛅")) {
    const outlookMatch = str.match(/•\s*\*\*(?:साप्ताहिक अंदाज दृष्टिक्षेप|साप्ताहिक मौसम दृष्टिकोण|Weekly weather outlook)\*\*:\s*(.+?)(?:\n|$)/i);
    return outlookMatch ? outlookMatch[1].trim() : null;
  }
  return str;
}

function weekdayLabel(iso?: string, language = "en"): string {
  if (!iso) return "—";
  try {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString(`${language}-IN`, { weekday: "short" });
  } catch {
    return iso.slice(5);
  }
}

function longDayLabel(iso?: string, language = "en"): string {
  if (!iso) return "";
  try {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString(`${language}-IN`, { weekday: "long" });
  } catch {
    return iso;
  }
}

function n(v: number | null | undefined, digits = 0): string {
  if (v == null || Number.isNaN(Number(v))) return "—";
  return Number(v).toFixed(digits);
}

export function WeatherCard({ data }: { data?: ChatResponse | null }) {
  const [selectedDayIdx, setSelectedDayIdx] = useState<number>(0);

  const lang = data?.language === "hi" ? "hi" : data?.language === "mr" ? "mr" : "en";
  const t = lang === "hi" ? {
    weather: "मौसम",
    forecast: "लाइव मौसम रडार",
    high: "अधिकतम",
    low: "न्यूनतम",
    rain: "वर्षा",
    tip: "कृषि सलाह",
    days: "दिन",
    city: "अपना शहर या जिला बताएं।",
    outlook: "साप्ताहिक मौसम दृष्टिकोण",
    nowViewing: "पूर्वानुमान दृश्य",
    backToToday: "आज पर लौटें",
    liveTelemetry: "लाइव मौसम टेलीमेट्री",
  } : lang === "mr" ? {
    weather: "हवामान",
    forecast: "लाइव्ह हवामान रडार",
    high: "कमाल",
    low: "किमान",
    rain: "पाऊस",
    tip: "कृषी सल्ला",
    days: "दिवस",
    city: "आपले शहर किंवा जिल्हा सांगा.",
    outlook: "साप्ताहिक अंदाज दृष्टिक्षेप",
    nowViewing: "दिवसाची पाहणी",
    backToToday: "आज पहा",
    liveTelemetry: "लाइव्ह हवामान माहिती",
  } : {
    weather: "Weather",
    forecast: "Live Weather Radar",
    high: "High",
    low: "Low",
    rain: "Precipitation",
    tip: "Farm Tip",
    days: "days",
    city: "Please provide your city or district.",
    outlook: "Weekly Weather Outlook",
    nowViewing: "Viewing Forecast",
    backToToday: "Back to Today",
    liveTelemetry: "Live Meteorological Telemetry",
  };

  if (data?.status === "needs_context" || data?.status === "unavailable" || data?.status === "error") {
    return (
      <div className="premium-card grain-subtle relative overflow-hidden rounded-2xl p-5">
        <div className="art-placeholder pointer-events-none absolute inset-0 opacity-[0.08]" />
        <div className="relative flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl border border-amber-500/20 bg-amber-500/10 text-lg backdrop-blur-xl">🌱</span>
          <p className="whitespace-pre-wrap text-[13.5px] leading-relaxed text-[var(--kv-ink)]">{data.summary?.answer || data.answer || t.city}</p>
        </div>
      </div>
    );
  }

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

  // Active day selection (defaults to 0 for today)
  const isViewingFuture = selectedDayIdx > 0 && selectedDayIdx < days.length;
  const activeDay = days[selectedDayIdx] || d0 || {};

  const currentTemp = isViewingFuture
    ? (activeDay.max_temp ?? d0?.max_temp ?? 25)
    : (forecast?.current_temp ?? (meta.current_temp as number) ?? d0?.max_temp ?? 25);

  const activeHigh = isViewingFuture
    ? (activeDay.max_temp ?? d0?.max_temp)
    : (forecast?.high ?? (meta.high as number) ?? d0?.max_temp);

  const activeLow = isViewingFuture
    ? (activeDay.min_temp ?? d0?.min_temp)
    : (forecast?.low ?? (meta.low as number) ?? d0?.min_temp);

  const activeCond = isViewingFuture
    ? (activeDay.condition || "—")
    : (forecast?.current_condition || (meta.current_condition as string) || activeDay.condition || "—");

  const activeCode = isViewingFuture
    ? (activeDay.weathercode ?? d0?.weathercode)
    : (forecast?.weathercode ?? (meta.weathercode as number) ?? d0?.weathercode);

  const activePrecipProb = isViewingFuture
    ? (activeDay.precip_prob ?? d0?.precip_prob)
    : (forecast?.precip_prob_today ?? (meta.precip_prob_today as number) ?? 10);

  const activePrecipMm = isViewingFuture
    ? (activeDay.precipitation ?? d0?.precipitation)
    : (forecast?.precip_today_mm ?? (meta.precip_today_mm as number) ?? 0);

  const activeWind = isViewingFuture
    ? (activeDay.wind_max ?? 12)
    : (forecast?.wind_kmh ?? (meta.wind_kmh as number) ?? 11);

  const activeHumidity = forecast?.humidity ?? 79;
  const activeApparent = forecast?.apparent_temp ?? null;

  // Real Prediction-Based State Detection
  const activeState = detectWeatherState({
    code: activeCode,
    condition: activeCond,
    rainMm: activePrecipMm,
    precipProb: activePrecipProb,
    windKmh: activeWind,
  });

  const displayCondition = getLocalizedCondition(
    activeState,
    lang,
    activePrecipProb,
    activePrecipMm
  );

  const narrative = forecast?.narrative || p?.direct_answer || data?.answer || "";
  const tip = forecast?.farm_tip || String(meta.farm_tip || "");
  const askCity = Boolean(meta.ask_city_hint);

  return (
    <div className="weather-card premium-card grain-subtle group relative overflow-hidden rounded-[28px] border border-[var(--weather-card-border)] bg-[image:var(--weather-card-bg)] backdrop-blur-[32px] shadow-[var(--weather-card-shadow)]">
      {/* 1. Realistic Animated Weather Atmosphere Engine (Synced with Real State) */}
      <RealisticWeatherAtmosphere
        code={activeCode}
        condition={activeCond}
        rainMm={activePrecipMm}
        precipProb={activePrecipProb}
        windKmh={activeWind}
      />

      {/* 2. Top Header & Live Telemetry Radar Pills */}
      <div className="relative z-10 flex items-center justify-between gap-2 px-5 pt-5 sm:px-6">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--weather-radar-border)] bg-[var(--weather-radar-bg)] px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[var(--weather-radar-fg)] backdrop-blur-xl">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--weather-radar-fg)]" />
          {t.forecast}
        </span>

        <div className="flex items-center gap-2">
          {isViewingFuture && (
            <button
              type="button"
              onClick={() => setSelectedDayIdx(0)}
              className="rounded-full border border-[var(--weather-surface-border)] bg-[var(--weather-pill-bg)] px-2.5 py-1 text-[10px] font-bold tracking-tight text-[var(--theme-primary)] hover:bg-[var(--weather-surface-hover)] transition-all backdrop-blur-xl"
            >
              ⟲ {t.backToToday}
            </button>
          )}
          <span className="rounded-full border border-[var(--weather-surface-border)] bg-[var(--weather-pill-bg)] px-3.5 py-1.5 text-[11px] font-semibold tracking-tight text-[var(--weather-ink-soft)] backdrop-blur-xl shadow-sm">
            📍 {city} {t.weather}
          </span>
        </div>
      </div>

      {/* 3. Hero Section: 3D Animated Realistic Weather & Giant Temperature */}
      <div className="relative z-10 px-6 pb-2 pt-5 sm:px-7 sm:pt-6">
        <div className="flex items-center justify-between">
          <p className="text-[12px] font-semibold tracking-wide text-[var(--weather-ink-muted)]">
            {longDayLabel(activeDay?.date || d0?.date, lang)}
            <span className="mx-1.5 opacity-50">•</span>
            <span className="text-[var(--weather-ink-soft)]">{city}{region ? `, ${region}` : ""}</span>
          </p>
          {isViewingFuture && (
            <span className="rounded-md border border-[var(--weather-radar-border)] bg-[var(--weather-radar-bg)] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[var(--weather-radar-fg)]">
              {t.nowViewing}
            </span>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4 sm:gap-6">
            {/* 3D Realistic Weather Hero Graphic (Accurately reflecting state) */}
            <RealisticWeatherHero
              code={activeCode}
              condition={activeCond}
              rainMm={activePrecipMm}
              precipProb={activePrecipProb}
              windKmh={activeWind}
              size="lg"
            />

            {/* Giant Dynamic Temperature & Realistic Condition */}
            <div className="flex flex-col">
              <div className="flex items-start">
                <span className="font-display text-6xl sm:text-7xl font-extrabold tracking-tight text-[var(--weather-ink)]">
                  {n(currentTemp as number)}
                </span>
                <span className="ml-1 text-2xl sm:text-3xl font-medium text-[var(--weather-ink-muted)]">
                  °C
                </span>
              </div>
              <p className="text-[17px] sm:text-[19px] font-bold tracking-tight text-[var(--weather-ink-soft)]">
                {displayCondition}
              </p>
            </div>
          </div>

          {/* High / Low Quick Badges */}
          <div className="flex items-center gap-2">
            <div className="rounded-2xl border border-[var(--weather-surface-border)] bg-[var(--weather-pill-bg)] px-3 py-2 text-center backdrop-blur-xl">
              <span className="text-[10px] font-semibold uppercase text-[var(--weather-ink-muted)] block">{t.high}</span>
              <span className="text-sm font-bold text-[var(--weather-accent-high)] font-mono">{n(activeHigh as number)}°</span>
            </div>
            <div className="rounded-2xl border border-[var(--weather-surface-border)] bg-[var(--weather-pill-bg)] px-3 py-2 text-center backdrop-blur-xl">
              <span className="text-[10px] font-semibold uppercase text-[var(--weather-ink-muted)] block">{t.low}</span>
              <span className="text-sm font-bold text-[var(--weather-accent-low)] font-mono">{n(activeLow as number)}°</span>
            </div>
          </div>
        </div>

        {/* 4. Super Max Telemetry Dashboard (Wind Turbine, Rain Gauge, RealFeel, Krushi Spray Advisory) */}
        <WeatherTelemetryGrid
          currentTemp={currentTemp as number}
          high={activeHigh as number}
          low={activeLow as number}
          precipProb={activePrecipProb as number}
          precipMm={activePrecipMm as number}
          windKmh={activeWind as number}
          humidity={activeHumidity}
          apparentTemp={activeApparent}
          lang={lang}
        />
      </div>

      {/* 4.5. Google Weather-Style Hourly Forecast Strip (Next 8 Hours) */}
      {Array.isArray(forecast?.hours) && forecast.hours.length > 0 && !isViewingFuture && (
        <div className="relative z-10 mx-5 mt-4 sm:mx-6">
          <div className="flex items-center justify-between pb-2 text-[11px] font-bold uppercase tracking-wider text-[var(--weather-ink-muted)]">
            <span className="flex items-center gap-1.5">
              <span className="text-[var(--weather-accent-low)]">⏱️</span>
              {lang === "mr" ? "ताशी हवामान अंदाज" : lang === "hi" ? "घंटेवार मौसम पूर्वानुमान" : "Hourly Forecast"}
            </span>
            <span className="text-[10px] text-[var(--weather-ink-muted)] font-normal opacity-80">
              {lang === "mr" ? "पुढील काही तास" : lang === "hi" ? "अगले कुछ घंटे" : "Next 8 Hours"}
            </span>
          </div>

          <div className="no-scrollbar flex gap-2 overflow-x-auto rounded-[20px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] p-2.5 backdrop-blur-xl shadow-inner">
            {forecast.hours.map((h, idx) => {
              const timeLabel = (() => {
                if (!h.time) return idx === 0 ? "Now" : `+${idx}h`;
                try {
                  const hour = parseInt(h.time.slice(11, 13), 10);
                  const period = hour >= 12 ? "pm" : "am";
                  const h12 = hour % 12 === 0 ? 12 : hour % 12;
                  return idx === 0 ? (lang === "mr" ? "आता" : lang === "hi" ? "अभी" : "Now") : `${h12} ${period}`;
                } catch {
                  return h.time.slice(11, 16);
                }
              })();

              const hProb = typeof h.precip_prob === "number" ? Math.round(h.precip_prob) : 0;
              const hTemp = typeof h.temp === "number" ? Math.round(h.temp) : null;

              return (
                <div
                  key={h.time || idx}
                  className={cn(
                    "flex w-[4.4rem] shrink-0 flex-col items-center gap-1 rounded-[14px] px-1.5 py-2 transition-all",
                    idx === 0
                      ? "bg-[var(--weather-surface-hover)] border border-[var(--weather-surface-border)] shadow-sm"
                      : "hover:bg-[var(--weather-surface-hover)]"
                  )}
                >
                  <span className={cn(
                    "text-[10px] font-bold tracking-tight",
                    idx === 0 ? "text-[var(--weather-accent-high)]" : "text-[var(--weather-ink-muted)]"
                  )}>
                    {timeLabel}
                  </span>

                  <div className="h-7 w-7 flex items-center justify-center overflow-hidden">
                    <RealisticWeatherHero
                      code={h.weathercode}
                      rainMm={h.precip_mm}
                      precipProb={h.precip_prob}
                      size="sm"
                    />
                  </div>

                  {hProb > 0 ? (
                    <span className={cn(
                      "text-[9.5px] font-bold",
                      hProb >= 40 ? "text-[var(--weather-accent-rain)]" : "text-[var(--weather-ink-muted)]"
                    )}>
                      {hProb}%
                    </span>
                  ) : (
                    <span className="text-[9.5px] text-[var(--weather-ink-muted)] opacity-60 font-medium">0%</span>
                  )}

                  <span className="text-[12px] font-bold font-mono text-[var(--weather-ink)]">
                    {hTemp != null ? `${hTemp}°` : "—"}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 5. Synchronized Interactive 7-Day Forecast Strip */}
      <div className="relative z-10 mt-5">
        <div className="flex items-center justify-between px-6 pb-2 text-[11px] font-bold uppercase tracking-wider text-[var(--weather-ink-muted)]">
          <span>{lang === "mr" ? "साप्ताहिक दिवस निवड" : lang === "hi" ? "साप्ताहिक दिन चयन" : "7-Day Forecast Strip"}</span>
          <span className="text-[10px] text-[var(--weather-ink-muted)] opacity-80 normal-case font-medium">
            {lang === "mr" ? "कोणत्याही दिवसावर स्पर्श करून पाहणी करा" : lang === "hi" ? "दिन पर टैप कर मौसम देखें" : "Tap any day to inspect"}
          </span>
        </div>

        <div className="no-scrollbar flex gap-2.5 overflow-x-auto px-5 pb-3 sm:px-6">
          {days.map((d, i) => {
            const isSelected = selectedDayIdx === i;
            const wet = Number(d.precipitation || 0) >= 1 || Number(d.precip_prob || 0) >= 40;

            return (
              <button
                type="button"
                key={d.date || i}
                onClick={() => setSelectedDayIdx(i)}
                className={cn(
                  "group/day relative flex w-[5.1rem] shrink-0 cursor-pointer flex-col items-center gap-1.5 rounded-[18px] border px-2 py-3 backdrop-blur-xl transition-all duration-300 sm:w-[5.4rem]",
                  isSelected
                    ? "weather-day-selected border-[#D6FF3A]/60 bg-gradient-to-b from-[#D6FF3A]/20 via-emerald-500/10 to-transparent shadow-[0_0_24px_-6px_rgba(214,255,58,0.45)] ring-2 ring-[#D6FF3A]/50 scale-[1.03]"
                    : "border-[var(--weather-surface-border)] bg-[var(--weather-surface)] hover:border-[var(--weather-radar-border)] hover:bg-[var(--weather-surface-hover)]"
                )}
              >
                {/* Active Indicator Dot */}
                {isSelected && (
                  <span className="absolute -top-1 right-2 h-2 w-2 rounded-full bg-[var(--weather-accent-high)] shadow-[0_0_8px_var(--weather-accent-high)]" />
                )}

                <span
                  className={cn(
                    "text-[11px] font-bold uppercase tracking-wider transition-colors",
                    isSelected ? "text-[var(--weather-accent-high)]" : "text-[var(--weather-ink-muted)] group-hover/day:text-[var(--weather-ink)]"
                  )}
                >
                  {weekdayLabel(d.date, lang)}
                </span>

                {/* Mini Realistic Hero Icon */}
                <div className="h-8 w-8 flex items-center justify-center overflow-hidden">
                  <RealisticWeatherHero
                    code={d.weathercode}
                    condition={d.condition}
                    rainMm={d.precipitation}
                    precipProb={d.precip_prob}
                    windKmh={d.wind_max}
                    size="sm"
                  />
                </div>

                {d.precip_prob != null && (
                  <span
                    className={cn(
                      "rounded-full px-1.5 py-0.5 text-[10px] font-bold",
                      wet ? "bg-[var(--weather-radar-bg)] text-[var(--weather-radar-fg)] border border-[var(--weather-radar-border)]" : "text-[var(--weather-ink-muted)]"
                    )}
                  >
                    {n(d.precip_prob, 0)}%
                  </span>
                )}

                <div className="flex items-baseline gap-1 text-[13px] font-bold tracking-tight text-[var(--weather-ink)]">
                  <span>{n(d.max_temp as number)}°</span>
                  <span className="text-[10.5px] font-normal text-[var(--weather-ink-muted)]">{n(d.min_temp as number)}°</span>
                </div>

                {d.precipitation != null && Number(d.precipitation) > 0 && (
                  <span className="rounded-full bg-[var(--weather-radar-bg)] border border-[var(--weather-radar-border)] px-1.5 py-0.5 text-[9.5px] font-bold font-mono text-[var(--weather-radar-fg)]">
                    {n(d.precipitation as number, 1)}mm
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <p className="relative z-10 px-6 pt-1 text-[10px] font-medium tracking-wide text-[var(--weather-ink-muted)] sm:px-7">
        {forecast?.provider || "Open-Meteo"} • {days.length} {t.days} • Asia/Kolkata
        {meta.total_rain_mm != null && (
          <span> • Total ~{String(meta.total_rain_mm)}mm • {String(meta.rainy_days ?? "—")} wet</span>
        )}
      </p>

      {/* 6. Interactive Visual Weather Graph */}
      {days.length >= 2 ? (
        <div className="relative z-10">
          <WeatherChart
            days={days}
            lang={lang}
            totalRain={forecast?.total_rain_mm ?? (meta.total_rain_mm as number | null)}
          />
        </div>
      ) : null}

      {/* 7. Concise Agricultural Advisory Narrative if present */}
      {(() => {
        const adv = getAdvisoryNarrative(narrative);
        if (!adv) return null;
        return (
          <div className="relative z-10 mx-5 mt-3 rounded-[18px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] px-4 py-3 backdrop-blur-xl sm:mx-6 shadow-inner">
            <div
              className="text-[12.5px] leading-relaxed text-[var(--weather-ink-soft)] sm:text-[13px]"
              dangerouslySetInnerHTML={{ __html: safeSanitize(renderSafeInline(adv)) }}
            />
          </div>
        );
      })()}

      {/* 8. Farm Tip Box */}
      {tip && (
        <div className="weather-farm-tip relative z-10 mx-5 mt-3 rounded-[18px] border border-emerald-500/25 bg-gradient-to-br from-emerald-500/[0.1] to-emerald-600/[0.04] px-5 py-4 backdrop-blur-xl shadow-[0_0_24px_-8px_rgba(16,185,129,0.25),inset_0_1px_0_0_rgba(255,255,255,0.06)] sm:mx-6">
          <p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-300">
            <span>🌾</span> {t.tip}
          </p>
          <p className="mt-2 text-[13px] leading-relaxed text-[var(--weather-ink-soft)]">{tip}</p>
        </div>
      )}

      {askCity && (
        <p className="relative z-10 px-6 pb-2 pt-4 text-[11px] font-medium text-[var(--amber)] sm:px-7">{t.city}</p>
      )}

      <div className="h-5" />
    </div>
  );
}
