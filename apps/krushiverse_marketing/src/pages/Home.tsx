import { COMPANY, CHAT_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES } from "../data/content";
import type { PageId } from "../data/content";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Home({ onNavigate }: { onNavigate: (id: PageId, slug?: string) => void }) {
  const { t, tagline } = useI18n();
  const h = t.home;
  const latestRelease = RELEASES[0];
  const latestPosts = BLOG_POSTS.slice(0, 2);

  return (
    <div className="fade-in">
      <section className="relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(0,201,80,0.12),transparent_55%)]" />
        <div className="relative mx-auto max-w-6xl px-4 pb-16 pt-12 sm:px-6 sm:pb-24 sm:pt-20">
          <div className="mx-auto max-w-3xl text-center">
            <div className="mb-5 inline-flex flex-wrap items-center justify-center gap-2 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1 text-[11px] font-semibold text-emerald-300 sm:text-xs">
              <span className="live-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
              {h.badge}
            </div>

            <h1 className="font-display text-[2.15rem] font-semibold leading-[1.12] tracking-tight text-white sm:text-5xl md:text-[3.35rem]">
              <span className="brand-text">{COMPANY.product}</span>
              <span className="mt-2 block text-zinc-100 sm:mt-3">{h.heroTitle}</span>
            </h1>

            <p className="mx-auto mt-4 max-w-xl text-[14px] leading-relaxed text-zinc-500 sm:mt-5 sm:text-[16px]">
              {tagline}
            </p>

            <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row sm:gap-4">
              <PrimaryCTA label={h.ctaChat} />
              <a
                href="#mission"
                className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.03] px-6 py-3.5 text-sm font-semibold text-zinc-200 transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.06]"
              >
                {h.ctaMission}
              </a>
            </div>

            <p className="mt-4 text-[12px] text-zinc-600">
              {h.liveChat}{" "}
              <a href={CHAT_URL} className="text-emerald-400/90 hover:underline">
                chat.aikrushimitra.in
              </a>
              {" · "}
              {h.founderLine}
            </p>
          </div>

          <div className="mx-auto mt-14 grid max-w-3xl grid-cols-2 gap-3 sm:mt-16 sm:grid-cols-4 sm:gap-4">
            {h.stats.map((s) => (
              <div
                key={s.label}
                className="rounded-2xl border border-white/[0.06] bg-white/[0.03] px-3 py-4 text-center shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]"
              >
                <div className="font-display text-lg font-semibold text-white sm:text-xl">{s.value}</div>
                <div className="mt-0.5 text-[11px] text-zinc-500 sm:text-xs">{s.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="mission" className="border-t border-white/[0.05] bg-black/25">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="grid gap-8 lg:grid-cols-12 lg:gap-10">
            <div className="lg:col-span-5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
                {h.missionEyebrow}
              </p>
              <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
                {h.missionTitle}
              </h2>
              <p className="mt-4 text-[14px] leading-relaxed text-zinc-500 sm:text-[15px]">
                {h.missionPurpose}
              </p>
              <div className="mt-6 flex flex-wrap gap-2">
                {h.tags.map((tag) => (
                  <span
                    key={tag}
                    className="rounded-full border border-emerald-500/20 bg-emerald-500/[0.07] px-3 py-1 text-[11px] font-medium text-emerald-300/90"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
              <article className="glass rounded-3xl p-6 sm:p-7">
                <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                  {h.missionLabel}
                </div>
                <p className="mt-3 text-[14px] leading-relaxed text-zinc-300 sm:text-[15px]">
                  {h.missionText}
                </p>
              </article>
              <article className="rounded-3xl border border-white/[0.07] bg-gradient-to-br from-emerald-500/[0.08] to-transparent p-6 sm:p-7">
                <div className="text-[11px] font-bold uppercase tracking-wider text-amber-400/90">
                  {h.visionLabel}
                </div>
                <p className="mt-3 text-[14px] leading-relaxed text-zinc-300 sm:text-[15px]">
                  {h.visionText}
                </p>
              </article>
            </div>
          </div>
        </div>
      </section>

      <section id="bharat" className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
              {h.bharatEyebrow}
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
              {h.bharatTitle}
            </h2>
            <p className="mt-3 text-[14px] text-zinc-500">{h.bharatSub}</p>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2">
            {h.pillars.map((p) => (
              <div
                key={p.title}
                className="group relative overflow-hidden rounded-3xl border border-white/[0.07] bg-white/[0.025] p-5 transition hover:border-emerald-500/30 sm:p-6"
              >
                <div className="pointer-events-none absolute -right-6 -top-6 h-24 w-24 rounded-full bg-emerald-500/10 blur-2xl" />
                <div className="relative flex gap-4">
                  <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-2xl ring-1 ring-emerald-500/25">
                    {p.icon}
                  </span>
                  <div>
                    <h3 className="text-[15px] font-semibold text-white sm:text-base">{p.title}</h3>
                    <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-500 sm:text-[13.5px]">
                      {p.body}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="achieved" className="border-t border-white/[0.05] bg-black/20">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
                {h.achievedEyebrow}
              </p>
              <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
                {h.achievedTitle}
              </h2>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("releases")}
              className="text-sm font-semibold text-emerald-400 hover:underline"
            >
              {h.changelog}
            </button>
          </div>
          <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {h.achievements.map((a) => (
              <article
                key={a.title}
                className="rounded-2xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-5"
              >
                <span className="rounded-md bg-emerald-500/12 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-400">
                  {a.tag}
                </span>
                <h3 className="mt-3 font-display text-[15px] font-semibold text-white">{a.title}</h3>
                <p className="mt-1.5 text-[12.5px] leading-relaxed text-zinc-500">{a.detail}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="plan" className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="max-w-xl">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
              {h.planEyebrow}
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
              {h.planTitle}
            </h2>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {h.roadmap.map((r) => (
              <div
                key={r.phase}
                className={`relative rounded-3xl border p-6 ${
                  r.status === "live"
                    ? "border-emerald-500/30 bg-emerald-500/[0.06]"
                    : "border-white/[0.07] bg-white/[0.025]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-emerald-400/90">
                    {r.phase}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      r.status === "live"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : r.status === "next"
                          ? "bg-amber-500/15 text-amber-200/90"
                          : "bg-white/10 text-zinc-400"
                    }`}
                  >
                    {r.status}
                  </span>
                </div>
                <h3 className="mt-3 font-display text-lg font-semibold text-white">{r.title}</h3>
                <ul className="mt-4 space-y-2 text-[13px] text-zinc-400">
                  {r.items.map((item) => (
                    <li key={item} className="flex gap-2">
                      <span className="text-emerald-400">→</span>
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="products" className="border-t border-white/[0.05] bg-black/20">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="max-w-xl">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
              {h.productEyebrow}
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
              {h.productTitle}
            </h2>
            <p className="mt-3 text-[14px] leading-relaxed text-zinc-500 sm:text-[15px]">
              {h.productSub}
            </p>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {h.products.map((p) => (
              <article
                key={p.id}
                className="group flex flex-col rounded-3xl border border-white/[0.07] bg-gradient-to-b from-white/[0.04] to-transparent p-5 transition hover:border-emerald-500/30 sm:p-6"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-300">
                    {p.badge}
                  </span>
                  <span className="font-mono text-[10px] text-zinc-600">{p.host}</span>
                </div>
                <h3 className="mt-4 font-display text-lg font-semibold text-white">{p.name}</h3>
                <p className="mt-2 flex-1 text-[13px] leading-relaxed text-zinc-500">{p.summary}</p>
                <ul className="mt-4 space-y-1.5 text-[12.5px] text-zinc-400">
                  {p.points.map((pt) => (
                    <li key={pt} className="flex gap-2">
                      <span className="text-emerald-400">✓</span>
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
                <div className="mt-6">
                  {p.hrefKey === "chat" ? (
                    <a href={CHAT_URL} className="inline-flex text-sm font-semibold text-emerald-400">
                      {p.cta} →
                    </a>
                  ) : (
                    <button
                      type="button"
                      onClick={() => onNavigate("product")}
                      className="text-sm font-semibold text-emerald-400"
                    >
                      {p.cta} →
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="grid gap-10 lg:grid-cols-2">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
                {h.howEyebrow}
              </p>
              <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
                {h.howTitle}
              </h2>
              <p className="mt-3 text-[14px] leading-relaxed text-zinc-500">
                {h.howBody}
                <strong className="font-medium text-zinc-300">{h.howBodyStrong}</strong>
                {" → scheme/agri RAG → neural."}
              </p>
              <div className="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-3">
                {h.tech.map((row) => (
                  <div
                    key={row.k}
                    className="rounded-xl border border-white/[0.06] bg-white/[0.03] px-3 py-3"
                  >
                    <div className="text-[10px] font-semibold uppercase tracking-wide text-zinc-600">
                      {row.k}
                    </div>
                    <div className="mt-1 text-[12px] font-medium text-zinc-200">{row.v}</div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
                {h.refEyebrow}
              </p>
              <h2 className="mt-2 font-display text-xl font-semibold text-white sm:text-2xl">
                {h.refTitle}
              </h2>
              <ul className="mt-6 space-y-3">
                {h.refs.map((r) => (
                  <li
                    key={r.label}
                    className="flex gap-3 rounded-2xl border border-white/[0.06] bg-white/[0.02] px-4 py-3"
                  >
                    <span className="mt-0.5 text-emerald-400">◆</span>
                    <div>
                      <div className="text-[13px] font-semibold text-zinc-100">{r.label}</div>
                      <div className="text-[12px] text-zinc-500">{r.note}</div>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      <section className="border-t border-white/[0.05] bg-black/15">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="text-center">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
              {h.capEyebrow}
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
              {h.capTitle}
            </h2>
          </div>
          <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 sm:gap-4">
            {h.features.map((f) => (
              <div
                key={f.title}
                className="rounded-2xl border border-white/[0.06] bg-white/[0.025] p-5 transition hover:border-emerald-500/25"
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/10 text-xl ring-1 ring-emerald-500/20">
                  {f.icon}
                </div>
                <h3 className="mt-3 text-[15px] font-semibold text-zinc-100">{f.title}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-500">{f.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="border-t border-white/[0.05] bg-black/20">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-16 sm:px-6 sm:py-20 lg:grid-cols-2">
          <div className="rounded-3xl border border-white/[0.07] bg-white/[0.03] p-6 sm:p-8">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
              {h.latestRelease}
            </p>
            <h2 className="mt-2 font-display text-xl font-semibold text-white sm:text-2xl">
              v{latestRelease?.version} · {latestRelease?.title}
            </h2>
            <p className="mt-1 font-mono text-[11px] text-zinc-600">{latestRelease?.date}</p>
            <ul className="mt-5 space-y-2 text-[13px] text-zinc-400">
              {latestRelease?.highlights.map((item) => (
                <li key={item} className="flex gap-2">
                  <span className="text-emerald-400">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
            <button
              type="button"
              onClick={() => onNavigate("releases")}
              className="mt-6 text-sm font-semibold text-emerald-400"
            >
              {h.allReleases}
            </button>
          </div>
          <div className="rounded-3xl border border-white/[0.07] bg-white/[0.03] p-6 sm:p-8">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
              {h.fromBlog}
            </p>
            <div className="mt-4 space-y-4">
              {latestPosts.map((post) => (
                <button
                  key={post.slug}
                  type="button"
                  onClick={() => onNavigate("blog", post.slug)}
                  className="block w-full rounded-2xl border border-white/[0.05] bg-black/20 p-4 text-left transition hover:border-emerald-500/30"
                >
                  <div className="flex items-center gap-2 text-[11px] text-zinc-600">
                    <span className="text-emerald-400/80">{post.tag}</span>
                    <span>·</span>
                    <span className="font-mono">{post.date}</span>
                  </div>
                  <div className="mt-1 text-[15px] font-semibold text-zinc-100">{post.title}</div>
                  <p className="mt-1 line-clamp-2 text-[12.5px] text-zinc-500">{post.excerpt}</p>
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => onNavigate("blog")}
              className="mt-6 text-sm font-semibold text-emerald-400"
            >
              {h.allPosts}
            </button>
          </div>
        </div>
      </section>

      <section className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-3xl px-4 py-16 text-center sm:px-6 sm:py-20">
          <h2 className="font-display text-2xl font-semibold text-white sm:text-3xl">
            {h.bottomTitle}
          </h2>
          <p className="mx-auto mt-3 max-w-md text-[14px] text-zinc-500">{h.bottomSub}</p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <PrimaryCTA label={h.ctaChat} />
            <button
              type="button"
              onClick={() => onNavigate("about")}
              className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.03] px-6 py-3.5 text-sm font-semibold text-zinc-200 transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.06]"
            >
              {h.aboutCompany}
            </button>
          </div>
          <p className="mt-6 text-[11px] text-zinc-600">
            {COMPANY.founder}, {COMPANY.founderRole} · {COMPANY.address}
          </p>
        </div>
      </section>
    </div>
  );
}
