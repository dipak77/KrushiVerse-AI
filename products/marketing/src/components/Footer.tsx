import { COMPANY, CHAT_URL, DASHBOARD_URL, SITE_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES, type PageId } from "../data/content";
import { useI18n } from "../i18n/context";
import { BrandLogo } from "./Logo";

export function Footer({ onNavigate }: { onNavigate: (id: PageId) => void }) {
  const { t, tagline } = useI18n();

  return (
    <footer className="relative border-t border-white/[0.06] bg-[#030504] overflow-hidden">
      {/* Glow */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-emerald-500/30 to-transparent" />
      <div className="pointer-events-none absolute -top-24 left-1/2 h-48 w-[800px] -translate-x-1/2 rounded-full bg-emerald-500/10 blur-[80px]" />

      <div className="relative mx-auto max-w-[1280px] px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
        <div className="grid gap-10 lg:grid-cols-12">
          {/* Brand */}
          <div className="lg:col-span-5">
            <BrandLogo size="md" />
            <p className="mt-4 max-w-sm text-[13px] leading-relaxed text-zinc-500">
              {tagline}. {t.footer.builtBy} {COMPANY.name}, {COMPANY.city}. Built for Bharat, Maharashtra first.
            </p>

            {/* Verified Product Badges */}
            <div className="mt-5 flex flex-wrap gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-[11px] font-medium text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> Multi-Agent Agri Graph
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] text-zinc-300">
                🌐 Marathi • Hindi • English
              </span>
              <span className="inline-flex rounded-full bg-[#D6EE8B] px-3 py-1 text-[11px] font-bold text-[#14271C]">
                18.12M Vernacular SLM
              </span>
            </div>

            {/* QR + App */}
            <div className="mt-6 flex items-center gap-4">
              <a
                href={CHAT_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="group relative block overflow-hidden rounded-2xl border border-emerald-500/30 bg-white p-2 shadow-[0_0_25px_rgba(0,201,80,0.15)] transition-all hover:scale-105 hover:border-emerald-400 hover:shadow-[0_0_35px_rgba(0,201,80,0.3)]"
                title="Scan to open Chat Web App"
              >
                <img
                  src="/qr-code.png"
                  alt="AI Krushi Mitra Chat QR"
                  className="h-20 w-20 object-contain block"
                />
                <span className="absolute inset-x-0 bottom-0 bg-black/75 py-0.5 text-center font-mono text-[9px] font-bold text-emerald-300">
                  SCAN
                </span>
              </a>
              <div className="flex flex-col gap-2">
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2 text-[12px] font-bold text-black hover:bg-[#D6FF3A] transition shadow-sm">
                  💬 Open chat.aikrushimitra.in
                </a>
                <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2 text-[12px] font-medium text-zinc-300 hover:bg-white/[0.08] transition">
                  📊 Dashboard · Coming soon
                </a>
                <div className="font-mono text-[11px] text-zinc-500">{COMPANY.email}</div>
              </div>
            </div>
          </div>


          {/* Links */}
          <div className="lg:col-span-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">{t.footer.product}</div>
            <ul className="mt-4 space-y-2.5 text-[13px]">
              <li><button onClick={() => onNavigate("product")} className="text-zinc-400 hover:text-white transition flex items-center gap-2"><span>→</span> {t.footer.overview}</button></li>
              <li><button onClick={() => onNavigate("releases")} className="text-zinc-400 hover:text-white transition flex items-center gap-2"><span>→</span> {t.footer.releases} <span className="rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[9px] text-emerald-300">{RELEASES.length}</span></button></li>
              <li><button onClick={() => onNavigate("blog")} className="text-zinc-400 hover:text-white transition flex items-center gap-2"><span>→</span> {t.footer.blog} <span className="rounded-full bg-white/10 px-1.5 py-0.5 text-[9px]">{BLOG_POSTS.length} posts</span></button></li>
              <li><button onClick={() => onNavigate("about")} className="text-zinc-400 hover:text-white transition">About DipTech AI</button></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">{t.footer.surfaces}</div>
            <ul className="mt-4 space-y-3 text-[13px]">
              <li>
                <a href={SITE_URL} className="group flex items-center gap-2 text-zinc-400 hover:text-white">
                  <span className="h-2 w-2 rounded-full bg-zinc-600 group-hover:bg-white" />
                  <span>aikrushimitra.in</span>
                </a>
                <span className="ml-4 text-[11px] text-zinc-600">{t.footer.marketing} · This site</span>
              </li>
              <li>
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-2 text-white hover:text-emerald-300">
                  <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_rgba(0,201,80,0.6)]" />
                  <span>chat.aikrushimitra.in</span>
                  <span className="rounded-full bg-[#D6FF3A] px-1.5 py-0.5 text-[9px] font-bold text-black">{t.footer.live}</span>
                </a>
                <span className="ml-4 text-[11px] text-zinc-500">18.12M · Free tier</span>
              </li>
              <li>
                <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-2 text-zinc-500 hover:text-zinc-300">
                  <span className="h-2 w-2 rounded-full bg-amber-500/50" />
                  <span>dashboard.aikrushimitra.in</span>
                  <span className="rounded-full bg-amber-500/20 px-1.5 py-0.5 text-[9px] text-amber-300">{t.footer.soon}</span>
                </a>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Model & Trust</div>
            <div className="mt-4 rounded-2xl border border-white/[0.06] bg-white/[0.02] p-4">
              <div className="flex items-center justify-between">
                <div className="text-[12px] font-semibold text-white">KrushiVerseAI Mini v3</div>
                <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-mono text-zinc-400">18.12M</span>
              </div>
              <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
                <div className="rounded-lg bg-black/30 p-2"><div className="text-zinc-500">GQA</div><div className="font-mono font-semibold text-white">8Q/4KV</div></div>
                <div className="rounded-lg bg-black/30 p-2"><div className="text-zinc-500">Layers</div><div className="font-mono font-semibold text-white">12</div></div>
                <div className="rounded-lg bg-black/30 p-2"><div className="text-zinc-500">Vocab</div><div className="font-mono font-semibold text-white">8k SP</div></div>
              </div>
              <div className="mt-3 text-[11px] leading-relaxed text-zinc-500">
                Built in Pune. 3.9k+ RAG records. Open-Meteo live weather. 300+ APMC mandi. Marathi-first.
              </div>
            </div>

            <div className="mt-4 text-[11px] text-zinc-600">
              <div className="font-semibold uppercase tracking-wider text-zinc-500">{t.footer.contact}</div>
              <div className="mt-2 space-y-1">
                <div><a href={`mailto:${COMPANY.email}`} className="text-zinc-300 hover:text-emerald-300">{COMPANY.email}</a></div>
                <div>{COMPANY.city} · Pune, India</div>
                <div className="pt-1"><button onClick={() => onNavigate("about")} className="text-zinc-400 hover:text-white">{t.footer.about} →</button></div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-center justify-between gap-3 border-t border-white/[0.05] pt-6 text-[11px] text-zinc-600 sm:flex-row">
          <div>© {new Date().getFullYear()} {COMPANY.name}. {t.footer.legal}</div>
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5"><span className="h-1 w-1 rounded-full bg-emerald-400" /> Built with 18.12M model</span>
            <span>·</span>
            <span>Maharashtra first, Bharat scale</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
