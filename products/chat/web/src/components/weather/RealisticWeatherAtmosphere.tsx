import { useMemo } from "react";
import { cn } from "../../lib/cn";
import { detectWeatherState, type WeatherState, type WeatherInput } from "./weatherStateDetector";

export interface WeatherAtmosphereProps extends WeatherInput {
  className?: string;
}

export function RealisticWeatherAtmosphere({
  code,
  condition = "",
  rainMm = 0,
  precipProb = 0,
  windKmh = 0,
  className,
}: WeatherAtmosphereProps) {
  const state: WeatherState = detectWeatherState({
    code,
    condition,
    rainMm,
    precipProb,
    windKmh,
  });

  // Deterministic rain streaks
  const rainStreaks = useMemo(() => {
    const isHeavy = state === "heavy_rain";
    const count = isHeavy ? 30 : state === "mix_sun_rain" ? 14 : 22;
    return Array.from({ length: count }).map((_, i) => ({
      id: i,
      left: `${(i * 4.3 + ((i * 13) % 7)) % 100}%`,
      top: `${-20 - ((i * 7) % 30)}px`,
      duration: isHeavy ? `${0.55 + ((i * 3) % 5) * 0.08}s` : `${0.8 + ((i * 3) % 7) * 0.1}s`,
      delay: `${((i * 4) % 19) * 0.07}s`,
      height: isHeavy ? `${22 + ((i * 5) % 18)}px` : `${16 + ((i * 5) % 16)}px`,
      opacity: isHeavy ? 0.6 + ((i * 3) % 5) * 0.1 : 0.35 + ((i * 3) % 6) * 0.1,
    }));
  }, [state]);

  // Ground splash ripples
  const ripples = useMemo(() => {
    const count = state === "heavy_rain" ? 10 : 6;
    return Array.from({ length: count }).map((_, i) => ({
      id: i,
      left: `${10 + (i * 14.5) % 80}%`,
      bottom: `${4 + ((i * 6) % 16)}px`,
      delay: `${((i * 5) % 13) * 0.2}s`,
      duration: `${1.7 + ((i * 2) % 4) * 0.25}s`,
    }));
  }, [state]);

  const hasRain = state === "thunderstorm" || state === "heavy_rain" || state === "rain" || state === "mix_sun_rain";

  return (
    <div
      className={cn(
        "weather-atmosphere pointer-events-none absolute inset-0 overflow-hidden select-none transition-all duration-700",
        className
      )}
      aria-hidden="true"
    >
      {/* 1. THUNDERSTORM BACKGROUND */}
      {state === "thunderstorm" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#16102D]/95 via-[#0D1226]/90 to-[#060812]/98" />
          <div className="absolute -top-16 -left-16 h-72 w-72 rounded-full bg-violet-600/20 blur-3xl" />
          <div className="absolute top-10 right-0 h-64 w-64 rounded-full bg-cyan-500/15 blur-3xl" />
          <div className="weather-animate-lightning absolute inset-0 bg-gradient-to-b from-indigo-300/25 via-sky-300/15 to-transparent mix-blend-screen" />
        </>
      )}

      {/* 2. HEAVY RAIN BACKGROUND */}
      {state === "heavy_rain" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#06141D]/95 via-[#051119]/90 to-[#03090E]/98" />
          <div className="absolute -top-12 left-1/4 h-80 w-80 rounded-full bg-sky-600/20 blur-3xl" />
          <div className="absolute bottom-0 right-0 h-60 w-60 rounded-full bg-cyan-700/15 blur-3xl" />
        </>
      )}

      {/* 3. RAIN & SHOWERS BACKGROUND */}
      {state === "rain" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#0A1A22]/90 via-[#08151D]/85 to-[#050D12]/95" />
          <div className="absolute -top-20 right-1/4 h-80 w-80 rounded-full bg-sky-500/15 blur-3xl" />
          <div className="absolute bottom-0 left-0 h-56 w-56 rounded-full bg-teal-500/10 blur-3xl" />
        </>
      )}

      {/* 4. MIX OF SUN & RAIN (धूप-छांव व बौछारें / ऊन-पाऊस) */}
      {state === "mix_sun_rain" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#1E190E]/90 via-[#0F181B]/85 to-[#060D10]/95" />
          {/* Solar Glow on Top-Right */}
          <div className="weather-animate-sun-breathe absolute -top-12 right-0 h-72 w-72 rounded-full bg-gradient-to-br from-amber-400/20 via-yellow-500/10 to-transparent blur-3xl" />
          <div className="absolute bottom-0 left-4 h-64 w-64 rounded-full bg-sky-500/10 blur-3xl" />
          {/* Diagonal Prism / Rainbow Hint */}
          <div className="absolute inset-0 bg-gradient-to-tr from-transparent via-emerald-400/[0.03] to-sky-400/[0.04]" />
        </>
      )}

      {/* 5. SUNNY & CLEAR SKY */}
      {state === "sunny" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#241A06]/90 via-[#161408]/85 to-[#080B07]/95" />
          <div className="weather-animate-sun-breathe absolute -top-12 -left-12 h-80 w-80 rounded-full bg-gradient-to-br from-amber-400/20 via-orange-500/10 to-transparent blur-3xl" />
          <div className="absolute top-1/3 right-4 h-60 w-60 rounded-full bg-[#D6FF3A]/[0.06] blur-3xl" />
          <svg className="absolute inset-0 h-full w-full opacity-35" viewBox="0 0 600 300">
            <defs>
              <linearGradient id="atmSolarRay" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#FBBF24" stopOpacity="0.25" />
                <stop offset="50%" stopColor="#F59E0B" stopOpacity="0.08" />
                <stop offset="100%" stopColor="#F59E0B" stopOpacity="0" />
              </linearGradient>
            </defs>
            <polygon points="0,0 80,0 320,300 240,300" fill="url(#atmSolarRay)" />
            <polygon points="40,0 150,0 480,300 370,300" fill="url(#atmSolarRay)" />
          </svg>
        </>
      )}

      {/* 6. PARTLY CLOUDY */}
      {state === "partly_cloudy" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#141C1A]/90 via-[#0D1515]/85 to-[#070A0B]/95" />
          <div className="absolute -top-8 right-8 h-64 w-64 rounded-full bg-amber-400/10 blur-3xl" />
          <div className="absolute bottom-2 left-6 h-60 w-60 rounded-full bg-sky-500/[0.08] blur-3xl" />
          <div className="weather-animate-cloud-drift absolute -top-8 -left-16 h-40 w-[550px] opacity-20">
            <svg viewBox="0 0 600 160" className="h-full w-full">
              <ellipse cx="160" cy="80" rx="140" ry="40" fill="rgba(148,163,184,0.2)" />
              <ellipse cx="380" cy="70" rx="160" ry="50" fill="rgba(203,213,225,0.15)" />
            </svg>
          </div>
        </>
      )}

      {/* 7. OVERCAST */}
      {state === "overcast" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#12181C]/95 via-[#0C1215]/90 to-[#07090C]/98" />
          <div className="absolute -top-12 left-10 h-72 w-80 rounded-full bg-slate-400/12 blur-3xl" />
          <div className="absolute bottom-4 right-6 h-60 w-60 rounded-full bg-zinc-600/10 blur-3xl" />
          <div className="weather-animate-cloud-drift absolute -top-6 -left-10 h-44 w-[600px] opacity-25">
            <svg viewBox="0 0 600 160" className="h-full w-full">
              <ellipse cx="140" cy="80" rx="140" ry="45" fill="rgba(148,163,184,0.22)" />
              <ellipse cx="360" cy="70" rx="180" ry="55" fill="rgba(203,213,225,0.18)" />
            </svg>
          </div>
        </>
      )}

      {/* 8. FOG / MIST */}
      {state === "fog" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#13191B]/90 via-[#0D1315]/85 to-[#060A0C]/95" />
          <div className="absolute inset-0 bg-gradient-to-t from-slate-400/15 via-zinc-500/10 to-transparent" />
          <div className="weather-animate-cloud-drift absolute bottom-2 -left-10 h-32 w-[600px] opacity-30">
            <svg viewBox="0 0 600 120" className="h-full w-full">
              <rect x="0" y="30" width="600" height="40" rx="20" fill="rgba(226,232,240,0.2)" />
              <rect x="50" y="60" width="500" height="30" rx="15" fill="rgba(203,213,225,0.16)" />
            </svg>
          </div>
        </>
      )}

      {/* 9. WINDY */}
      {state === "windy" && (
        <>
          <div className="weather-atmosphere-scrim absolute inset-0 bg-gradient-to-br from-[#0C1914]/90 via-[#08120E]/85 to-[#050B08]/95" />
          <div className="absolute -top-10 left-10 h-64 w-64 rounded-full bg-emerald-500/15 blur-3xl" />
          <div className="absolute bottom-4 right-6 h-60 w-60 rounded-full bg-teal-500/10 blur-3xl" />
        </>
      )}

      {/* Realistic Falling Rain Particles for Rain, Heavy Rain, Storm & Mix */}
      {hasRain && (
        <div className="absolute inset-0">
          {rainStreaks.map((r) => (
            <span
              key={r.id}
              className="weather-rain-streak absolute w-[1.5px] rounded-full bg-gradient-to-b from-transparent via-sky-300/80 to-cyan-100"
              style={{
                left: r.left,
                top: r.top,
                height: r.height,
                animationDuration: r.duration,
                animationDelay: r.delay,
                opacity: r.opacity,
              }}
            />
          ))}

          {ripples.map((rip) => (
            <span
              key={rip.id}
              className="weather-rain-ripple absolute h-2 w-5 rounded-[50%] border border-sky-300/40 bg-sky-400/10"
              style={{
                left: rip.left,
                bottom: rip.bottom,
                animationDelay: rip.delay,
                animationDuration: rip.duration,
              }}
            />
          ))}
        </div>
      )}

      {/* Subtle Specular Mesh Accent */}
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-white/[0.04] via-transparent to-transparent" />
    </div>
  );
}
