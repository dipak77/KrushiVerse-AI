import { RELEASES } from "../data/content";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Releases() {
  const { t } = useI18n();
  const r = t.releasesPage;

  return (
    <div className="fade-in mx-auto max-w-5xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="mx-auto max-w-3xl text-center">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{r.eyebrow}</p>
        <h1 className="mt-2 font-display text-4xl font-semibold text-white">{r.title}</h1>
        <p className="mt-3 text-[15px] text-zinc-500">{r.sub}</p>
        <div className="mt-6 inline-flex items-center gap-2 rounded-full glass px-4 py-2 text-[12px]"><span className="live-dot h-2 w-2 rounded-full bg-emerald-400" /><span className="text-zinc-300">5 releases · Latest v{RELEASES[0]?.version} · 18.12M Model</span></div>
      </div>

      <div className="relative mx-auto mt-14 max-w-3xl">
        <div className="absolute left-4 top-0 bottom-0 w-px bg-gradient-to-b from-emerald-500/40 via-white/10 to-transparent sm:left-6" />
        <div className="space-y-8">
          {RELEASES.map((rel, i) => (
            <article key={rel.version} className="relative pl-12 sm:pl-14">
              <span className={`absolute left-2 top-2 h-4 w-4 rounded-full border-2 sm:left-4 ${i===0 ? "border-emerald-400 bg-emerald-500 shadow-[0_0_16px_rgba(0,201,80,0.7)]" : "border-zinc-600 bg-zinc-800"}`} />
              <div className={`glass rounded-3xl p-6 sm:p-7 ${i===0 ? "ring-1 ring-emerald-500/20" : ""}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-sm font-bold text-emerald-400">v{rel.version}</span>
                  <span className="font-mono text-[11px] text-zinc-600">{rel.date}</span>
                  {i===0 && <span className="rounded-full bg-[#D6FF3A] px-2.5 py-0.5 text-[10px] font-bold uppercase text-black">{r.latest}</span>}
                  {rel.title.toLowerCase().includes("breaking") && <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-300">Breaking</span>}
                </div>
                <h2 className="mt-2 font-display text-xl font-semibold text-white">{rel.title}</h2>
                <ul className="mt-4 space-y-2">
                  {rel.highlights.map((h) => (
                    <li key={h} className="flex gap-2.5 text-[13.5px] leading-relaxed text-zinc-400"><span className="mt-0.5 text-emerald-500">✓</span><span>{h}</span></li>
                  ))}
                </ul>
                {i===0 && (
                  <div className="mt-4 rounded-xl bg-black/40 border border-white/[0.05] p-3 font-mono text-[11px] text-zinc-500">
                    <div className="text-zinc-600">// Model: KrushiVerseAI Mini v3 · 18.12M · GQA 8Q/4KV · 12 layers</div>
                    <div className="mt-1 text-lime-300">npm run deploy:chat -- --model=v3 --rag=3.9k</div>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      </div>

      <div className="mx-auto mt-16 max-w-2xl rounded-[2rem] border border-emerald-500/20 bg-gradient-to-br from-emerald-500/[0.08] to-lime-500/[0.05] p-1">
        <div className="rounded-[1.8rem] bg-black/60 p-8 text-center">
          <p className="text-sm text-zinc-400">{r.try}</p>
          <div className="mt-5 flex justify-center"><PrimaryCTA label={t.home.ctaChat} /></div>
          <p className="mt-3 text-[11px] text-zinc-600">chat.aikrushimitra.in · No install · Marathi/Hindi/English</p>
        </div>
      </div>
    </div>
  );
}
