import { COMPANY, CHAT_URL } from "../lib/config";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function About() {
  const { t } = useI18n();
  const a = t.aboutPage;

  return (
    <div className="fade-in mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="mx-auto max-w-2xl text-center">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{a.eyebrow}</p>
        <h1 className="mt-2 font-display text-4xl font-semibold text-white sm:text-5xl"><span className="brand-text">{COMPANY.name}</span></h1>
        <p className="mt-4 text-[15px] leading-relaxed text-zinc-400">{a.p1} <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="text-emerald-400 hover:underline">chat.aikrushimitra.in</a>.</p>
      </div>

      <div className="mx-auto mt-12 max-w-5xl grid gap-8 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <div className="glass rounded-[2rem] p-1">
            <div className="rounded-[1.8rem] bg-gradient-to-br from-emerald-500/10 to-lime-500/10 p-8">
              <div className="h-24 w-24 rounded-2xl bg-gradient-to-br from-emerald-400 to-lime-300 flex items-center justify-center text-3xl">🧑‍💻</div>
              <h3 className="mt-4 font-display text-xl font-semibold text-white">{COMPANY.founder}</h3>
              <p className="text-[13px] text-emerald-400">{COMPANY.founderRole} · {COMPANY.city}</p>
              <p className="mt-3 text-[13px] leading-relaxed text-zinc-400">Building KrushiVerse AI for Bharat. Farmer-first, Marathi-first, production-grade. Based in Pune, building for 12k+ farmers.</p>
              <div className="mt-4 flex gap-2">
                <span className="rounded-full bg-white/10 px-2.5 py-1 text-[11px] text-zinc-300">DipTech AI</span>
                <span className="rounded-full bg-[#D6FF3A] px-2.5 py-1 text-[11px] font-bold text-black">18.12M Model</span>
              </div>
            </div>
          </div>

          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            {[
              { k: a.company, v: COMPANY.name },
              { k: a.product, v: COMPANY.product },
              { k: a.platform, v: COMPANY.platform },
              { k: a.location, v: COMPANY.city },
            ].map((row) => (
              <div key={row.k} className="glass rounded-2xl p-4">
                <div className="text-[11px] uppercase tracking-wide text-zinc-600">{row.k}</div>
                <div className="mt-1 text-sm font-semibold text-zinc-100">{row.v}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-7 space-y-6">
          <div className="space-y-4 text-[15px] leading-relaxed text-zinc-400">
            <p>{a.p2}</p>
            <p>{a.p3}</p>
          </div>

          <div className="rounded-3xl border border-white/[0.06] bg-white/[0.02] p-6">
            <h3 className="font-display text-lg font-semibold text-white">Our Values · Bharat-first</h3>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {[
                { icon: "🇮🇳", title: "Marathi-first", body: "Field language, not English demo" },
                { icon: "⚡", title: "Speed respects time", body: "20ms RAG, not 5s wait" },
                { icon: "🛡", title: "Trust over hype", body: "Honest neural vs edge labeling" },
                { icon: "🔐", title: "Privacy", body: "Farmer data stays private, no selling" },
              ].map((v) => (
                <div key={v.title} className="rounded-xl bg-black/30 p-4 border border-white/[0.05]">
                  <div className="text-lg">{v.icon}</div>
                  <div className="mt-1 text-sm font-semibold text-white">{v.title}</div>
                  <div className="text-[12px] text-zinc-500">{v.body}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-3xl glass-lime p-6">
            <h3 className="font-semibold text-white">Timeline</h3>
            <div className="mt-4 space-y-3 border-l border-emerald-500/20 pl-4">
              {[
                { date: "2024 Q1", title: "Started DipTech AI in Pune", desc: "Vision: Agri intelligence for Bharat" },
                { date: "2024 Q3", title: "KrushiVerseAI Mini v1 6M", desc: "First Marathi model" },
                { date: "2025 Q1", title: "Mini v3 18.12M + chat.aikrushimitra.in live", desc: "12k+ farmers, 3.9k RAG" },
                { date: "2025 Q2", title: "Dashboard + Bharat expansion", desc: "Next phase" },
              ].map((item) => (
                <div key={item.date} className="relative">
                  <span className="absolute -left-[1.35rem] top-1 h-2 w-2 rounded-full bg-emerald-400" />
                  <div className="text-[11px] font-mono text-emerald-400">{item.date}</div>
                  <div className="text-[13px] font-semibold text-white">{item.title}</div>
                  <div className="text-[12px] text-zinc-500">{item.desc}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="mx-auto mt-16 max-w-xl text-center">
        <div className="rounded-3xl border border-emerald-500/20 bg-emerald-500/[0.06] p-8">
          <h3 className="font-display text-xl font-semibold text-white">Talk to us</h3>
          <p className="mt-2 text-sm text-zinc-400">We build in public. Feedback from farmers welcome.</p>
          <div className="mt-6 flex flex-col items-center gap-3">
            <PrimaryCTA label={t.home.ctaChat} />
            <a href={`mailto:${COMPANY.email}`} className="text-[13px] text-emerald-400 hover:underline">{COMPANY.email}</a>
          </div>
        </div>
      </div>
    </div>
  );
}
