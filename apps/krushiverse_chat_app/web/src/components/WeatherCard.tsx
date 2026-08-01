import type { ChatResponse } from "../types";
import { cn } from "../lib/cn";

type ForecastDay = {
  date?: string;
  max_temp?: number | null;
  min_temp?: number | null;
  precipitation?: number | null;
  precip_prob?: number | null;
  wind_max?: number | null;
  condition?: string;
  weathercode?: number | null;
};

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
  days?: ForecastDay[];
  narrative?: string;
  farm_tip?: string;
  provider?: string;
};

function iconForCode(code?: number | null, condition?: string): string {
  if (code == null) {
    if (condition?.includes("🌧") || condition?.includes("⛈")) return "🌧️";
    if (condition?.includes("⛅") || condition?.includes("☁")) return "⛅";
    if (condition?.includes("🌫")) return "🌫️";
    return "🌤️";
  }
  if (code === 0) return "☀️";
  if (code <= 2) return "⛅";
  if (code === 3) return "☁️";
  if (code >= 45 && code <= 48) return "🌫️";
  if (code >= 51 && code <= 67) return "🌧️";
  if (code >= 71 && code <= 77) return "❄️";
  if (code >= 80 && code <= 82) return "🌦️";
  if (code >= 95) return "⛈️";
  return "🌤️";
}

function weekdayLabel(iso?: string): string {
  if (!iso) return "—";
  try {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString("en-IN", { weekday: "short" });
  } catch {
    return iso.slice(5);
  }
}

function longDayLabel(iso?: string): string {
  if (!iso) return "";
  try {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString("en-IN", { weekday: "long" });
  } catch {
    return iso;
  }
}

function n(v: number | null | undefined, digits = 0): string {
  if (v == null || Number.isNaN(Number(v))) return "—";
  return Number(v).toFixed(digits);
}

/** Google Weather–style premium card for 7-day live forecast */
export function WeatherCard({ data }: { data?: ChatResponse | null }) {
  const p = data?.premium;
  const meta = (p?.meta || {}) as Record<string, unknown>;
  const forecast = (meta.forecast || null) as Forecast | null;
  const days = forecast?.days || [];
  const city = forecast?.city || String(meta.city || "Pune");
  const region = forecast?.region || "Maharashtra";
  const d0 = days[0];
  const temp = forecast?.current_temp ?? d0?.max_temp;
  const high = forecast?.high ?? d0?.max_temp;
  const low = forecast?.low ?? d0?.min_temp;
  const cond = forecast?.current_condition || d0?.condition || "—";
  const code = forecast?.weathercode ?? d0?.weathercode;
  const precipProb = forecast?.precip_prob_today ?? d0?.precip_prob;
  const narrative = forecast?.narrative || p?.direct_answer || data?.answer || "";
  const tip = forecast?.farm_tip || String(meta.farm_tip || "");
  const askCity = Boolean(meta.ask_city_hint);

  return (
    <div className="weather-card overflow-hidden rounded-3xl border border-white/[0.07] bg-gradient-to-b from-[#0c1410] to-[#070b08]">
      {/* Header pill */}
      <div className="flex items-center justify-between gap-2 px-4 pt-4 sm:px-5">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/12 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-emerald-400">
          Weather · Live
        </span>
        <span className="rounded-full border border-white/[0.08] bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-zinc-400">
          {city} weather
        </span>
      </div>

      {/* Hero */}
      <div className="px-5 pb-2 pt-5 sm:px-6 sm:pt-6">
        <p className="text-[13px] text-zinc-500">
          {longDayLabel(d0?.date)}
          <span className="text-zinc-600"> · </span>
          {city}
          {region ? `, ${region}` : ""}
        </p>
        <div className="mt-3 flex flex-wrap items-end gap-3 sm:gap-4">
          <span className="text-5xl leading-none sm:text-6xl" aria-hidden>
            {iconForCode(code as number | null, cond)}
          </span>
          <div className="flex items-baseline gap-1">
            <span className="font-display text-5xl font-semibold tracking-tight text-white sm:text-6xl">
              {n(temp as number)}
            </span>
            <span className="text-lg text-zinc-500 sm:text-xl">°C</span>
          </div>
        </div>
        <p className="mt-3 text-[17px] font-semibold text-zinc-100 sm:text-lg">
          {String(cond).replace(/^[\p{Emoji}\s]+/u, "") || cond}
        </p>
        <p className="mt-1 text-[13px] text-zinc-500">
          High: {n(high as number)}°{"  "}
          Low: {n(low as number)}°{"  "}
          Precip: {precipProb != null ? `${n(precipProb as number, 0)}%` : "—"}
        </p>
      </div>

      {/* 7-day strip */}
      <div className="no-scrollbar mt-4 flex gap-1 overflow-x-auto px-3 pb-2 sm:px-4">
        {days.map((d, i) => {
          const wet = Number(d.precipitation || 0) >= 1 || Number(d.precip_prob || 0) >= 40;
          return (
            <div
              key={d.date || i}
              className={cn(
                "flex w-[4.4rem] shrink-0 flex-col items-center gap-1.5 rounded-2xl px-1.5 py-3 sm:w-[4.75rem]",
                i === 0 ? "bg-white/[0.06] ring-1 ring-white/[0.08]" : "bg-transparent"
              )}
            >
              <span className="text-[11px] font-medium text-zinc-500">{weekdayLabel(d.date)}</span>
              <span className="text-xl leading-none">{iconForCode(d.weathercode, d.condition)}</span>
              {d.precip_prob != null && (
                <span className={cn("text-[11px] font-semibold", wet ? "text-sky-400" : "text-zinc-600")}>
                  {n(d.precip_prob, 0)}%
                </span>
              )}
              <span className="text-[13px] font-semibold text-zinc-100">{n(d.max_temp as number)}°</span>
              <span className="text-[11px] text-zinc-600">{n(d.min_temp as number)}°</span>
              {d.precipitation != null && Number(d.precipitation) > 0 && (
                <span className="text-[10px] text-sky-500/90">{n(d.precipitation as number, 1)}mm</span>
              )}
            </div>
          );
        })}
      </div>

      <p className="px-5 pt-1 text-[10px] text-zinc-600 sm:px-6">
        {forecast?.provider || "Open-Meteo"} · 7-day · Asia/Kolkata
        {meta.total_rain_mm != null && (
          <span>
            {" "}
            · Total rain ~{String(meta.total_rain_mm)} mm · {String(meta.rainy_days ?? "—")} wet days
          </span>
        )}
      </p>

      {/* Narrative */}
      {narrative && (
        <div className="mx-4 mt-4 rounded-2xl border border-white/[0.05] bg-black/25 px-4 py-3.5 sm:mx-5">
          <p className="text-[13.5px] leading-relaxed text-zinc-300 sm:text-[14px]">{narrative}</p>
        </div>
      )}

      {tip && (
        <div className="mx-4 mt-2.5 rounded-2xl border border-emerald-500/15 bg-emerald-500/[0.06] px-4 py-3 sm:mx-5">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-emerald-400/90">
            🌾 Farm tip
          </p>
          <p className="mt-1 text-[13px] leading-relaxed text-zinc-300">{tip}</p>
        </div>
      )}

      {askCity && (
        <p className="px-5 pb-1 pt-3 text-[11px] text-amber-200/70 sm:px-6">
          City not specified — Pune default. Try «नाशिक हवामान» or enable GPS.
        </p>
      )}

      <div className="h-4" />
    </div>
  );
}
