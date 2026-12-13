import { useState } from "react";
import { cn } from "../lib/cn";

export type ForecastDay = {
  date?: string;
  max_temp?: number | null;
  min_temp?: number | null;
  precipitation?: number | null;
  precip_prob?: number | null;
  wind_max?: number | null;
  condition?: string;
  weathercode?: number | null;
};

interface WeatherChartProps {
  days: ForecastDay[];
  lang?: string;
  totalRain?: number | null;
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

function shortDateLabel(iso?: string): string {
  if (!iso) return "";
  try {
    const parts = iso.split("-");
    return `${parts[2] || ""}/${parts[1] || ""}`;
  } catch {
    return iso.slice(5);
  }
}

function getSmoothSplinePath(points: { x: number; y: number }[], isArea = false, bottomY = 190): string {
  if (!points || points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;

  let d = `M ${points[0].x} ${points[0].y}`;
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[i === 0 ? 0 : i - 1];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[i + 2 < points.length ? i + 2 : i + 1];

    const cp1x = p1.x + (p2.x - p0.x) / 6;
    const cp1y = p1.y + (p2.y - p0.y) / 6;
    const cp2x = p2.x - (p3.x - p1.x) / 6;
    const cp2y = p2.y - (p3.y - p1.y) / 6;

    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
  }

  if (isArea) {
    const last = points[points.length - 1];
    const first = points[0];
    d += ` L ${last.x} ${bottomY} L ${first.x} ${bottomY} Z`;
  }

  return d;
}

export function WeatherChart({ days, lang = "en", totalRain }: WeatherChartProps) {
  const [activeMode, setActiveMode] = useState<"temp" | "rain" | "combined">("combined");
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);

  if (!days || days.length < 2) {
    return null as unknown as JSX.Element; // keeps contract: renderToString == "" for <2 days (skeleton shown via parent)
  }

  const t = lang === "hi" ? {
    title: "साप्ताहिक मौसम ग्राफ",
    combined: "📊 संयुक्त (तापमान व वर्षा)",
    temp: "🌡️ तापमान",
    rain: "🌧️ वर्षा",
    high: "अधिकतम",
    low: "न्यूनतम",
    prob: "संभावना",
    peakRain: "सर्वाधिक वर्षा",
    totalRain: "कुल अनुमानित वर्षा",
    tapTip: "दैनिक विवरण देखने के लिए किसी भी दिन पर टैप करें",
  } : lang === "mr" ? {
    title: "साप्ताहिक हवामान आलेख",
    combined: "📊 एकत्रित (तापमान व पाऊस)",
    temp: "🌡️ तापमान",
    rain: "🌧️ पाऊस",
    high: "कमाल",
    low: "किमान",
    prob: "शक्यता",
    peakRain: "सर्वाधिक पाऊस",
    totalRain: "एकूण अंदाजित पाऊस",
    tapTip: "तपशील पाहण्यासाठी कोणत्याही दिवसावर स्पर्श करा",
  } : {
    title: "Weekly Weather Trend",
    combined: "📊 Combined (Temp & Rain)",
    temp: "🌡️ Temperature",
    rain: "🌧️ Rainfall",
    high: "High",
    low: "Low",
    prob: "Chance",
    peakRain: "Peak Rain",
    totalRain: "Total Estimated Rain",
    tapTip: "Tap any day column to inspect details",
  };

  // Dimensions
  const svgWidth = 540;
  const svgHeight = 200;
  const paddingLeft = 40;
  const paddingRight = 40;
  const paddingTop = 26;
  const plotWidth = svgWidth - paddingLeft - paddingRight;

  // Compute temperature limits
  let minT = Infinity;
  let maxT = -Infinity;
  // Honest aggregates from measured day values only. Declarative shape also
  // avoids TS narrowing `peakRainDay` to never (assignments used to live
  // inside a forEach closure). Unknown stays unknown — totals are summed
  // from measured days or passed via prop, never estimated as maxRain*2.5.
  const measuredRains: Array<{ idx: number; rain: number; date: string }> = days
    .map((d, i) => ({
      idx: i,
      rain: typeof d.precipitation === "number" ? d.precipitation : NaN,
      date: d.date || "",
    }))
    .filter((r) => Number.isFinite(r.rain) && r.rain > 0);
  const peakRainDay = measuredRains.length
    ? measuredRains.reduce((a, b) => (b.rain > a.rain ? b : a))
    : null;
  const maxRain = peakRainDay ? peakRainDay.rain : 0;
  const summedRain = measuredRains.length
    ? Math.round(measuredRains.reduce((a, b) => a + b.rain, 0) * 10) / 10
    : null;

  for (const d of days) {
    if (typeof d.min_temp === "number" && d.min_temp < minT) minT = d.min_temp;
    if (typeof d.max_temp === "number" && d.max_temp > maxT) maxT = d.max_temp;
  }

