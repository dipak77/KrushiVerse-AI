import { COMPANY, CHAT_URL, DASHBOARD_URL, SITE_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES, type PageId } from "../data/content";
import { useI18n } from "../i18n/context";
import { BrandLogo } from "./Logo";

export function Footer({ onNavigate }: { onNavigate: (id: PageId) => void }) {
  const { t, tagline } = useI18n();

  return (
    <footer className="relative border-t border-[#E2E7DC] bg-[#F3F6EE] overflow-hidden">
      {/* Subtle Top Line */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#0B6B45]/25 to-transparent" />

      <div className="relative mx-auto max-w-[1280px] px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
        <div className="grid gap-10 lg:grid-cols-12">
          {/* Brand */}
          <div className="lg:col-span-5">
            <BrandLogo size="md" />
            <p className="mt-4 max-w-sm text-[13px] leading-relaxed text-[#415149]">
              {tagline}. {t.footer.builtBy} {COMPANY.name}, {COMPANY.city}. Built for Bharat, Maharashtra first.
            </p>

            {/* Verified Product Badges */}
            <div className="mt-5 flex flex-wrap gap-2">
              <span className="badge-pill-emerald text-[11px]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#0B6B45]" /> Multi-Agent Agri Graph
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#DCE2D5] bg-white px-3 py-1 text-[11px] font-medium text-[#3E4D45]">
                🌐 Marathi • Hindi • English
              </span>
              <span className="badge-pill-lime text-[11px]">
                18.12M Vernacular SLM
              </span>
            </div>

            {/* QR + App */}
            <div className="mt-6 flex items-center gap-4">
              <a
                href={CHAT_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="group relative block overflow-hidden rounded-2xl border border-[#DCE2D5] bg-white p-2 shadow-sm transition-all hover:scale-105 hover:border-[#0B6B45]"
                title="Scan to open Chat Web App"
              >
                <img
                  src="/qr-code.png"
                  alt="AI Krushi Mitra Chat QR"
                  className="h-20 w-20 object-contain block"
                />
                <span className="absolute inset-x-0 bottom-0 bg-[#0B6B45] py-0.5 text-center font-mono text-[9px] font-bold text-white">
                  SCAN
                </span>
              </a>
              <div className="flex flex-col gap-2">
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center rounded-xl bg-[#0B6B45] px-4 py-2 text-[12px] font-bold text-white hover:bg-[#085436] transition shadow-sm">
                  💬 Open chat.aikrushimitra.in
                </a>
                <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center rounded-xl border border-[#DCE2D5] bg-white px-4 py-2 text-[12px] font-medium text-[#3E4D45] hover:border-[#0B6B45]/45 hover:text-[#0F1714] transition">
                  📊 Dashboard · Coming soon
                </a>
                <div className="font-mono text-[11px] text-[#66756D]">{COMPANY.email}</div>
              </div>
            </div>
          </div>

          {/* Links */}
          <div className="lg:col-span-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#66756D]">{t.footer.product}</div>
            <ul className="mt-4 space-y-2.5 text-[13px]">
              <li><button onClick={() => onNavigate("product")} className="text-[#3E4D45] hover:text-[#0B6B45] transition flex items-center gap-2 font-medium"><span>→</span> {t.footer.overview}</button></li>
              <li><button onClick={() => onNavigate("releases")} className="text-[#3E4D45] hover:text-[#0B6B45] transition flex items-center gap-2 font-medium"><span>→</span> {t.footer.releases} <span className="rounded-full bg-[#E8F4ED] px-1.5 py-0.5 text-[9px] font-bold text-[#0B6B45]">{RELEASES.length}</span></button></li>
              <li><button onClick={() => onNavigate("blog")} className="text-[#3E4D45] hover:text-[#0B6B45] transition flex items-center gap-2 font-medium"><span>→</span> {t.footer.blog} <span className="rounded-full bg-[#E5EAE0] px-1.5 py-0.5 text-[9px] font-semibold text-[#3E4D45]">{BLOG_POSTS.length} posts</span></button></li>
              <li><button onClick={() => onNavigate("about")} className="text-[#3E4D45] hover:text-[#0B6B45] transition font-medium">About DipTech AI</button></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#66756D]">{t.footer.surfaces}</div>
            <ul className="mt-4 space-y-3 text-[13px]">
              <li>
                <a href={SITE_URL} className="group flex items-center gap-2 text-[#3E4D45] hover:text-[#0F1714] font-medium">
                  <span className="h-2 w-2 rounded-full bg-[#94A39B] group-hover:bg-[#0F1714]" />
                  <span>aikrushimitra.in</span>
                </a>
                <span className="ml-4 text-[11px] text-[#66756D]">{t.footer.marketing} · This site</span>
              </li>
              <li>
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-2 text-[#0F1714] hover:text-[#0B6B45] font-semibold">
                  <span className="h-2 w-2 rounded-full bg-[#0B6B45] animate-pulse" />
                  <span>chat.aikrushimitra.in</span>
                  <span className="rounded-full bg-[#0B6B45] px-1.5 py-0.5 text-[9px] font-bold text-white">{t.footer.live}</span>
                </a>
                <span className="ml-4 text-[11px] text-[#66756D]">18.12M · Free tier</span>
              </li>
              <li>
                <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-2 text-[#4E5E56] hover:text-[#0F1714]">
                  <span className="h-2 w-2 rounded-full bg-amber-500" />
                  <span>dashboard.aikrushimitra.in</span>
                  <span className="rounded-full bg-amber-500/15 px-1.5 py-0.5 text-[9px] font-bold text-amber-700">{t.footer.soon}</span>
                </a>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#66756D]">Model & Trust</div>
            <div className="mt-4 rounded-2xl border border-[#E2E7DC] bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <div className="text-[12px] font-bold text-[#0F1714]">KrushiVerseAI Mini v3</div>
                <span className="rounded-full bg-[#E8F4ED] px-2 py-0.5 text-[10px] font-mono font-bold text-[#0B6B45]">18.12M</span>
              </div>
              <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
                <div className="rounded-lg bg-[#FAFBF8] border border-[#E5EAE0] p-2"><div className="text-[#66756D]">GQA</div><div className="font-mono font-bold text-[#0F1714]">8Q/4KV</div></div>
                <div className="rounded-lg bg-[#FAFBF8] border border-[#E5EAE0] p-2"><div className="text-[#66756D]">Layers</div><div className="font-mono font-bold text-[#0F1714]">12</div></div>
                <div className="rounded-lg bg-[#FAFBF8] border border-[#E5EAE0] p-2"><div className="text-[#66756D]">Vocab</div><div className="font-mono font-bold text-[#0F1714]">8k SP</div></div>
              </div>
              <div className="mt-3 text-[11px] leading-relaxed text-[#415149]">
                Built in Pune. 3.9k+ RAG records. Open-Meteo live weather. 300+ APMC mandi. Marathi-first.
              </div>
            </div>

            <div className="mt-4 text-[11px] text-[#66756D]">
              <div className="font-semibold uppercase tracking-wider text-[#66756D]">{t.footer.contact}</div>
              <div className="mt-2 space-y-1">
                <div><a href={`mailto:${COMPANY.email}`} className="text-[#0B6B45] font-medium hover:underline">{COMPANY.email}</a></div>
                <div>{COMPANY.city} · Pune, India</div>
                <div className="pt-1"><button onClick={() => onNavigate("about")} className="text-[#3E4D45] hover:text-[#0F1714] font-medium">{t.footer.about} →</button></div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-center justify-between gap-3 border-t border-[#E2E7DC] pt-6 text-[11px] text-[#66756D] sm:flex-row">
          <div>© {new Date().getFullYear()} {COMPANY.name}. {t.footer.legal}</div>
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-[#0B6B45]" /> Built with 18.12M model</span>
            <span>·</span>
            <span>Maharashtra first, Bharat scale</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
