import { RELEASES } from "../data/content";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Releases() {
  const { t } = useI18n();
  const r = t.releasesPage;

  return (
    <div className="fade-in mx-auto max-w-3xl px-4 py-12 sm:px-6 sm:py-16">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
          {r.eyebrow}
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-white sm:text-4xl">
          {r.title}
        </h1>
        <p className="mt-3 text-[14px] text-zinc-500">{r.sub}</p>
      </div>

      <div className="relative mt-12 space-y-0 border-l border-emerald-500/20 pl-6 sm:pl-8">
        {RELEASES.map((rel, i) => (
          <article key={rel.version} className="relative pb-12 last:pb-0">
            <span
              className={`absolute -left-[1.55rem] top-1 h-3 w-3 rounded-full border-2 sm:-left-[2.05rem] ${
                i === 0
                  ? "border-emerald-400 bg-emerald-500 shadow-[0_0_12px_rgba(0,201,80,0.6)]"
                  : "border-zinc-600 bg-zinc-800"
              }`}
            />
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="font-mono text-sm font-bold text-emerald-400">v{rel.version}</span>
              <span className="font-mono text-[11px] text-zinc-600">{rel.date}</span>
              {i === 0 && (
                <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-300">
                  {r.latest}
                </span>
              )}
            </div>
            <h2 className="mt-1.5 font-display text-lg font-semibold text-white sm:text-xl">
              {rel.title}
            </h2>
            <ul className="mt-3 space-y-2 text-[13.5px] text-zinc-400">
              {rel.highlights.map((h) => (
                <li key={h} className="flex gap-2">
                  <span className="text-emerald-500">✓</span>
                  <span>{h}</span>
                </li>
              ))}
            </ul>
          </article>
        ))}
      </div>

      <div className="mt-14 rounded-3xl border border-white/[0.07] bg-white/[0.03] p-8 text-center">
        <p className="text-sm text-zinc-400">{r.try}</p>
        <div className="mt-4">
          <PrimaryCTA label={t.home.ctaChat} />
        </div>
      </div>
    </div>
  );
}
