import { COMPANY, CHAT_URL, DASHBOARD_URL } from "../lib/config";
import { PrimaryCTA, SecondaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Product() {
  const { t } = useI18n();
  const p = t.productPage;
  const features = t.home.features;
  const products = t.home.products;

  return (
    <div className="fade-in mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="max-w-2xl">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
          {p.eyebrow}
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">
          {COMPANY.platform}
        </h1>
        <p className="mt-4 text-[15px] leading-relaxed text-zinc-400 sm:text-base">{p.intro}</p>
      </div>

      <div className="mt-12 overflow-hidden rounded-3xl border border-white/[0.08] bg-gradient-to-br from-emerald-500/[0.08] to-transparent p-6 sm:p-8">
        <h2 className="font-display text-xl font-semibold text-white">{p.archTitle}</h2>
        <p className="mt-2 max-w-2xl text-[13px] text-zinc-500 sm:text-sm">{p.archSub}</p>
        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          {p.cols.map((col) => (
            <div key={col.host} className="rounded-2xl border border-white/[0.08] bg-black/30 p-5">
              <div className="font-mono text-[11px] text-emerald-400/90">{col.host}</div>
              <div className="mt-1 text-sm font-semibold text-white">{col.role}</div>
              <div className="mt-1 text-[10px] font-bold uppercase tracking-wide text-zinc-500">
                {col.status}
              </div>
              <ul className="mt-4 space-y-1.5 text-[12.5px] text-zinc-400">
                {col.items.map((i) => (
                  <li key={i}>· {i}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-14 space-y-6">
        <h2 className="font-display text-2xl font-semibold text-white">{p.surfacesTitle}</h2>
        {products.map((prod) => (
          <article
            key={prod.id}
            className="rounded-3xl border border-white/[0.07] bg-white/[0.025] p-6 sm:p-8"
          >
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-display text-lg font-semibold text-white sm:text-xl">
                {prod.name}
              </h3>
              <span className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[10px] font-bold uppercase text-zinc-400">
                {prod.badge}
              </span>
            </div>
            <p className="mt-1 font-mono text-[11px] text-zinc-600">{prod.host}</p>
            <p className="mt-3 max-w-2xl text-[14px] leading-relaxed text-zinc-400">{prod.summary}</p>
            <ul className="mt-4 grid gap-2 sm:grid-cols-3">
              {prod.points.map((pt) => (
                <li
                  key={pt}
                  className="rounded-xl border border-white/[0.05] bg-black/20 px-3 py-2.5 text-[12.5px] text-zinc-300"
                >
                  {pt}
                </li>
              ))}
            </ul>
            <div className="mt-5">
              {prod.id === "chat" && (
                <a href={CHAT_URL} className="text-sm font-semibold text-emerald-400">
                  {p.openChat}
                </a>
              )}
              {prod.id === "dashboard" && (
                <a href={DASHBOARD_URL} className="text-sm font-semibold text-zinc-400">
                  {p.dashSoon}
                </a>
              )}
            </div>
          </article>
        ))}
      </div>

      <div className="mt-14">
        <h2 className="font-display text-2xl font-semibold text-white">{p.capTitle}</h2>
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => (
            <div key={f.title} className="rounded-2xl border border-white/[0.06] p-4">
              <div className="text-lg">{f.icon}</div>
              <div className="mt-2 text-sm font-semibold text-zinc-100">{f.title}</div>
              <p className="mt-1 text-[12.5px] leading-relaxed text-zinc-500">{f.body}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-14 rounded-3xl border border-emerald-500/20 bg-emerald-500/[0.06] p-8 text-center">
        <h2 className="font-display text-xl font-semibold text-white sm:text-2xl">{p.tryTitle}</h2>
        <p className="mx-auto mt-2 max-w-md text-sm text-zinc-400">{p.trySub}</p>
        <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <PrimaryCTA label={t.home.ctaChat} />
          <SecondaryCTA label={p.dashSoon.replace(" →", "")} />
        </div>
      </div>
    </div>
  );
}
