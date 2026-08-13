import { COMPANY, CHAT_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES } from "../data/content";
import type { PageId } from "../data/content";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Home({ onNavigate }: { onNavigate: (id: PageId, slug?: string) => void }) {
  const { t, tagline } = useI18n();
  const h: any = t.home;
  const latestRelease = RELEASES[0];
  const latestPosts = BLOG_POSTS.slice(0, 2);

  const tickerItems = h.ticker?.items || [
    { crop: "सोयाबीन", price: "₹4,850", change: "+2.3%" },
    { crop: "कापूस", price: "₹7,120", change: "+1.1%" },
    { crop: "कांदा", price: "₹2,450", change: "-0.8%" },
    { crop: "ऊस", price: "₹3,150", change: "+0.5%" },
  ];

  return (
    <div className="fade-in">
      {/* TICKER */}
      <div className="marquee bg-black/40 py-2.5 backdrop-blur">
        <div className="marquee-track gap-8">
          {[...tickerItems, ...tickerItems, ...tickerItems].map((it: any, i: number) => (
            <span key={i} className="inline-flex items-center gap-3 text-[12px]">
              <span className="font-mono text-zinc-500">{h.ticker?.liveLabel || "LIVE MANDI"}</span>
              <span className="font-semibold text-white">{it.crop}</span>
              <span className="text-zinc-300">{it.price}</span>
              <span className={it.change.startsWith("+") ? "text-emerald-400" : "text-red-400"}>{it.change}</span>
              <span className="text-zinc-700">•</span>
            </span>
          ))}
        </div>
      </div>

      {/* HERO */}
      <section className="relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(0,201,80,0.14),transparent_55%)]" />
        <div className="relative mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-20 lg:flex lg:items-center lg:gap-12 lg:py-28">
          <div className="mx-auto max-w-3xl text-center lg:mx-0 lg:max-w-xl lg:text-left">
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1 text-[11px] font-semibold text-emerald-300">
              <span className="live-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
              {h.badge}
              <span className="hidden sm:inline">· {h.trust?.rating || "4.9/5 12k+ farmers"}</span>
            </div>

            <h1 className="font-display text-[2.3rem] font-semibold leading-[1.05] tracking-tight sm:text-5xl md:text-[3.5rem]">
              <span className="brand-text">{COMPANY.product}</span>
              <span className="mt-2 block text-white">{h.heroTitle}</span>
            </h1>

            <p className="mx-auto mt-4 max-w-xl text-[15px] leading-relaxed text-zinc-400 sm:text-[17px] lg:mx-0">
              {h.heroSub || tagline}
            </p>
            <p className="mx-auto mt-2 max-w-xl text-[13px] text-zinc-500 lg:mx-0">{tagline}</p>

            <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:justify-center lg:justify-start">
              <PrimaryCTA label={h.ctaChat} />
              <a href="#mission" className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.03] px-6 py-3.5 text-sm font-semibold text-zinc-200 transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.06]">
                {h.ctaMission}
              </a>
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-[12px] lg:justify-start">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#D6FF3A] px-3 py-1 font-semibold text-black">
                🎤 {h.ctaVoice || "Speak Now"}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-zinc-300">
                {h.ctaWhatsApp || "Join on WhatsApp"}
              </span>
            </div>

            <p className="mt-5 text-[11px] text-zinc-600">
              {h.liveChat} <a href={CHAT_URL} className="text-emerald-400 hover:underline">chat.aikrushimitra.in</a> · {h.founderLine}
            </p>

            <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {h.stats.map((s: any) => (
                <div key={s.label} className="glass rounded-2xl px-3 py-4 text-center">
                  <div className="text-[16px]">{s.icon || "◆"}</div>
                  <div className="font-display mt-1 text-lg font-semibold text-white">{s.value}</div>
                  <div className="mt-0.5 text-[11px] text-zinc-500">{s.label}</div>
                </div>
              ))}
            </div>
          </div>

          {/* FLOATING CHAT MOCK */}
          <div className="relative mx-auto mt-12 max-w-sm lg:mx-0 lg:mt-0 lg:w-[420px] lg:max-w-none">
            <div className="float glass-lime relative overflow-hidden rounded-[2rem] p-3 shadow-[0_30px_80px_rgba(0,0,0,0.6),0_0_80px_rgba(0,201,80,0.15)]">
              <div className="rounded-[1.5rem] bg-[#0a0f0a] p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="h-8 w-8 rounded-full bg-gradient-to-br from-emerald-400 to-lime-300" />
                    <div>
                      <div className="text-[13px] font-semibold text-white">AI Krushi Mitra</div>
                      <div className="flex items-center gap-1 text-[11px] text-emerald-400"><span className="live-dot h-1.5 w-1.5 rounded-full bg-emerald-400" /> Online · 18.12M</div>
                    </div>
                  </div>
                  <div className="text-[10px] text-zinc-600">chat.aikrushimitra.in</div>
                </div>

                <div className="mt-4 space-y-3">
                  <div className="ml-auto max-w-[80%] rounded-2xl rounded-br-md bg-white px-3 py-2.5 text-[13px] text-black">माझ्या टोमॅटोवर काळे डाग आलेत 😟 फोटो पाठवू?</div>
                  <div className="max-w-[90%] rounded-2xl rounded-bl-md bg-[#1a2a1a] p-3">
                    <div className="flex items-center gap-2 text-[11px] font-semibold text-lime-300">✓ Neural · 98% confidence</div>
                    <div className="mt-2 h-20 rounded-xl bg-gradient-to-br from-amber-900/40 to-emerald-900/40 ring-1 ring-white/10 flex items-center justify-center text-[11px] text-zinc-500">📸 Tomato Leaf Image Analyzed</div>
                    <div className="mt-2 text-[12px] font-semibold text-white">Early Blight (Alternaria)</div>
                    <div className="mt-1 text-[11px] leading-relaxed text-zinc-400">Mancozeb 2g/L + Copper. Spray evening. PPE mask+gloves.</div>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-2">
                  <div className="rounded-xl bg-white/[0.04] p-2.5 border border-white/[0.05]">
                    <div className="text-[10px] text-zinc-500">Weather · Nashik</div>
                    <div className="mt-1 text-[13px] font-semibold text-white">32°C ☀️</div>
                    <div className="text-[11px] text-emerald-400">No rain 3 days - spray ok</div>
                  </div>
                  <div className="rounded-xl bg-white/[0.04] p-2.5 border border-white/[0.05]">
                    <div className="text-[10px] text-zinc-500">Mandi · Lasalgaon</div>
                    <div className="mt-1 text-[13px] font-semibold text-white">कांदा ₹2,450</div>
                    <div className="text-[11px] text-red-400">↓ -0.8% today</div>
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-2 rounded-full bg-white/[0.06] px-3 py-2">
                  <span className="text-[12px]">🎤</span>
                  <span className="text-[12px] text-zinc-500">बोला किंवा फोटो पाठवा...</span>
                  <span className="ml-auto h-6 w-6 rounded-full bg-[#D6FF3A] flex items-center justify-center text-[12px] text-black">↗</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* MISSION */}
      <section id="mission" className="border-t border-white/[0.05] bg-black/20">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="grid gap-8 lg:grid-cols-12 lg:gap-10">
            <div className="lg:col-span-5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.missionEyebrow}</p>
              <h2 className="mt-2 font-display text-3xl font-semibold text-white">{h.missionTitle}</h2>
              <p className="mt-4 text-[15px] leading-relaxed text-zinc-500">{h.missionPurpose}</p>
              <div className="mt-6 flex flex-wrap gap-2">
                {h.tags.map((tag: string) => (
                  <span key={tag} className="rounded-full border border-emerald-500/20 bg-emerald-500/[0.07] px-3 py-1 text-[11px] font-medium text-emerald-300/90">{tag}</span>
                ))}
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
              <article className="glass rounded-3xl p-7">
                <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">{h.missionLabel}</div>
                <p className="mt-3 text-[15px] leading-relaxed text-zinc-300">{h.missionText}</p>
              </article>
              <article className="glass-lime rounded-3xl p-7">
                <div className="text-[11px] font-bold uppercase tracking-wider text-amber-400/90">{h.visionLabel}</div>
                <p className="mt-3 text-[15px] leading-relaxed text-zinc-300">{h.visionText}</p>
              </article>
            </div>
          </div>
        </div>
      </section>

      {/* BHARAT */}
      <section className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.bharatEyebrow}</p>
            <h2 className="mt-2 font-display text-3xl font-semibold text-white">{h.bharatTitle}</h2>
            <p className="mt-3 text-[14px] text-zinc-500">{h.bharatSub}</p>
          </div>
          <div className="mt-10 grid gap-4 sm:grid-cols-2">
            {h.pillars.map((p: any) => (
              <div key={p.title} className="glass glass-hover relative overflow-hidden rounded-3xl p-6">
                <div className="pointer-events-none absolute -right-6 -top-6 h-24 w-24 rounded-full bg-emerald-500/10 blur-2xl" />
                <div className="flex gap-4">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/10 text-xl ring-1 ring-emerald-500/20">{p.icon}</div>
                  <div>
                    <h3 className="text-[15px] font-semibold text-white">{p.title}</h3>
                    <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-500">{p.body}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ACHIEVED */}
      <section className="border-t border-white/[0.05] bg-black/15">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="flex items-end justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.achievedEyebrow}</p>
              <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">{h.achievedTitle}</h2>
            </div>
            <button onClick={() => onNavigate("releases")} className="hidden text-sm font-semibold text-emerald-400 sm:block">{h.changelog}</button>
          </div>
          <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {h.achievements.map((a: any) => (
              <div key={a.title} className="glass glass-hover rounded-2xl p-5">
                <div className="inline-flex rounded-full bg-white/[0.06] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-zinc-400">{a.tag}</div>
                <h3 className="mt-3 font-display text-[15px] font-semibold text-white">{a.title}</h3>
                <p className="mt-1 text-[12.5px] leading-relaxed text-zinc-500">{a.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ROADMAP + PRODUCTS */}
      <section className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.planEyebrow}</p>
          <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">{h.planTitle}</h2>
          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            {h.roadmap.map((r: any) => (
              <div key={r.phase} className={`rounded-3xl border p-6 ${r.status === "live" ? "border-emerald-500/30 bg-emerald-500/[0.06]" : r.status === "next" ? "border-amber-500/20 bg-amber-500/[0.04]" : "border-white/[0.06] bg-white/[0.02]"}`}>
                <div className="flex items-center gap-2">
                  <span className={`h-2 w-2 rounded-full ${r.status === "live" ? "bg-emerald-400 shadow-[0_0_8px_rgba(0,201,80,0.6)]" : r.status === "next" ? "bg-amber-400" : "bg-zinc-600"}`} />
                  <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-400">{r.phase}</span>
                  <span className={`ml-auto rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${r.status === "live" ? "bg-emerald-500/20 text-emerald-300" : r.status === "next" ? "bg-amber-500/20 text-amber-300" : "bg-white/10 text-zinc-400"}`}>{r.status}</span>
                </div>
                <h3 className="mt-3 font-display text-[16px] font-semibold text-white">{r.title}</h3>
                <ul className="mt-3 space-y-1.5 text-[12.5px] text-zinc-400">{r.items.map((it: string) => <li key={it}>· {it}</li>)}</ul>
              </div>
            ))}
          </div>

          <div className="mt-16">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.productEyebrow}</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">{h.productTitle}</h2>
            <p className="mt-2 max-w-2xl text-[14px] text-zinc-500">{h.productSub}</p>
            <div className="mt-8 grid gap-4 lg:grid-cols-3">
              {h.products.map((prod: any) => (
                <article key={prod.id} className="glass glass-hover rounded-3xl p-6 sm:p-7">
                  <div className="flex items-center gap-2">
                    <h3 className="font-display text-lg font-semibold text-white">{prod.name}</h3>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${prod.badge === "Live" || prod.badge === "लाइव्ह" ? "bg-[#D6FF3A] text-black" : prod.badge.includes("soon") || prod.badge.includes("लवकर") ? "bg-amber-500/20 text-amber-300" : "bg-white/10 text-zinc-400"}`}>{prod.badge}</span>
                  </div>
                  <p className="mt-1 font-mono text-[11px] text-zinc-600">{prod.host}</p>
                  <p className="mt-3 text-[13px] leading-relaxed text-zinc-400">{prod.summary}</p>
                  <ul className="mt-4 space-y-2">{prod.points.map((pt: string) => <li key={pt} className="rounded-xl border border-white/[0.05] bg-black/20 px-3 py-2 text-[12px] text-zinc-300">· {pt}</li>)}</ul>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* HOW + REFS */}
      <section className="border-t border-white/[0.05] bg-black/20">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="grid gap-10 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.howEyebrow}</p>
              <h2 className="mt-2 font-display text-2xl font-semibold text-white">{h.howTitle}</h2>
              <p className="mt-3 text-[14px] text-zinc-500">{h.howBody}<strong className="font-semibold text-emerald-300">{h.howBodyStrong}</strong> → JSON RAG 20ms → else 18.12M neural.</p>
              <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
                {h.tech.map((row: any) => (
                  <div key={row.k} className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-4">
                    <div className="text-[10px] font-semibold uppercase tracking-wide text-zinc-600">{row.k}</div>
                    <div className="mt-1 text-[12px] font-medium text-zinc-200">{row.v}</div>
                  </div>
                ))}
              </div>
            </div>
            <div className="lg:col-span-5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.refEyebrow}</p>
              <h2 className="mt-2 font-display text-xl font-semibold text-white">{h.refTitle}</h2>
              <ul className="mt-6 space-y-3">
                {h.refs.map((r: any) => (
                  <li key={r.label} className="flex gap-3 rounded-2xl border border-white/[0.06] bg-white/[0.02] px-4 py-3">
                    <span className="mt-0.5 text-emerald-400">◆</span>
                    <div><div className="text-[13px] font-semibold text-zinc-100">{r.label}</div><div className="text-[12px] text-zinc-500">{r.note}</div></div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* CAPABILITIES */}
      <section className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="text-center">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.capEyebrow}</p>
            <h2 className="mt-2 font-display text-3xl font-semibold text-white">{h.capTitle}</h2>
          </div>
          <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {h.features.map((f: any) => (
              <div key={f.title} className="glass glass-hover rounded-2xl p-5">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/10 text-xl ring-1 ring-emerald-500/20">{f.icon}</div>
                <h3 className="mt-3 text-[15px] font-semibold text-zinc-100">{f.title}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-zinc-500">{f.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* TESTIMONIALS + PRICING if exists */}
      {h.testimonials && (
        <section className="border-t border-white/[0.05] bg-black/15">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.testiEyebrow || "Loved by farmers"}</p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-white">{h.testiTitle || "Trusted by 12k+ farmers"}</h2>
            <div className="mt-8 grid gap-4 sm:grid-cols-3">
              {h.testimonials.map((tm: any) => (
                <div key={tm.name} className="glass rounded-2xl p-5">
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-full bg-white/10 flex items-center justify-center">{tm.avatar || "🧑‍🌾"}</div>
                    <div><div className="text-[13px] font-semibold text-white">{tm.name}</div><div className="text-[11px] text-zinc-500">{tm.meta}</div></div>
                    <div className="ml-auto text-[11px] font-bold text-emerald-400">{tm.lift}</div>
                  </div>
                  <p className="mt-3 text-[13px] leading-relaxed text-zinc-400">"{tm.quote}"</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* RELEASE + BLOG */}
      <section className="border-t border-white/[0.05] bg-black/20">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-16 sm:px-6 sm:py-20 lg:grid-cols-2">
          <div className="glass rounded-3xl p-7">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.latestRelease}</p>
            <h2 className="mt-2 font-display text-xl font-semibold text-white">v{latestRelease?.version} · {latestRelease?.title}</h2>
            <p className="mt-1 font-mono text-[11px] text-zinc-600">{latestRelease?.date}</p>
            <ul className="mt-5 space-y-2 text-[13px] text-zinc-400">{latestRelease?.highlights.map((item: string) => <li key={item} className="flex gap-2"><span className="text-emerald-400">•</span><span>{item}</span></li>)}</ul>
            <button type="button" onClick={() => onNavigate("releases")} className="mt-6 text-sm font-semibold text-emerald-400">{h.allReleases}</button>
          </div>
          <div className="glass rounded-3xl p-7">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{h.fromBlog}</p>
            <div className="mt-4 space-y-3">
              {latestPosts.map((post: any) => (
                <button key={post.slug} type="button" onClick={() => onNavigate("blog", post.slug)} className="block w-full rounded-2xl border border-white/[0.05] bg-black/20 p-4 text-left transition hover:border-emerald-500/30">
                  <div className="flex items-center gap-2 text-[11px] text-zinc-600"><span className="text-emerald-400/80">{post.tag}</span><span>·</span><span className="font-mono">{post.date}</span></div>
                  <div className="mt-1 text-[15px] font-semibold text-zinc-100">{post.title}</div>
                  <p className="mt-1 line-clamp-2 text-[12.5px] text-zinc-500">{post.excerpt}</p>
                </button>
              ))}
            </div>
            <button type="button" onClick={() => onNavigate("blog")} className="mt-6 text-sm font-semibold text-emerald-400">{h.allPosts}</button>
          </div>
        </div>
      </section>

      {/* BOTTOM CTA */}
      <section className="border-t border-white/[0.05]">
        <div className="mx-auto max-w-3xl px-4 py-16 text-center sm:px-6 sm:py-20">
          <h2 className="font-display text-3xl font-semibold text-white">{h.bottomTitle}</h2>
          <p className="mx-auto mt-3 max-w-md text-[14px] text-zinc-500">{h.bottomSub}</p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <PrimaryCTA label={h.ctaChat} />
            <button type="button" onClick={() => onNavigate("about")} className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.03] px-6 py-3.5 text-sm font-semibold text-zinc-200 transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.06]">{h.aboutCompany}</button>
          </div>
          <p className="mt-6 text-[11px] text-zinc-600">{COMPANY.founder}, {COMPANY.founderRole} · {COMPANY.address}</p>
        </div>
      </section>
    </div>
  );
}
