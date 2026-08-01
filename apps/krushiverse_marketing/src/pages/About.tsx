import { COMPANY, CHAT_URL } from "../lib/config";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function About() {
  const { t } = useI18n();
  const a = t.aboutPage;

  return (
    <div className="fade-in mx-auto max-w-2xl px-4 py-12 sm:px-6 sm:py-16">
      <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
        {a.eyebrow}
      </p>
      <h1 className="mt-2 font-display text-3xl font-semibold text-white sm:text-4xl">
        {COMPANY.name}
      </h1>
      <p className="mt-4 text-[15px] leading-relaxed text-zinc-400">
        {a.p1}{" "}
        <a href={CHAT_URL} className="text-emerald-400 hover:underline">
          chat.aikrushimitra.in
        </a>
        .
      </p>

      <div className="mt-8 space-y-4 text-[15px] leading-relaxed text-zinc-400">
        <p>{a.p2}</p>
        <p>{a.p3}</p>
      </div>

      <div className="mt-10 grid gap-3 sm:grid-cols-2">
        {[
          { k: a.company, v: COMPANY.name },
          { k: a.product, v: COMPANY.product },
          { k: a.platform, v: COMPANY.platform },
          { k: a.location, v: COMPANY.city },
        ].map((row) => (
          <div key={row.k} className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-4">
            <div className="text-[11px] uppercase tracking-wide text-zinc-600">{row.k}</div>
            <div className="mt-1 text-sm font-semibold text-zinc-100">{row.v}</div>
          </div>
        ))}
      </div>

      <div className="mt-12 text-center">
        <PrimaryCTA label={t.home.ctaChat} />
        <p className="mt-4 text-[12px] text-zinc-600">
          <a href={`mailto:${COMPANY.email}`} className="text-emerald-400/90 hover:underline">
            {COMPANY.email}
          </a>
        </p>
      </div>
    </div>
  );
}
