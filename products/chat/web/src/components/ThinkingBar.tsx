import { useState, useEffect, useRef } from "react";

// F18: honest waiting state. The previous version cycled through invented
// backend stages every 1.8s ("dosage calculations", "diagnostics") with no
// connection to actual request progress — a weather or failed request would
// display a fabricated dosage-calculation step. Until real stage events
// exist (SSE), show one generic working state plus the real elapsed timer.
const WAITING_COPY = {
  mr: { title: "काम सुरू आहे", desc: "संदर्भ गोळा करून उत्तर तयार करत आहे…" },
  hi: { title: "कार्य जारी है", desc: "संदर्भ जुटाकर उत्तर तैयार किया जा रहा है…" },
  en: { title: "Working", desc: "Gathering context and preparing your answer…" },
};

export function ThinkingBar({
  active,
  cropPestAnimation = true,
  language = "mr",
}: {
  active: boolean;
  cropPestAnimation?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
}) {
  const [seconds, setSeconds] = useState(0.4);
  const startedAtRef = useRef<number | null>(null);

  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const copy = WAITING_COPY[langKey] || WAITING_COPY.mr;

  useEffect(() => {
    if (!active) {
      startedAtRef.current = null;
      setSeconds(0.4);
      return;
    }
    const startedAt = performance.now();
    startedAtRef.current = startedAt;
    setSeconds(0);

    const timerInterval = setInterval(() => {
      setSeconds(+((performance.now() - (startedAtRef.current ?? startedAt)) / 1000).toFixed(1));
    }, 200);

    return () => {
      clearInterval(timerInterval);
    };
  }, [active]);

  if (!active) return null;

  return (
    <div className="relative z-20 mx-3 mt-3 overflow-hidden rounded-[24px] border border-[#D6FF3A]/20 bg-[rgba(5,14,7,0.86)] shadow-[0_12px_40px_-12px_rgba(0,0,0,0.6),0_0_32px_-8px_rgba(214,255,58,0.14),inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-[28px] backdrop-saturate-[160%] transition-all duration-300 sm:mx-auto sm:max-w-[760px]">
      {/* grain + mesh art placeholder */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden rounded-[24px]">
        <div className="thinker-shimmer absolute inset-0 opacity-20" />
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-[#D6FF3A]/[0.06] to-transparent" />
        <div className="absolute -right-10 -top-10 h-28 w-28 rounded-full bg-[radial-gradient(circle_at_center,rgba(214,255,58,0.16),transparent_70%)] blur-[12px]" />
        <div className="absolute -left-8 -bottom-8 h-20 w-20 rounded-full bg-[radial-gradient(circle_at_center,rgba(0,201,80,0.14),transparent_70%)] blur-[10px]" />
      </div>

      <div className="relative z-10 space-y-2.5 px-4 py-3 sm:px-5 sm:py-3.5">
        {/* Top bar with telemetry */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="relative flex h-2.5 w-2.5">
              <span className="live-dot absolute inline-flex h-full w-full rounded-full bg-[#D6FF3A] opacity-80" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-[#D6FF3A] shadow-[0_0_12px_rgba(214,255,58,0.9)]" />
            </span>
            <span className="brand-text truncate text-[13px] font-bold tracking-tight">
              AI Krushi Mitra • Working
            </span>
            <span className="hidden font-mono text-[11px] font-semibold text-[var(--theme-primary)] sm:inline-block">
              [{seconds}s]
            </span>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1 px-1.5 py-0.5">
              <span className="equalizer-bar" />
              <span className="equalizer-bar" />
              <span className="equalizer-bar" />
              <span className="equalizer-bar" />
              <span className="equalizer-bar" />
            </div>
            <span className="hidden shrink-0 items-center gap-1.5 rounded-full border border-emerald-400/20 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-emerald-300 backdrop-blur-xl sm:inline-flex">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
              Working
            </span>
          </div>
        </div>

        {/* Dynamic Step / Pest Animation Banner */}
        <div className="flex items-center justify-between gap-3 pt-0.5">
          <div className="flex min-w-0 items-center gap-2.5">
            {cropPestAnimation ? (
              <div className="pest-avatar shrink-0">
                <span className="pest-caterpillar">🐛</span>
              </div>
            ) : (
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-[#D6FF3A]/30 bg-[#D6FF3A]/10 text-emerald-300 shadow-[0_0_12px_rgba(214,255,58,0.3)]">
                <span className="animate-spin-slow text-[13px]">⚡</span>
              </div>
            )}
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5">
                <span className="text-[11px] font-semibold text-zinc-300">
                  {copy.title}
                </span>
              </div>
              <p className="truncate text-[12.5px] font-medium tracking-tight text-zinc-100 sm:text-[13px]">
                {copy.desc}
              </p>
            </div>
          </div>

          <span className="hidden shrink-0 font-mono text-[10.5px] font-semibold text-[var(--theme-primary)] sm:inline-block">
            {langKey === "hi" ? "बीता समय" : langKey === "en" ? "Elapsed time" : "गेलेला वेळ"}
          </span>
        </div>

        {/* Fluid Laser Track */}
        <div className="laser-track">
          <div className="laser-beam" />
        </div>
      </div>
    </div>
  );
}
