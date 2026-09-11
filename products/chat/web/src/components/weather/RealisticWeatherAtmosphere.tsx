import { useMemo } from "react";
import { cn } from "../../lib/cn";

export interface WeatherAtmosphereProps {
  weathercode?: number | null;
  condition?: string;
  rainMm?: number | null;
  precipProb?: number | null;
  className?: string;
}

export type WeatherMood = "thunderstorm" | "rain" | "cloudy" | "sunny" | "fog";

export function getMood(code?: number | null, condition = "", rainMm = 0, precipProb = 0): WeatherMood {
  const c = condition.toLowerCase();
  if (code != null && code >= 95) return "thunderstorm";
  if (c.includes("⛈") || c.includes("thunder") || c.includes("वादळ") || c.includes("तूफान")) return "thunderstorm";

  if (
    (code != null && ((code >= 51 && code <= 67) || (code >= 80 && code <= 82))) ||
    rainMm > 0.4 ||
    precipProb >= 50 ||
    c.includes("🌧") ||
    c.includes("rain") ||
    c.includes("पाऊस") ||
    c.includes("वर्षा") ||
    c.includes("drizzle") ||
    c.includes("shower")
  ) {
    return "rain";
  }

  if (
    (code != null && (code === 45 || code === 48)) ||
    c.includes("🌫") ||
    c.includes("fog") ||
    c.includes("mist") ||
    c.includes("धुके") ||
    c.includes("कोहरा")
  ) {
    return "fog";
  }

  if (
    (code != null && (code === 2 || code === 3)) ||
    c.includes("☁") ||
    c.includes("⛅") ||
    c.includes("cloud") ||
    c.includes("ढगाळ") ||
    c.includes("बादल")
  ) {
    return "cloudy";
  }

  return "sunny";
}

export function RealisticWeatherAtmosphere({
  weathercode,
  condition = "",
  rainMm = 0,
  precipProb = 0,
  className,
}: WeatherAtmosphereProps) {
  const mood = getMood(weathercode, condition, rainMm ?? 0, precipProb ?? 0);

  // Pre-generate deterministic rain particles
  const rainStreaks = useMemo(() => {
    return Array.from({ length: 22 }).map((_, i) => ({
      id: i,
      left: `${(i * 4.7 + ((i * 13) % 7)) % 100}%`,
      top: `${-20 - ((i * 7) % 30)}px`,
      duration: `${0.75 + ((i * 3) % 7) * 0.1}s`,
      delay: `${((i * 4) % 19) * 0.08}s`,
      height: `${18 + ((i * 5) % 18)}px`,
      opacity: 0.4 + ((i * 3) % 6) * 0.1,
    }));
  }, []);

  const ripples = useMemo(() => {
    return Array.from({ length: 7 }).map((_, i) => ({
      id: i,
      left: `${12 + (i * 13.5) % 78}%`,
      bottom: `${4 + ((i * 6) % 16)}px`,
      delay: `${((i * 5) % 13) * 0.22}s`,
      duration: `${1.8 + ((i * 2) % 4) * 0.25}s`,
    }));
  }, []);

  return (
    <div
      className={cn(
        "pointer-events-none absolute inset-0 overflow-hidden select-none transition-all duration-700",
        className
      )}
      aria-hidden="true"
    >
      {/* Dynamic Ambient Sky Backdrops based on mood */}
      {mood === "thunderstorm" && (
        <>
          <div className="absolute inset-0 bg-gradient-to-br from-[#16102D]/90 via-[#0D1226]/85 to-[#060812]/95" />
          <div className="absolute -top-16 -left-16 h-72 w-72 rounded-full bg-violet-600/15 blur-3xl" />
          <div className="absolute top-10 right-0 h-64 w-64 rounded-full bg-cyan-500/10 blur-3xl" />
          {/* Lightning Flash Overlay */}
          <div className="weather-animate-lightning absolute inset-0 bg-gradient-to-b from-indigo-300/20 via-sky-300/10 to-transparent mix-blend-screen" />
        </>
      )}

      {mood === "rain" && (
        <>
          <div className="absolute inset-0 bg-gradient-to-br from-[#0A1A22]/90 via-[#08151D]/85 to-[#050D12]/95" />
          <div className="absolute -top-20 right-1/4 h-80 w-80 rounded-full bg-sky-500/10 blur-3xl" />
          <div className="absolute bottom-0 left-0 h-56 w-56 rounded-full bg-teal-500/10 blur-3xl" />
        </>
      )}

      {mood === "sunny" && (
        <>
          <div className="absolute inset-0 bg-gradient-to-br from-[#241A06]/90 via-[#161408]/85 to-[#080B07]/95" />
          {/* Solar Core Glow */}
          <div className="weather-animate-sun-breathe absolute -top-12 -left-12 h-80 w-80 rounded-full bg-gradient-to-br from-amber-400/20 via-orange-500/10 to-transparent blur-3xl" />
          <div className="absolute top-1/3 right-4 h-60 w-60 rounded-full bg-[#D6FF3A]/[0.06] blur-3xl" />
          {/* Subtle Diagonal Sunbeam Rays */}
          <svg className="absolute inset-0 h-full w-full opacity-35" viewBox="0 0 600 300">
            <defs>
              <linearGradient id="solarRayGrad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#FBBF24" stopOpacity="0.25" />
                <stop offset="50%" stopColor="#F59E0B" stopOpacity="0.08" />
                <stop offset="100%" stopColor="#F59E0B" stopOpacity="0" />
              </linearGradient>
            </defs>
            <polygon points="0,0 80,0 320,300 240,300" fill="url(#solarRayGrad)" />
            <polygon points="40,0 150,0 480,300 370,300" fill="url(#solarRayGrad)" />
          </svg>
        </>
      )}

      {mood === "cloudy" && (
        <>
          <div className="absolute inset-0 bg-gradient-to-br from-[#11191E]/90 via-[#0C1317]/85 to-[#06090C]/95" />
          <div className="absolute -top-12 left-10 h-72 w-80 rounded-full bg-slate-400/10 blur-3xl" />
          <div className="absolute bottom-4 right-6 h-60 w-60 rounded-full bg-sky-600/[0.06] blur-3xl" />
          {/* Horizontal drifting cloud mist layer */}
          <div className="weather-animate-cloud-drift absolute -top-10 -left-20 h-44 w-[600px] opacity-25">
            <svg viewBox="0 0 600 160" className="h-full w-full">
              <ellipse cx="140" cy="80" rx="140" ry="45" fill="rgba(148,163,184,0.18)" />
              <ellipse cx="360" cy="70" rx="180" ry="55" fill="rgba(203,213,225,0.14)" />
            </svg>
          </div>
        </>
      )}

      {mood === "fog" && (
        <>
          <div className="absolute inset-0 bg-gradient-to-br from-[#13191B]/90 via-[#0D1315]/85 to-[#060A0C]/95" />
          <div className="absolute inset-0 bg-gradient-to-t from-slate-400/15 via-zinc-500/10 to-transparent" />
          <div className="weather-animate-cloud-drift absolute bottom-2 -left-10 h-32 w-[600px] opacity-30">
            <svg viewBox="0 0 600 120" className="h-full w-full">
              <rect x="0" y="30" width="600" height="40" rx="20" fill="rgba(226,232,240,0.2)" />
              <rect x="50" y="60" width="500" height="30" rx="15" fill="rgba(203,213,225,0.16)" />
            </svg>
          </div>
        </>
      )}

      {/* Realistic Falling Rain Particles for Rain & Storm */}
      {(mood === "rain" || mood === "thunderstorm") && (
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

          {/* Ground Splash Ripples */}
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