  if (minT === Infinity) minT = 18;
  if (maxT === -Infinity) maxT = 32;
  const tempSpan = Math.max(maxT - minT, 4);
  const minBound = minT - 1.5;
  const maxBound = maxT + 2.5;
  const range = maxBound - minBound;

  // Temperature plot Y range
  const tempPlotHeight = activeMode === "combined" ? 95 : 120;
  const tempBaseY = paddingTop + tempPlotHeight;

  // Rain plot Y range
  const rainPlotHeight = activeMode === "combined" ? 45 : 95;
  const rainBaseY = svgHeight - 34;
  const rainMaxRef = Math.max(maxRain, 5);

  // Calculate coordinates
  const stepX = plotWidth / (days.length - 1);
  const highPoints = days.map((d, i) => {
    const val = typeof d.max_temp === "number" ? d.max_temp : maxT;
    const y = paddingTop + (1 - (val - minBound) / range) * tempPlotHeight;
    return { x: paddingLeft + i * stepX, y: Math.max(paddingTop + 10, y), val };
  });

  const lowPoints = days.map((d, i) => {
    const val = typeof d.min_temp === "number" ? d.min_temp : minT;
    const y = paddingTop + (1 - (val - minBound) / range) * tempPlotHeight;
    return { x: paddingLeft + i * stepX, y: Math.min(tempBaseY, y), val };
  });

  const highLinePath = getSmoothSplinePath(highPoints);
  const highAreaPath = getSmoothSplinePath(highPoints, true, tempBaseY);
  const lowLinePath = getSmoothSplinePath(lowPoints);

  const activeDay = selectedIdx != null ? days[selectedIdx] : null;

