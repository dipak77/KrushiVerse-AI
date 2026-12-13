import { COMPANY, CHAT_URL, DASHBOARD_URL, SITE_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES, type PageId } from "../data/content";
import { useI18n } from "../i18n/context";
import { BrandLogo } from "./Logo";

export function Footer({ onNavigate }: { onNavigate: (id: PageId) => void }) {
  const { t, tagline } = useI18n();

  return (
    <footer className="relative border-t border-emerald-500/20 bg-gradient-to-b from-[#062213] to-[#04150B] text-white overflow-hidden">
      {/* Subtle Top Line */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#4ADE80]/35 to-transparent" />

      <div className="relative mx-auto max-w-[1280px] px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
        <div className="grid gap-10 lg:grid-cols-12">
          {/* Brand */}
          <div className="lg:col-span-5">
            <BrandLogo size="md" variant="dark" />
            <p className="mt-4 max-w-sm text-[13px] leading-relaxed text-emerald-100/80">
              {tagline}. {t.footer.builtBy} {COMPANY.name}, {COMPANY.city}. Built for Bharat, Maharashtra first.
            </p>

            {/* Verified Product Badges */}
            <div className="mt-5 flex flex-wrap gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-white/[0.07] px-3 py-1 text-[11px] font-medium text-emerald-100 backdrop-blur-sm">
                <span className="h-1.5 w-1.5 rounded-full bg-[#4ADE80]" /> Multi-Agent Agri Graph
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.07] px-3 py-1 text-[11px] font-medium text-emerald-100/90 backdrop-blur-sm">
                🌐 Marathi • Hindi • English
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#84CC16]/35 bg-[#84CC16]/15 px-3 py-1 text-[11px] font-semibold text-[#D9F99D] backdrop-blur-sm">
                18.12M Vernacular SLM
              </span>
            </div>

            {/* QR + App */}
            <div className="mt-6 flex items-center gap-4">
              <a
                href={CHAT_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="group relative block overflow-hidden rounded-2xl border border-emerald-400/25 bg-[#072616]/85 p-2 shadow-lg transition-all hover:scale-105 hover:border-[#4ADE80]/60 backdrop-blur-md"
                title="Scan to open Chat Web App"
              >
                <div className="overflow-hidden rounded-xl bg-white p-1">
                  <img
                    src="/qr-code.png"
                    alt="AI Krushi Mitra Chat QR"
                    className="h-20 w-20 object-contain block"
                  />
                </div>
                <span className="mt-1 block rounded-lg bg-gradient-to-r from-[#84CC16] to-[#22C55E] py-0.5 text-center font-mono text-[9px] font-bold text-[#041D0F]">
                  SCAN
                </span>
              </a>
              <div className="flex flex-col gap-2">
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center rounded-xl bg-gradient-to-r from-[#A3E635] via-[#4ADE80] to-[#10B981] px-4 py-2 text-[12px] font-bold text-[#041C0F] hover:brightness-105 transition shadow-[0_8px_20px_-6px_rgba(74,222,128,0.4)]">
                  💬 Open chat.aikrushimitra.in
                </a>
                <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center rounded-xl border border-white/15 bg-white/[0.08] px-4 py-2 text-[12px] font-medium text-emerald-100/90 hover:bg-white/15 hover:text-white transition backdrop-blur-md">
                  📊 Dashboard · Coming soon
                </a>
                <div className="font-mono text-[11px] text-emerald-200/70">{COMPANY.email}</div>
              </div>
            </div>
          </div>

          {/* Links */}
          <div className="lg:col-span-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300/70">{t.footer.product}</div>
            <ul className="mt-4 space-y-2.5 text-[13px]">
              <li><button onClick={() => onNavigate("product")} className="text-emerald-100/80 hover:text-[#4ADE80] transition flex items-center gap-2 font-medium"><span>→</span> {t.footer.overview}</button></li>
              <li><button onClick={() => onNavigate("research")} className="text-emerald-100/80 hover:text-[#4ADE80] transition flex items-center gap-2 font-medium"><span>→</span> Research &amp; Docs</button></li>
              <li><button onClick={() => onNavigate("releases")} className="text-emerald-100/80 hover:text-[#4ADE80] transition flex items-center gap-2 font-medium"><span>→</span> {t.footer.releases} <span className="rounded-full bg-[#4ADE80]/15 border border-[#4ADE80]/30 px-1.5 py-0.5 text-[9px] font-bold text-[#4ADE80]">{RELEASES.length}</span></button></li>
              <li><button onClick={() => onNavigate("blog")} className="text-emerald-100/80 hover:text-[#4ADE80] transition flex items-center gap-2 font-medium"><span>→</span> {t.footer.blog} <span className="rounded-full bg-white/10 px-1.5 py-0.5 text-[9px] font-semibold text-emerald-100">{BLOG_POSTS.length} posts</span></button></li>
              <li><button onClick={() => onNavigate("about")} className="text-emerald-100/80 hover:text-[#4ADE80] transition font-medium">About DipTech AI</button></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300/70">{t.footer.surfaces}</div>
            <ul className="mt-4 space-y-3 text-[13px]">
              <li>
                <a href={SITE_URL} className="group flex items-center gap-2 text-emerald-100/80 hover:text-white font-medium">
                  <span className="h-2 w-2 rounded-full bg-emerald-400/50 group-hover:bg-white" />
                  <span>aikrushimitra.in</span>
                </a>
                <span className="ml-4 text-[11px] text-emerald-200/65">{t.footer.marketing} · This site</span>
              </li>
              <li>
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-2 text-white hover:text-[#4ADE80] font-semibold">
                  <span className="h-2 w-2 rounded-full bg-[#4ADE80] animate-pulse" />
                  <span>chat.aikrushimitra.in</span>
                  <span className="rounded-full bg-[#4ADE80] px-1.5 py-0.5 text-[9px] font-bold text-[#041D0F]">{t.footer.live}</span>
                </a>
                <span className="ml-4 text-[11px] text-emerald-200/65">18.12M · Free tier</span>
              </li>
              <li>
                <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-2 text-emerald-100/75 hover:text-white">
                  <span className="h-2 w-2 rounded-full bg-amber-400" />
                  <span>dashboard.aikrushimitra.in</span>
                  <span className="rounded-full bg-amber-400/15 border border-amber-400/30 px-1.5 py-0.5 text-[9px] font-bold text-amber-300">{t.footer.soon}</span>
                </a>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300/70">Model & Trust</div>
            <div className="mt-4 rounded-2xl border border-emerald-400/20 bg-[#072616]/80 p-4 shadow-lg backdrop-blur-md">
              <div className="flex items-center justify-between">
                <div className="text-[12px] font-bold text-white">KrushiVerseAI Mini v3</div>
                <span className="rounded-full bg-[#4ADE80]/15 border border-[#4ADE80]/30 px-2 py-0.5 text-[10px] font-mono font-bold text-[#4ADE80]">18.12M</span>
              </div>
              <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
                <div className="rounded-lg bg-white/[0.06] border border-white/10 p-2"><div className="text-emerald-200/70">GQA</div><div className="font-mono font-bold text-white">8Q/4KV</div></div>
                <div className="rounded-lg bg-white/[0.06] border border-white/10 p-2"><div className="text-emerald-200/70">Layers</div><div className="font-mono font-bold text-white">12</div></div>
                <div className="rounded-lg bg-white/[0.06] border border-white/10 p-2"><div className="text-emerald-200/70">Vocab</div><div className="font-mono font-bold text-white">8k SP</div></div>
              </div>
              <div className="mt-3 text-[11px] leading-relaxed text-emerald-100/80">
                Built in Pune. 3.9k+ RAG records. Open-Meteo live weather. 300+ APMC mandi. Marathi-first.
              </div>
            </div>

            <div className="mt-4 text-[11px] text-emerald-200/70">
              <div className="font-semibold uppercase tracking-wider text-emerald-300/70">{t.footer.contact}</div>
              <div className="mt-2 space-y-1">
                <div><a href={`mailto:${COMPANY.email}`} className="text-[#4ADE80] font-medium hover:underline">{COMPANY.email}</a></div>
                <div>{COMPANY.city} · Pune, India</div>
                <div className="pt-1"><button onClick={() => onNavigate("about")} className="text-emerald-100/80 hover:text-white font-medium">{t.footer.about} →</button></div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-center justify-between gap-3 border-t border-emerald-500/20 pt-6 text-[11px] text-emerald-200/70 sm:flex-row">
          <div>© {new Date().getFullYear()} {COMPANY.name}. {t.footer.legal}</div>
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-[#4ADE80]" /> Built with 18.12M model</span>
            <span>·</span>
            <span>Maharashtra first, Bharat scale</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
