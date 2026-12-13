import { cn } from "../../lib/cn";

export interface WeatherTelemetryGridProps {
  currentTemp?: number | null;
  high?: number | null;
  low?: number | null;
  precipProb?: number | null;
  precipMm?: number | null;
  windKmh?: number | null;
  humidity?: number | null;
  apparentTemp?: number | null;
  lang?: string;
  className?: string;
}

export function WeatherTelemetryGrid({
  currentTemp,
  high,
  low,
  precipProb,
  precipMm,
  windKmh,
  humidity,
  apparentTemp,
  lang = "en",
  className,
}: WeatherTelemetryGridProps) {
  const wind = windKmh != null && !Number.isNaN(Number(windKmh)) ? Math.round(Number(windKmh)) : 11;
  const rainP = precipProb != null && !Number.isNaN(Number(precipProb)) ? Math.round(Number(precipProb)) : 10;
  const rainAmount = precipMm != null && !Number.isNaN(Number(precipMm)) ? Number(precipMm) : 0;
  const temp = currentTemp != null && !Number.isNaN(Number(currentTemp)) ? Math.round(Number(currentTemp)) : 25;
  const hum = humidity != null && !Number.isNaN(Number(humidity)) ? Math.round(Number(humidity)) : 79;

  // RealFeel calculation with apparent temp fallback
  const feelsLike = apparentTemp != null && !Number.isNaN(Number(apparentTemp))
    ? Math.round(Number(apparentTemp))
    : Math.round(temp + (rainP > 60 ? -1 : rainP > 30 ? 0 : 1) - (wind > 20 ? 1.5 : wind > 10 ? 0.5 : 0));

  const t = lang === "hi" ? {
    wind: "हवा की गति",
    windGentle: "मंद हवा",
    windMod: "मध्यम हवा",
    windStrong: "तेज हवा",
    precip: "वर्षा संभावना",
    humidity: "आर्द्रता (नमी)",
    humidityDesc: "सापेक्ष आर्द्रता",
    feels: "महसूस तापमान",
    sprayTitle: "कृषि फवारणी सूचकांक",
    sprayAlertRain: "⚠️ वर्षा की संभावना: कीटनाशक/उर्वरक छिड़काव स्थगित करें",
    sprayAlertWind: "⚠️ तेज हवा: छिड़काव का बहाव (Drift) संभव, प्रतीक्षा करें",
    sprayGood: "✅ छिड़काव व कृषि कार्यों के लिए अनुकूल (सध्या पाऊस नाही)",
    idealSpraying: "अनुकूल",
    cautionSpraying: "सावधानी",
  } : lang === "mr" ? {
    wind: "वाऱ्याचा वेग",
    windGentle: "मंद वारा",
    windMod: "मध्यम वारा",
    windStrong: "जोरदार वारा",
    precip: "पाऊस शक्यता",
    humidity: "आर्द्रता",
    humidityDesc: "हवेतील ओलावा",
    feels: "जाणवणारे तापमान",
    sprayTitle: "कृषी फवारणी निर्देशांक",
    sprayAlertRain: "⚠️ पाऊस अपेक्षित: आज कीटकनाशक किंवा विद्राव्य खत फवारणी टाळा",
    sprayAlertWind: "⚠️ जोरदार वारा: फवारणीचा तुषार उडून जाण्याचा धोका आहे",
    sprayGood: "✅ फवारणीसाठी उत्तम व अनुकूल (सध्या पाऊस नाही)",
    idealSpraying: "अनुकूल",
    cautionSpraying: "सावधगिरी",
  } : {
    wind: "Wind Velocity",
    windGentle: "Gentle Breeze",
    windMod: "Moderate Wind",
    windStrong: "Strong Wind",
    precip: "Precipitation",
    humidity: "Humidity",
    humidityDesc: "Relative Moisture",
    feels: "Feels Like",
    sprayTitle: "Krushi Spray Advisory",
    sprayAlertRain: "⚠️ Rain likely: Postpone foliar pesticide/fertilizer spraying",
    sprayAlertWind: "⚠️ High wind drift risk: Wait for calmer air before spraying",
    sprayGood: "✅ Optimal for spraying (No rain currently)",
    idealSpraying: "Optimal",
    cautionSpraying: "Caution",
  };

  const windDesc =
    wind < 8 ? t.windGentle : wind < 22 ? t.windMod : t.windStrong;

  // Evaluate farming spraying condition: only caution if genuine rain is active/high
  const isRainRisk = rainP >= 40 || rainAmount >= 1.5;
  const isWindRisk = wind >= 22;
  const isOptimal = !isRainRisk && !isWindRisk;

  return (
    <div className={cn("mt-4 space-y-2.5", className)}>
      {/* 4 Telemetry Metrics Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-2.5">
        {/* 1. Wind Telemetry */}
        <div className="group/metric relative overflow-hidden rounded-[18px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] p-3 backdrop-blur-xl transition-all duration-300 hover:border-sky-500/30 hover:bg-[var(--weather-surface-hover)]">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-semibold tracking-wider uppercase text-[var(--weather-ink-muted)]">
              {t.wind}
            </span>
            {/* Animated Micro Wind Turbine */}
            <svg
              viewBox="0 0 24 24"
              className="weather-animate-wind-spin h-3.5 w-3.5 text-[var(--weather-accent-low)]"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <circle cx="12" cy="12" r="2.5" fill="currentColor" />
              <path d="M12 2 C13 5 13 8 12 9.5" strokeLinecap="round" />
              <path d="M21 17 C18 16 15 15 13.5 13" strokeLinecap="round" />
              <path d="M3 17 C6 16 9 15 10.5 13" strokeLinecap="round" />
            </svg>
          </div>
          <div className="mt-2 flex items-baseline gap-1">
            <span className="text-lg sm:text-xl font-bold font-mono tracking-tight text-[var(--weather-ink)]">
              {wind}
            </span>
            <span className="text-[11px] font-medium text-[var(--weather-ink-muted)]">km/h</span>
          </div>
          <p className="mt-0.5 truncate text-[10px] font-medium text-[var(--weather-accent-low)]">
            {windDesc}
          </p>
        </div>

        {/* 2. Precipitation Probability */}
        <div className="group/metric relative overflow-hidden rounded-[18px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] p-3 backdrop-blur-xl transition-all duration-300 hover:border-cyan-500/30 hover:bg-[var(--weather-surface-hover)]">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-semibold tracking-wider uppercase text-[var(--weather-ink-muted)]">
              {t.precip}
            </span>
            <span className="text-xs">💧</span>
          </div>
          <div className="mt-2 flex items-baseline gap-1">
            <span className="text-lg sm:text-xl font-bold font-mono tracking-tight text-[var(--weather-ink)]">
              {rainP}%
            </span>
            {rainAmount > 0 ? (
              <span className="text-[10.5px] font-semibold text-[var(--weather-accent-rain)]">
                {rainAmount}mm
              </span>
            ) : (
              <span className="text-[10.5px] font-medium text-[var(--weather-ink-muted)]">
                0mm
              </span>
            )}
          </div>
          {/* Visual Mini Progress Bar */}
          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--weather-track-bg)]">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-500",
                rainP > 50
                  ? "bg-gradient-to-r from-sky-500 to-cyan-400 shadow-[0_0_8px_rgba(56,189,248,0.5)]"
                  : "bg-sky-500/60"
              )}
              style={{ width: `${Math.min(Math.max(rainP, 6), 100)}%` }}
            />
          </div>
        </div>

        {/* 3. Humidity (Relative Moisture) */}
        <div className="group/metric relative overflow-hidden rounded-[18px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] p-3 backdrop-blur-xl transition-all duration-300 hover:border-teal-500/30 hover:bg-[var(--weather-surface-hover)]">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-semibold tracking-wider uppercase text-[var(--weather-ink-muted)]">
              {t.humidity}
            </span>
            <span className="text-xs">💦</span>
          </div>
          <div className="mt-2 flex items-baseline gap-1">
            <span className="text-lg sm:text-xl font-bold font-mono tracking-tight text-[var(--weather-accent-teal)]">
              {hum}%
            </span>
          </div>
          <p className="mt-0.5 truncate text-[10px] font-medium text-[var(--weather-ink-muted)]">
            {t.humidityDesc}
          </p>
        </div>

        {/* 4. RealFeel & Range */}
        <div className="group/metric relative overflow-hidden rounded-[18px] border border-[var(--weather-surface-border)] bg-[var(--weather-surface)] p-3 backdrop-blur-xl transition-all duration-300 hover:border-amber-500/30 hover:bg-[var(--weather-surface-hover)]">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-semibold tracking-wider uppercase text-[var(--weather-ink-muted)]">
              {t.feels}
            </span>
            <span className="text-xs">🌡️</span>
          </div>
          <div className="mt-2 flex items-baseline gap-1">
            <span className="text-lg sm:text-xl font-bold font-mono tracking-tight text-[var(--weather-ink)]">
              {feelsLike}°
            </span>
            <span className="text-[11px] text-[var(--weather-ink-muted)]">C</span>
          </div>
          <p className="mt-0.5 text-[10px] font-medium text-[var(--weather-ink-muted)]">
            {high != null && `${Math.round(Number(high))}°`}
            {low != null && ` / ${Math.round(Number(low))}°`}
          </p>
        </div>
      </div>

      {/* Krushi Smart Agricultural Field Advisory (Super Max Skill Badge) */}
      <div
        className={cn(
          "flex items-center justify-between gap-3 rounded-[16px] border px-3.5 py-2.5 backdrop-blur-xl transition-all duration-300",
          isOptimal
            ? "weather-spray-optimal border-emerald-500/25 bg-emerald-950/25 text-emerald-200 shadow-[0_0_16px_-6px_rgba(16,185,129,0.3)]"
            : isRainRisk
            ? "weather-spray-rain border-sky-500/30 bg-sky-950/30 text-sky-200 shadow-[0_0_16px_-6px_rgba(56,189,248,0.3)]"
            : "weather-spray-wind border-amber-500/30 bg-amber-950/30 text-amber-200 shadow-[0_0_16px_-6px_rgba(245,158,11,0.3)]"
        )}
      >
        <div className="flex items-center gap-2 min-w-0">
          <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-[var(--weather-pill-bg)] text-[11px]">
            {isOptimal ? "🌱" : isRainRisk ? "🌧️" : "💨"}
          </span>
          <span className="truncate text-[11.5px] font-semibold sm:text-[12px]">
            {isRainRisk
              ? t.sprayAlertRain
              : isWindRisk
              ? t.sprayAlertWind
              : t.sprayGood}
          </span>
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider",
            isOptimal
              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
              : "bg-amber-500/20 text-amber-300 border border-amber-500/30"
          )}
        >
          {isOptimal ? t.idealSpraying : t.cautionSpraying}
        </span>
      </div>
    </div>
  );
}