  return (
    <div className="weather-chart-card premium-card grain-subtle mx-5 mt-4 overflow-hidden rounded-[24px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] p-4 shadow-sm backdrop-blur-2xl sm:mx-6 sm:p-5">
      {/* Chart Header & Mode Toggles */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 pb-3.5 border-b border-[var(--weather-surface-border)]">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-[var(--weather-radar-bg)] text-xs text-[var(--weather-radar-fg)] border border-[var(--weather-radar-border)]">
            📊
          </span>
          <h4 className="text-[12px] font-bold uppercase tracking-wider text-[var(--weather-ink-soft)]">
            {t.title}
          </h4>
        </div>

        {/* View Mode Buttons */}
        <div className="flex items-center gap-1 rounded-xl bg-[var(--weather-pill-bg)] p-1 border border-[var(--weather-surface-border)]">
          <button
            type="button"
            onClick={() => setActiveMode("combined")}
            className={cn(
              "rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-all",
              activeMode === "combined"
                ? "bg-[var(--weather-radar-bg)] text-[var(--weather-radar-fg)] border border-[var(--weather-radar-border)] shadow-sm"
                : "text-[var(--weather-ink-muted)] hover:text-[var(--weather-ink)]"
            )}
          >
            {t.combined}
          </button>
          <button
            type="button"
            onClick={() => setActiveMode("temp")}
            className={cn(
              "rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-all",
              activeMode === "temp"
                ? "bg-amber-500/15 text-[var(--amber)] border border-amber-500/30 shadow-sm"
                : "text-[var(--weather-ink-muted)] hover:text-[var(--weather-ink)]"
            )}
          >
            {t.temp}
          </button>
          <button
            type="button"
            onClick={() => setActiveMode("rain")}
            className={cn(
              "rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-all",
              activeMode === "rain"
                ? "bg-[var(--weather-radar-bg)] text-[var(--weather-accent-low)] border border-[var(--weather-radar-border)] shadow-sm"
                : "text-[var(--weather-ink-muted)] hover:text-[var(--weather-ink)]"
            )}
          >
            {t.rain}
          </button>
        </div>
      </div>

      {/* Active Day Inspection Banner */}
      {activeDay && selectedIdx != null ? (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--weather-radar-border)] bg-[var(--weather-radar-bg)] px-3.5 py-2 text-xs backdrop-blur-md animate-fadeIn">
          <div className="flex items-center gap-2">
            <span className="font-bold text-[var(--weather-radar-fg)]">
              {weekdayLabel(activeDay.date, lang)}, {shortDateLabel(activeDay.date)}
            </span>
            <span className="text-[var(--weather-ink-muted)]">•</span>
            <span className="text-[var(--weather-ink-soft)]">{activeDay.condition || "⛅"}</span>
          </div>
          <div className="flex items-center gap-3 font-medium text-[var(--weather-ink-soft)]">
            <span className="text-[var(--weather-accent-high)] font-bold">
              {t.high}: {activeDay.max_temp != null ? `${Math.round(activeDay.max_temp)}°C` : "—"}
            </span>
            <span className="text-[var(--weather-accent-low)]">
              {t.low}: {activeDay.min_temp != null ? `${Math.round(activeDay.min_temp)}°C` : "—"}
            </span>
            {activeDay.precipitation != null && (
              <span className="text-[var(--weather-accent-rain)] font-semibold">
                🌧️ {activeDay.precipitation} mm ({activeDay.precip_prob ?? 0}%)
              </span>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-2.5 flex items-center justify-between text-[11px] text-[var(--weather-ink-muted)]">
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-2 w-2 rounded-full bg-[var(--weather-accent-high)]" /> {t.high}
            <span className="ml-2 inline-block h-2 w-2 rounded-full bg-[var(--weather-accent-low)]" /> {t.low}
            <span className="ml-2 inline-block h-2 w-2 rounded-full bg-cyan-500" /> {t.rain}
          </span>
          <span className="hidden sm:inline italic text-[var(--weather-ink-muted)] opacity-80">{t.tapTip}</span>
        </div>
      )}

      {/* Responsive SVG Chart */}
      <div className="relative mt-2 w-full select-none">
        <svg
          viewBox={`0 0 ${svgWidth} ${svgHeight}`}
          className="w-full overflow-visible touch-none"
          style={{ maxHeight: "240px" }}
        >
          <defs>
            {/* High temperature area gradient */}
            <linearGradient id="weatherHighArea" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#D6FF3A" stopOpacity="0.28" />
              <stop offset="70%" stopColor="#84CC16" stopOpacity="0.08" />
              <stop offset="100%" stopColor="#10B981" stopOpacity="0.00" />
            </linearGradient>

            {/* Rain bar gradient */}
            <linearGradient id="weatherRainBar" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#38BDF8" stopOpacity="0.9" />
              <stop offset="100%" stopColor="#0284C7" stopOpacity="0.4" />
            </linearGradient>

            {/* Rain bar hover gradient */}
            <linearGradient id="weatherRainBarActive" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#67E8F9" stopOpacity="1" />
              <stop offset="100%" stopColor="#0EA5E9" stopOpacity="0.7" />
            </linearGradient>
          </defs>

          {/* Horizontal guidelines */}
          <line
            x1={paddingLeft}
            y1={paddingTop + 10}
            x2={svgWidth - paddingRight}
            y2={paddingTop + 10}
            stroke="var(--weather-chart-grid)"
            strokeDasharray="3 3"
          />
          <line
            x1={paddingLeft}
            y1={tempBaseY}
            x2={svgWidth - paddingRight}
            y2={tempBaseY}
            stroke="var(--weather-chart-grid)"
            strokeDasharray="3 3"
          />
          {activeMode !== "temp" && (
            <line
              x1={paddingLeft}
              y1={rainBaseY}
              x2={svgWidth - paddingRight}
              y2={rainBaseY}
              stroke="var(--weather-chart-grid)"
            />
          )}

          {/* Interactive Column Click Targets & Guidelines */}
          {days.map((d, i) => {
            const x = paddingLeft + i * stepX;
            const isSelected = selectedIdx === i;
            return (
              <g
                key={`col-${d.date || i}`}
                onClick={() => setSelectedIdx(isSelected ? null : i)}
                className="cursor-pointer group/col"
              >
                {/* Full column hit area */}
                <rect
                  x={x - stepX / 2}
                  y={0}
                  width={stepX}
                  height={svgHeight}
                  fill={isSelected ? "rgba(56,189,248,0.08)" : "transparent"}
                  className="hover:fill-sky-500/[0.05] transition-colors"
                />

                {/* Vertical active guideline */}
                {isSelected && (
                  <line
                    x1={x}
                    y1={paddingTop}
                    x2={x}
                    y2={svgHeight - 25}
                    stroke="rgba(56,189,248,0.5)"
                    strokeWidth="1.5"
                    strokeDasharray="2 2"
                  />
                )}

                {/* Day Labels at bottom */}
                <text
                  x={x}
                  y={svgHeight - 12}
                  textAnchor="middle"
                  className={cn(
                    "text-[11px] font-bold tracking-tight transition-colors",
                    isSelected
                      ? "fill-[var(--weather-radar-fg)] font-extrabold"
                      : "fill-[var(--weather-ink-muted)] group-hover/col:fill-[var(--weather-ink)]"
                  )}
                >
                  {weekdayLabel(d.date, lang)}
                </text>
                <text
                  x={x}
                  y={svgHeight - 2}
                  textAnchor="middle"
                  className="text-[9.5px] fill-[var(--weather-ink-muted)] opacity-75 font-mono"
                >
                  {shortDateLabel(d.date)}
                </text>
              </g>
            );
          })}

          {/* Rainfall Bars (shown in 'combined' or 'rain' modes) */}
          {activeMode !== "temp" &&
            days.map((d, i) => {
              const x = paddingLeft + i * stepX;
              const r = typeof d.precipitation === "number" ? d.precipitation : 0;
              const barH = r > 0 ? Math.max((r / rainMaxRef) * rainPlotHeight, 4) : 0;
              const y = rainBaseY - barH;
              const isSelected = selectedIdx === i;
              const barWidth = activeMode === "rain" ? 24 : 16;

              if (r <= 0) return null;

              return (
                <g key={`bar-${d.date || i}`} pointerEvents="none">
                  {/* Rain Bar with rounded top */}
                  <rect
                    x={x - barWidth / 2}
                    y={y}
                    width={barWidth}
                    height={barH}
                    rx="4"
                    fill={isSelected ? "url(#weatherRainBarActive)" : "url(#weatherRainBar)"}
                    className="transition-all duration-300 shadow-sm"
                  />
                  {/* Rain value label */}
                  <text
                    x={x}
                    y={y - 4}
                    textAnchor="middle"
                    className={cn(
                      "text-[10px] font-bold font-mono tracking-tight",
                      isSelected ? "fill-[var(--weather-radar-fg)] font-extrabold" : "fill-[var(--weather-accent-low)]"
                    )}
                  >
                    {r >= 1 ? `${r.toFixed(1)}m` : `${r.toFixed(1)}`}
                  </text>
                </g>
              );
            })}

          {/* Temperature Curves (shown in 'combined' or 'temp' modes) */}
          {activeMode !== "rain" && (
            <>
              {/* High Temp Area Fill */}
              <path d={highAreaPath} fill="url(#weatherHighArea)" pointerEvents="none" />

              {/* High Temp Line */}
              <path
                d={highLinePath}
                fill="none"
                stroke="var(--weather-accent-high)"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                pointerEvents="none"
              />

              {/* Low Temp Line */}
              <path
                d={lowLinePath}
                fill="none"
                stroke="var(--weather-accent-low)"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray="4 2"
                pointerEvents="none"
              />

              {/* High Dots & Temperature Badges */}
              {highPoints.map((pt, i) => {
                const isSelected = selectedIdx === i;
                return (
                  <g key={`high-pt-${i}`} pointerEvents="none">
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={isSelected ? "5.5" : "3.5"}
                      fill="var(--weather-accent-high)"
                      stroke="var(--weather-dot-stroke)"
                      strokeWidth="2"
                      className="transition-all duration-200"
                    />
                    <text
                      x={pt.x}
                      y={pt.y - 8}
                      textAnchor="middle"
                      className={cn(
                        "text-[11.5px] font-bold font-mono tracking-tight",
                        isSelected ? "fill-[var(--weather-accent-high)] font-extrabold text-[12.5px]" : "fill-[var(--weather-ink)]"
                      )}
                    >
                      {Math.round(pt.val)}°
                    </text>
                  </g>
                );
              })}

              {/* Low Dots & Temperature Badges */}
              {lowPoints.map((pt, i) => {
                const isSelected = selectedIdx === i;
                return (
                  <g key={`low-pt-${i}`} pointerEvents="none">
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={isSelected ? "4.5" : "3"}
                      fill="var(--weather-accent-low)"
                      stroke="var(--weather-dot-stroke)"
                      strokeWidth="1.5"
                      className="transition-all duration-200"
                    />
                    <text
                      x={pt.x}
                      y={pt.y + 13}
                      textAnchor="middle"
                      className={cn(
                        "text-[10px] font-medium font-mono",
                        isSelected ? "fill-[var(--weather-accent-low)] font-bold" : "fill-[var(--weather-ink-muted)]"
                      )}
                    >
                      {Math.round(pt.val)}°
                    </text>
                  </g>
                );
              })}
            </>
          )}
        </svg>
      </div>

      {/* Summary Footer Pill */}
      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[var(--weather-pill-bg)] px-3.5 py-2 text-[12px] text-[var(--weather-ink-soft)] border border-[var(--weather-surface-border)]">
        <div className="flex items-center gap-2">
          <span className="text-sm">🌾</span>
          <span>
            {totalRain != null
              ? `${t.totalRain}: ~${totalRain} mm`
              : summedRain != null
                ? `${t.totalRain}: ~${summedRain} mm`
                : `${t.totalRain}: —`}
          </span>
        </div>
        {peakRainDay && (
          <div className="flex items-center gap-1 text-[11px] text-[var(--weather-radar-fg)] font-medium">
            <span>🌧️</span>
            <span>
              {t.peakRain}: {weekdayLabel(peakRainDay.date, lang)} ({peakRainDay.rain} mm)
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
