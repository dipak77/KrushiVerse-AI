import { COMPANY, CHAT_URL, DASHBOARD_URL, SITE_URL } from "../lib/config";
import type { PageId } from "../data/content";
import { useI18n } from "../i18n/context";

export function Footer({ onNavigate }: { onNavigate: (id: PageId) => void }) {
  const { t, tagline } = useI18n();

  return (
    <footer className="border-t border-white/[0.06] bg-black/30">
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-4">
        <div className="md:col-span-1">
          <div className="flex items-center gap-2">
            <span className="text-xl">🌿</span>
            <span className="brand-text text-sm font-bold">{COMPANY.product}</span>
          </div>
          <p className="mt-3 text-[13px] leading-relaxed text-zinc-500">
            {tagline}. {t.footer.builtBy} {COMPANY.name}, {COMPANY.city}.
          </p>
        </div>

        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-600">
            {t.footer.product}
          </div>
          <ul className="mt-3 space-y-2 text-[13px] text-zinc-400">
            <li>
              <button type="button" className="hover:text-emerald-300" onClick={() => onNavigate("product")}>
                {t.footer.overview}
              </button>
            </li>
            <li>
              <button type="button" className="hover:text-emerald-300" onClick={() => onNavigate("releases")}>
                {t.footer.releases}
              </button>
            </li>
            <li>
              <button type="button" className="hover:text-emerald-300" onClick={() => onNavigate("blog")}>
                {t.footer.blog}
              </button>
            </li>
          </ul>
        </div>

        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-600">
            {t.footer.surfaces}
          </div>
          <ul className="mt-3 space-y-2 text-[13px] text-zinc-400">
            <li>
              <a className="hover:text-emerald-300" href={SITE_URL}>
                aikrushimitra.in
              </a>
              <span className="ml-2 text-[11px] text-zinc-600">{t.footer.marketing}</span>
            </li>
            <li>
              <a className="hover:text-emerald-300" href={CHAT_URL}>
                chat.aikrushimitra.in
              </a>
              <span className="ml-2 text-[11px] text-emerald-500/80">{t.footer.live}</span>
            </li>
            <li>
              <a className="hover:text-emerald-300" href={DASHBOARD_URL}>
                dashboard.aikrushimitra.in
              </a>
              <span className="ml-2 text-[11px] text-zinc-600">{t.footer.soon}</span>
            </li>
          </ul>
        </div>

        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-600">
            {t.footer.contact}
          </div>
          <ul className="mt-3 space-y-2 text-[13px] text-zinc-400">
            <li>
              <a className="hover:text-emerald-300" href={`mailto:${COMPANY.email}`}>
                {COMPANY.email}
              </a>
            </li>
            <li>{COMPANY.city}</li>
            <li>
              <button type="button" className="hover:text-emerald-300" onClick={() => onNavigate("about")}>
                {t.footer.about}
              </button>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t border-white/[0.05] py-4 text-center text-[11px] text-zinc-600">
        © {new Date().getFullYear()} {COMPANY.name}. {t.footer.legal}
      </div>
    </footer>
  );
}
