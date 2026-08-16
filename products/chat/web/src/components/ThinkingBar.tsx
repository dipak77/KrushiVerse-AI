import { useState, useEffect } from "react";

const REASONING_STAGES = {
  mr: [
    { title: "ज्ञानकोश शोध", desc: "ICAR व कृषी विद्यापीठ संदर्भ शोधत आहे…" },
    { title: "कीड व रोग विश्लेषण", desc: "पिकावरील अळी, रोग लक्षणे व कीड प्रादुर्भाव तपासत आहे…" },
    { title: "डोस व सिंचन गणित", desc: "प्रति लिटर/एकर अचूक रासायनिक व सेंद्रिय मात्रा मोजत आहे…" },
    { title: "सल्ला अंतिम टप्पा", desc: "शेतकऱ्यांसाठी स्थानिक भाषेत अचूक सल्ला तयार करत आहे…" },
  ],
  hi: [
    { title: "ज्ञानकोश खोज", desc: "ICAR एवं कृषि विश्वविद्यालय संदर्भ खोज जारी है…" },
    { title: "कीट एवं रोग विश्लेषण", desc: "फसल कीट (Ali/Pests) एवं रोग लक्षणों का गहन विश्लेषण…" },
    { title: "खुराक एवं सिंचाई गणना", desc: "प्रति लीटर/एकड़ सटीक रासायनिक व जैविक खुराक गणना…" },
    { title: "अंतिम परामर्श", desc: "सटीक एवं प्रमाणिक कृषि सलाह तैयार की जा रही है…" },
  ],
  en: [
    { title: "Knowledge Retrieval", desc: "Cross-referencing ICAR & Agronomic Knowledge Graph…" },
    { title: "Pathology & Pest Diagnostics", desc: "Analyzing crop pests (Ali), leaf symptoms & outbreak risk…" },
    { title: "Dosage & Physics Calculations", desc: "Calculating precise dose per liter/acre & fertigation metrics…" },
    { title: "Finalizing Advisory", desc: "Synthesizing localized actionable farmer advisory…" },
  ],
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
  const [stageIdx, setStageIdx] = useState(0);
  const [seconds, setSeconds] = useState(0.4);

  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const stages = REASONING_STAGES[langKey] || REASONING_STAGES.mr;

  useEffect(() => {
    if (!active) {
      setStageIdx(0);
      setSeconds(0.4);
      return;
    }

    const timerInterval = setInterval(() => {
      setSeconds((prev) => +(prev + 0.2).toFixed(1));
    }, 200);

    const stageInterval = setInterval(() => {
      setStageIdx((prev) => (prev + 1) % stages.length);
    }, 1800);

    return () => {
      clearInterval(timerInterval);
      clearInterval(stageInterval);
    };
  }, [active, stages.length]);

  if (!active) return null;

  const currentStage = stages[stageIdx] || stages[0];

  return (
    <div className="relative z-20 overflow-hidden border-b border-[#D6FF3A]/20 bg-[rgba(5,14,7,0.92)] shadow-[0_8px_32px_rgba(0,0,0,0.5)] backdrop-blur-[28px] backdrop-saturate-[180%] transition-all duration-300">
      <div className="pointer-events-none absolute inset-0">
        <div className="thinker-shimmer absolute inset-0 opacity-25" />
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-[#D6FF3A]/[0.06] to-transparent" />
      </div>

      <div className="relative z-10 mx-auto max-w-[760px] space-y-2.5 px-4 py-3 sm:px-6 sm:py-3.5">
        {/* Top bar with telemetry */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="relative flex h-2.5 w-2.5">
              <span className="live-dot absolute inline-flex h-full w-full rounded-full bg-[#D6FF3A] opacity-80" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-[#D6FF3A] shadow-[0_0_12px_rgba(214,255,58,0.9)]" />
            </span>
            <span className="brand-text truncate text-[13px] font-bold tracking-tight">
              AI Krushi Mitra • Reasoning Synapse
            </span>
            <span className="hidden font-mono text-[11px] font-semibold text-[#D6FF3A]/80 sm:inline-block">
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
              Fast RAG • 18.12M Pro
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
                <span className="rounded bg-[#D6FF3A]/20 px-1.5 py-0.2 font-mono text-[10px] font-bold uppercase tracking-wide text-[#D6FF3A]">
                  Step {stageIdx + 1}/4
                </span>
                <span className="text-[11px] font-semibold text-zinc-300">
                  {currentStage.title}
                </span>
              </div>
              <p className="truncate text-[12.5px] font-medium tracking-tight text-zinc-100 sm:text-[13px]">
                {currentStage.desc}
              </p>
            </div>
          </div>

          <span className="hidden shrink-0 font-mono text-[10.5px] font-semibold text-[#D6FF3A]/80 sm:inline-block">
            Bioluminescent Telemetry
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
