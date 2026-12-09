import { useState } from "react";
import { RELEASES } from "../data/content";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Releases() {
  const { t, lang } = useI18n();
  const r = t.releasesPage;
  const isMr = lang === "mr";
  const isHi = lang === "hi";
  const [copiedCurl, setCopiedCurl] = useState(false);

  return (
    <div className="relative min-h-screen bg-[#030706] font-sans antialiased overflow-hidden py-12 sm:py-16">
      {/* ═══ AMBIENT GLOW SYSTEM ═══ */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden z-0">
        <div className="glow-orb-emerald -top-24 left-1/3 h-[600px] w-[600px] opacity-20" />
        <div className="glow-orb-lime top-1/2 -right-32 h-[500px] w-[500px] opacity-15" />
      </div>

      <div className="relative z-10 mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        {/* ═══ HERO SECTION ═══ */}
        <div className="mx-auto max-w-4xl text-center fade-in">
          <div className="page-header-eyebrow">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_rgba(0,201,80,0.8)]" />
            <span>{r.eyebrow}</span>
          </div>

          <h1 className="mt-4 page-header-title">
            <span className="brand-text">{r.title}</span>
          </h1>

          <p className="page-header-sub mx-auto">
            {r.sub}
          </p>

          <div className="mt-6 inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-4 py-1.5 text-[12px] font-bold backdrop-blur-md">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
            <span className="text-emerald-300">
              {RELEASES.length} Production Releases · Current: v{RELEASES[0]?.version} · 18.12M Model
            </span>
          </div>
        </div>

        {/* ═══ RELEASES TIMELINE ═══ */}
        <div className="relative mx-auto mt-14 max-w-4xl">
          {/* Vertical Spine Line */}
          <div className="absolute left-4 sm:left-6 top-0 bottom-0 w-px bg-gradient-to-b from-emerald-400 via-emerald-500/30 to-transparent" />

          <div className="space-y-10">
            {RELEASES.map((rel, i) => {
              const isLatest = i === 0;
              return (
                <article key={rel.version} className="relative pl-12 sm:pl-16">
                  {/* Timeline Node */}
                  <span
                    className={`absolute left-2 sm:left-4 top-4 h-5 w-5 rounded-full border-2 transition-all ${
                      isLatest
                        ? "border-emerald-400 bg-emerald-500 shadow-[0_0_20px_rgba(0,201,80,0.9)] scale-110"
                        : "border-zinc-600 bg-[#07100b]"
                    }`}
                  />

                  {/* Release Card */}
                  <div className={`card-luxury p-6 sm:p-8 ${isLatest ? "border-emerald-500/30 bg-gradient-to-b from-emerald-500/[0.06] to-transparent" : ""}`}>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-2.5">
                        <span className="font-mono text-lg font-extrabold text-emerald-400">
                          v{rel.version}
                        </span>
                        <span className="font-mono text-[11px] text-zinc-500 bg-white/[0.04] px-2.5 py-0.5 rounded-full border border-white/[0.06]">
                          {rel.date}
                        </span>
                        {isLatest && (
                          <span className="badge-pill-lime text-[10px] font-extrabold uppercase">
                            {r.latest}
                          </span>
                        )}
                        {rel.title.toLowerCase().includes("breaking") && (
                          <span className="rounded-full bg-amber-500/20 border border-amber-500/30 px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-amber-300">
                            Breaking Change
                          </span>
                        )}
                      </div>

                      <span className="font-mono text-[11px] text-zinc-500">
                        Production Gate Passed
                      </span>
                    </div>

                    <h2 className="mt-3 font-display text-2xl font-bold text-white">
                      {rel.title}
                    </h2>

                    {/* Highlights List */}
                    <div className="mt-5 space-y-2.5">
                      {rel.highlights.map((h, idx) => (
                        <div key={idx} className="flex items-start gap-3 text-[14px] leading-relaxed text-zinc-300">
                          <span className="mt-1 text-emerald-400 font-bold text-xs">✓</span>
                          <span>{h}</span>
                        </div>
                      ))}
                    </div>

                    {/* Code Snippet Widget for Latest */}
                    {isLatest && (
                      <div className="mt-6 card-luxury-inner font-mono text-[12px]">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-zinc-500">// KrushiVerseAI Production Deployment Target</span>
                          <button
                            type="button"
                            onClick={() => {
                              navigator.clipboard?.writeText("curl -X GET https://chat.aikrushimitra.in/health");
                              setCopiedCurl(true);
                              setTimeout(() => setCopiedCurl(false), 1800);
                            }}
                            className="rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[10.5px] text-zinc-300 hover:border-emerald-400/40 hover:text-white transition"
                          >
                            {copiedCurl ? "✓ Copied" : "Copy"}
                          </button>
                        </div>
                        <div className="mt-1.5 text-emerald-400 break-all">
                          curl -X GET https://chat.aikrushimitra.in/health
                        </div>
                        <div className="mt-1 text-lime-300 break-all">
                          {`{"ok":true,"service":"krushi-api-node","version":"${rel.version}","gateway":"node"}`}
                        </div>
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>

        {/* ═══ BOTTOM CTA CARD ═══ */}
        <div className="mt-16 mx-auto max-w-2xl text-center">
          <div className="card-luxury p-8 sm:p-10 border-emerald-500/30 bg-gradient-to-br from-emerald-500/[0.10] via-black to-lime-500/[0.05]">
            <h3 className="font-display text-2xl font-bold text-white">
              {isMr ? "नवीनतम आवृत्ती वापरून पहा" : isHi ? "नवीनतम संस्करण आज़माएं" : "Test the Latest Production Release"}
            </h3>
            <p className="mt-3 text-sm text-zinc-400">
              {r.try}
            </p>
            <div className="mt-6 flex flex-col items-center gap-3">
              <PrimaryCTA label={t.home.ctaChat} />
              <span className="font-mono text-[11px] text-zinc-500">
                chat.aikrushimitra.in · Zero Configuration
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
