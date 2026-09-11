import { cn } from "../../lib/cn";
import { getMood, type WeatherMood } from "./RealisticWeatherAtmosphere";

interface RealisticWeatherHeroProps {
  weathercode?: number | null;
  condition?: string;
  rainMm?: number | null;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function RealisticWeatherHero({
  weathercode,
  condition = "",
  rainMm = 0,
  size = "lg",
  className,
}: RealisticWeatherHeroProps) {
  const mood: WeatherMood = getMood(weathercode, condition, rainMm ?? 0);

  const dimClasses = {
    sm: "h-10 w-10 sm:h-12 sm:w-12",
    md: "h-14 w-14 sm:h-16 sm:w-16",
    lg: "h-20 w-20 sm:h-24 sm:w-24",
  }[size];

  return (
    <div
      className={cn(
        "relative flex items-center justify-center select-none",
        dimClasses,
        className
      )}
      aria-hidden="true"
    >
      {/* ========================================================
          1. SUNNY / CLEAR SKY
          ======================================================== */}
      {mood === "sunny" && (
        <div className="relative h-full w-full">
          {/* Rotating Solar Corona Flares */}
          <svg
            viewBox="0 0 100 100"
            className="weather-animate-sun-spin absolute inset-0 h-full w-full"
          >
            <defs>
              <linearGradient id="sunFlareGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#FDE047" stopOpacity="0.9" />
                <stop offset="100%" stopColor="#F59E0B" stopOpacity="0.2" />
              </linearGradient>
            </defs>
            {/* 12 Radiating Sun Flares */}
            {Array.from({ length: 12 }).map((_, i) => (
              <line
                key={i}
                x1="50"
                y1="8"
                x2="50"
                y2="19"
                stroke="url(#sunFlareGrad)"
                strokeWidth="3.5"
                strokeLinecap="round"
                transform={`rotate(${i * 30} 50 50)`}
              />
            ))}
          </svg>

          {/* 3D Radiant Golden Sun Orb */}
          <svg
            viewBox="0 0 100 100"
            className="weather-animate-sun-breathe relative h-full w-full drop-shadow-[0_0_24px_rgba(245,158,11,0.65)]"
          >
            <defs>
              <radialGradient id="sunSphereGrad" cx="38%" cy="36%" r="62%">
                <stop offset="0%" stopColor="#FFFBEB" />
                <stop offset="25%" stopColor="#FDE047" />
                <stop offset="65%" stopColor="#F59E0B" />
                <stop offset="100%" stopColor="#D97706" />
              </radialGradient>
              <radialGradient id="sunGloss" cx="32%" cy="28%" r="40%">
                <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.8" />
                <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
              </radialGradient>
            </defs>
            {/* Core Orb */}
            <circle cx="50" cy="50" r="28" fill="url(#sunSphereGrad)" />
            {/* Specular Highlight Gloss */}
            <ellipse cx="44" cy="40" rx="14" ry="9" fill="url(#sunGloss)" />
          </svg>
        </div>
      )}

      {/* ========================================================
          2. PARTLY CLOUDY (Sun + Volumetric 3D Cloud)
          ======================================================== */}
      {mood === "cloudy" && (
        <div className="relative h-full w-full">
          {/* Peeking Sun in Top Right */}
          <div className="weather-animate-sun-spin absolute top-0.5 right-1 h-11 w-11 sm:h-13 sm:w-13">
            <svg viewBox="0 0 80 80" className="h-full w-full drop-shadow-[0_0_16px_rgba(245,158,11,0.5)]">
              <defs>
                <radialGradient id="peekSunGrad" cx="35%" cy="35%" r="65%">
                  <stop offset="0%" stopColor="#FFFBEB" />
                  <stop offset="30%" stopColor="#FDE047" />
                  <stop offset="75%" stopColor="#F59E0B" />
                  <stop offset="100%" stopColor="#D97706" />
                </radialGradient>
              </defs>
              {/* Flares */}
              {Array.from({ length: 8 }).map((_, i) => (
                <line
                  key={i}
                  x1="40"
                  y1="6"
                  x2="40"
                  y2="14"
                  stroke="#FBBF24"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  transform={`rotate(${i * 45} 40 40)`}
                />
              ))}
              <circle cx="40" cy="40" r="20" fill="url(#peekSunGrad)" />
            </svg>
          </div>

          {/* Floating Volumetric 3D Cloud */}
          <svg
            viewBox="0 0 100 80"
            className="weather-animate-cloud-float relative z-10 h-full w-full drop-shadow-[0_8px_20px_rgba(0,0,0,0.5)]"
          >
            <defs>
              <linearGradient id="cloudVolumetricGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#FFFFFF" />
                <stop offset="45%" stopColor="#E2E8F0" />
                <stop offset="85%" stopColor="#94A3B8" />
                <stop offset="100%" stopColor="#64748B" />
              </linearGradient>
              <radialGradient id="cloudRimLight" cx="40%" cy="20%" r="60%">
                <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.85" />
                <stop offset="70%" stopColor="#FFFFFF" stopOpacity="0.1" />
                <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
              </radialGradient>
            </defs>
            {/* Cloud Silhouette with 3 overlapping lobes */}
            <path
              d="M 24 58 
                 C 14 58, 8 50, 10 40 
                 C 11 30, 20 26, 28 27
                 C 32 16, 46 12, 58 17
                 C 68 13, 80 19, 82 30
                 C 90 32, 94 40, 92 48
                 C 90 56, 82 58, 76 58 Z"
              fill="url(#cloudVolumetricGrad)"
            />
            {/* Specular Rim Highlight */}
            <path
              d="M 28 27
                 C 32 16, 46 12, 58 17
                 C 68 13, 80 19, 82 30"
              fill="none"
              stroke="url(#cloudRimLight)"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </div>
      )}

      {/* ========================================================
          3. RAIN / SHOWERS (Volumetric Cloud + Animated Raindrops)
          ======================================================== */}
      {mood === "rain" && (
        <div className="relative h-full w-full">
          {/* Volumetric Rain Cloud */}
          <svg
            viewBox="0 0 100 70"
            className="weather-animate-cloud-float relative z-10 h-full w-full drop-shadow-[0_10px_24px_rgba(14,165,233,0.3)]"
          >
            <defs>
              <linearGradient id="rainCloudGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#E2E8F0" />
                <stop offset="35%" stopColor="#94A3B8" />
                <stop offset="70%" stopColor="#475569" />
                <stop offset="100%" stopColor="#1E293B" />
              </linearGradient>
            </defs>
            <path
              d="M 22 52 
                 C 12 52, 6 44, 8 35 
                 C 10 26, 18 22, 26 23
                 C 30 13, 44 9, 56 14
                 C 66 10, 78 16, 80 26
                 C 88 28, 92 36, 90 44
                 C 88 51, 80 52, 74 52 Z"
              fill="url(#rainCloudGrad)"
            />
          </svg>

          {/* Falling Teardrop Raindrops */}
          <div className="absolute inset-x-2 bottom-0 z-20 flex justify-around px-1">
            {[
              { delay: "0s", duration: "1.1s", h: "12px" },
              { delay: "0.25s", duration: "0.95s", h: "14px" },
              { delay: "0.5s", duration: "1.2s", h: "11px" },
              { delay: "0.15s", duration: "1.05s", h: "13px" },
            ].map((drop, i) => (
              <span
                key={i}
                className="inline-block w-[2.5px] rounded-full bg-gradient-to-b from-sky-300 via-cyan-400 to-sky-100 shadow-[0_0_8px_rgba(56,189,248,0.7)]"
                style={{
                  height: drop.h,
                  animation: `weather-drop-drip ${drop.duration} ease-in infinite`,
                  animationDelay: drop.delay,
                }}
              />
            ))}
          </div>
        </div>
      )}

      {/* ========================================================
          4. THUNDERSTORM (Storm Cloud + Stroboscopic Lightning)
          ======================================================== */}
      {mood === "thunderstorm" && (
        <div className="relative h-full w-full">
          {/* Dark Tempest Cloud */}
          <svg
            viewBox="0 0 100 70"
            className="weather-animate-cloud-float relative z-10 h-full w-full drop-shadow-[0_10px_26px_rgba(168,85,247,0.45)]"
          >
            <defs>
              <linearGradient id="stormCloudGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#64748B" />
                <stop offset="40%" stopColor="#334155" />
                <stop offset="75%" stopColor="#1E1B4B" />
                <stop offset="100%" stopColor="#0F172A" />
              </linearGradient>
            </defs>
            <path
              d="M 22 52 
                 C 12 52, 6 44, 8 35 
                 C 10 26, 18 22, 26 23
                 C 30 13, 44 9, 56 14
                 C 66 10, 78 16, 80 26
                 C 88 28, 92 36, 90 44
                 C 88 51, 80 52, 74 52 Z"
              fill="url(#stormCloudGrad)"
            />
          </svg>

          {/* Electric Neon Zigzag Lightning Bolt */}
          <svg
            viewBox="0 0 100 100"
            className="weather-animate-lightning absolute inset-0 z-20 h-full w-full"
          >
            <polygon
              points="54,42 42,62 50,62 40,82 64,56 54,56"
              fill="#FDE047"
              stroke="#A855F7"
              strokeWidth="1.2"
              className="drop-shadow-[0_0_12px_rgba(250,204,21,0.9)]"
            />
          </svg>
        </div>
      )}

      {/* ========================================================
          5. FOG / MIST (Tiered Floating Vapor Ribbons)
          ======================================================== */}
      {mood === "fog" && (
        <div className="relative h-full w-full flex flex-col justify-center gap-2 px-1">
          <span className="weather-animate-cloud-drift h-2.5 w-full rounded-full bg-gradient-to-r from-transparent via-slate-300/80 to-transparent shadow-[0_0_10px_rgba(203,213,225,0.4)]" />
          <span
            className="weather-animate-cloud-drift h-2.5 w-4/5 mx-auto rounded-full bg-gradient-to-r from-transparent via-slate-200/90 to-transparent shadow-[0_0_10px_rgba(203,213,225,0.4)]"
            style={{ animationDelay: "1.5s" }}
          />
          <span
            className="weather-animate-cloud-drift h-2 w-3/5 mx-auto rounded-full bg-gradient-to-r from-transparent via-slate-400/70 to-transparent"
            style={{ animationDelay: "3s" }}
          />
        </div>
      )}
    </div>
  );
}
