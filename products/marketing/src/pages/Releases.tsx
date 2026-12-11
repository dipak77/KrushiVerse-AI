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
    <div className="relative min-h-screen bg-[#FAFBF8] font-sans antialiased overflow-hidden py-12 sm:py-16">
      <div className="relative z-10 mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        {/* ═══ HERO SECTION ═══ */}
        <div className="mx-auto max-w-4xl text-center fade-in">
          <div className="page-header-eyebrow">
            <span className="h-2 w-2 rounded-full bg-[#0B6B45] animate-pulse" />
            <span>{r.eyebrow}</span>
          </div>

          <h1 className="mt-4 page-header-title">
            <span className="gradient-text-luxury">{r.title}</span>
          </h1>

          <p className="page-header-sub mx-auto">
            {r.sub}
          </p>

          <div className="mt-6 badge-pill-emerald px-4 py-1.5 text-[12px] font-bold">
            <span className="h-2 w-2 rounded-full bg-[#0B6B45] animate-pulse" />
            <span>
              {RELEASES.length} Production Releases · Current: v{RELEASES[0]?.version} · 18.12M Model
            </span>
          </div>
        </div>

        {/* ═══ RELEASES TIMELINE ═══ */}
        <div className="relative mx-auto mt-14 max-w-4xl">
          {/* Vertical Spine Line */}
          <div className="absolute left-4 sm:left-6 top-0 bottom-0 w-px bg-gradient-to-b from-[#0B6B45] via-[#C6E0D0] to-transparent" />

          <div className="space-y-10">
            {RELEASES.map((rel, i) => {
              const isLatest = i === 0;
              return (
                <article key={rel.version} className="relative pl-12 sm:pl-16">
                  {/* Timeline Node */}
                  <span
                    className={`absolute left-2 sm:left-4 top-4 h-5 w-5 rounded-full border-2 transition-all ${
                      isLatest
                        ? "border-[#0B6B45] bg-[#0B6B45] shadow-[0_0_0_4px_rgba(11,107,69,0.16)] scale-110"
                        : "border-[#C8D1BE] bg-white"
                    }`}
                  />

                  {/* Release Card */}
                  <div className={`card-luxury p-6 sm:p-8 ${isLatest ? "border-[#0B6B45]/35" : ""}`}>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-2.5">
                        <span className="font-mono text-lg font-extrabold gradient-text-luxury">
                          v{rel.version}
                        </span>
                        <span className="font-mono text-[11px] text-[#4E5E56] bg-[#F2F5EE] px-2.5 py-0.5 rounded-full border border-[#DCE2D5]">
                          {rel.date}
                        </span>
                        {isLatest && (
                          <span className="badge-pill-lime text-[10px] font-bold uppercase">
                            {r.latest}
                          </span>
                        )}
                        {rel.title.toLowerCase().includes("breaking") && (
                          <span className="rounded-full bg-amber-500/15 border border-amber-500/30 px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-amber-800">
                            Breaking Change
                          </span>
                        )}
                      </div>

                      <span className="font-mono text-[11px] text-[#4E5E56]">
                        Production Gate Passed
                      </span>
                    </div>

                    <h2 className="mt-3 font-display text-2xl font-bold text-[#0F1714]">
                      {isLatest ? <span className="gradient-text-luxury">{rel.title}</span> : rel.title}
                    </h2>

                    {/* Highlights List */}
                    <div className="mt-5 space-y-2.5">
                      {rel.highlights.map((h, idx) => (
                        <div key={idx} className="flex items-start gap-3 text-[14px] leading-relaxed text-[#3E4D45]">
                          <span className="mt-1 text-[#0B6B45] font-bold text-xs">✓</span>
                          <span>{h}</span>
                        </div>
                      ))}
                    </div>

                    {/* Code Snippet Widget for Latest */}
                    {isLatest && (
                      <div className="mt-6 rounded-2xl bg-gradient-to-br from-[#062113] via-[#0B3B21] to-[#11512E] border border-[#1B633C] p-4 sm:p-5 font-mono text-[12px] text-[#ECFDF5] shadow-[0_12px_32px_-12px_rgba(6,33,19,0.45)]">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[#A7F3D0]">// KrushiVerseAI Production Deployment Target</span>
                          <button
                            type="button"
                            onClick={() => {
                              navigator.clipboard?.writeText("curl -X GET https://chat.aikrushimitra.in/health");
                              setCopiedCurl(true);
                              setTimeout(() => setCopiedCurl(false), 1800);
                            }}
                            className="rounded-lg border border-[#34D399]/30 bg-[#062113]/60 px-2.5 py-1 text-[10.5px] font-semibold text-[#ECFDF5] hover:bg-[#0B6B45] hover:border-[#6EE7B7]/50 hover:text-white transition"
                          >
                            {copiedCurl ? "✓ Copied" : "Copy"}
                          </button>
                        </div>
                        <div className="mt-2 text-[#6EE7B7] font-semibold break-all">
                          curl -X GET https://chat.aikrushimitra.in/health
                        </div>
                        <div className="mt-1 text-[#D9F99D] break-all">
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
          <div className="card-luxury p-8 sm:p-10 border-[#C6E0D0] bg-gradient-to-br from-[#FFFFFF] to-[#EFF7F2]">
            <h3 className="font-display text-2xl font-bold gradient-text-luxury">
              {isMr ? "नवीनतम आवृत्ती वापरून पहा" : isHi ? "नवीनतम संस्करण आज़माएं" : "Test the Latest Production Release"}
            </h3>
            <p className="mt-3 text-sm text-[#415149]">
              {r.try}
            </p>
            <div className="mt-6 flex flex-col items-center gap-3">
              <PrimaryCTA label={t.home.ctaChat} />
              <span className="font-mono text-[11px] text-[#4E5E56]">
                chat.aikrushimitra.in · Zero Configuration
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
