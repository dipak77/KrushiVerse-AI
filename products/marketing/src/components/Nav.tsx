import { useState, useEffect } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import type { PageId } from "../data/content";
import { cn } from "../lib/cn";
import { useI18n } from "../i18n/context";
import { LangSwitch } from "./LangSwitch";
import { BrandLogo } from "./Logo";

const NAV_IDS: PageId[] = ["home", "product", "blog", "releases", "about"];

export function Nav({ page, onNavigate }: { page: PageId; onNavigate: (id: PageId) => void }) {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { t } = useI18n();
  const labels: Record<PageId, string> = {
    home: t.nav.home,
    product: t.nav.product,
    blog: t.nav.blog,
    releases: t.nav.releases,
    about: t.nav.about,
  };

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header className={cn(
      "sticky top-0 z-50 transition-all duration-300",
      scrolled 
        ? "border-b border-white/[0.08] bg-[#040805]/92 backdrop-blur-2xl shadow-[0_8px_32px_rgba(0,0,0,0.6)]" 
        : "border-b border-white/[0.04] bg-[#040805]/75 backdrop-blur-xl"
    )}>
      {/* Top Glow Line */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#D6FF3A]/60 via-emerald-500/50 to-transparent" />
      
      <div className="mx-auto flex h-[62px] max-w-[1280px] items-center justify-between gap-3 px-4 sm:h-[72px] sm:px-6 lg:px-8">
        {/* Logo */}
        <button type="button" onClick={() => onNavigate("home")} className="group flex min-w-0 items-center gap-3">
          <BrandLogo size="md" />
        </button>

        {/* Desktop Nav */}
        <nav className="hidden items-center gap-1 rounded-full border border-white/[0.06] bg-white/[0.03] p-1 backdrop-blur-xl lg:flex">
          {NAV_IDS.map((id) => (
            <button
              key={id}
              type="button"
              onClick={() => onNavigate(id)}
              className={cn(
                "relative rounded-full px-4 py-1.5 text-[13px] font-medium transition-all",
                page === id
                  ? "bg-white text-black shadow-[0_0_20px_rgba(255,255,255,0.15)]"
                  : "text-zinc-400 hover:text-white hover:bg-white/[0.06]"
              )}
            >
              {labels[id]}
              {id === "product" && <span className="ml-1.5 inline-flex rounded-full bg-[#D6FF3A] px-1.5 py-0.5 text-[9px] font-bold text-black">NEW</span>}
            </button>
          ))}
        </nav>

        {/* Actions */}
        <div className="flex shrink-0 items-center gap-2">
          <LangSwitch className="hidden sm:inline-flex" />
          {page === "home" && (
            <a href="#mission" className="hidden items-center gap-1.5 rounded-full border border-white/[0.06] bg-white/[0.02] px-3 py-2 text-[12px] font-medium text-zinc-400 transition hover:border-emerald-500/30 hover:text-emerald-300 xl:inline-flex">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              {t.nav.mission}
            </a>
          )}
          <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="group relative hidden items-center gap-2 overflow-hidden rounded-full bg-[#D6FF3A] px-5 py-2.5 text-[13px] font-bold text-black shadow-[0_0_30px_rgba(214,255,58,0.25)] transition hover:shadow-[0_0_40px_rgba(214,255,58,0.4)] hover:scale-[1.02] sm:inline-flex">
            <span className="absolute inset-0 bg-gradient-to-r from-transparent via-white/20 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
            <span className="relative">{t.nav.tryChat}</span>
            <span className="relative transition-transform group-hover:translate-x-0.5">→</span>
          </a>
          <button type="button" className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.03] text-zinc-400 backdrop-blur hover:bg-white/[0.06] hover:text-white lg:hidden" onClick={() => setOpen((v) => !v)} aria-label="Menu">
            <span className="text-[16px]">{open ? "✕" : "☰"}</span>
          </button>
        </div>
      </div>

      {/* Mobile Menu */}
      {open && (
        <div className="animate-[fade-in_0.25s_ease] border-t border-white/[0.06] bg-[#060c08]/95 backdrop-blur-2xl px-4 py-5 lg:hidden">
          <div className="mb-4 flex justify-center"><LangSwitch /></div>
          <div className="grid gap-1.5">
            {NAV_IDS.map((id) => (
              <button key={id} type="button" onClick={() => { onNavigate(id); setOpen(false); }} className={cn("flex items-center justify-between rounded-2xl px-4 py-3.5 text-left text-[14px] font-medium transition", page === id ? "bg-[#D6FF3A] text-black" : "bg-white/[0.04] text-zinc-300 hover:bg-white/[0.08] hover:text-white")}>
                <span>{labels[id]}</span>
                <span className="text-[12px] opacity-60">→</span>
              </button>
            ))}
            <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="mt-3 flex items-center justify-center gap-2 rounded-2xl bg-[#D6FF3A] py-4 text-[15px] font-bold text-black shadow-[0_0_30px_rgba(214,255,58,0.3)]">
              {t.nav.tryChatLong} <span>→</span>
            </a>
            <div className="mt-4 flex items-center justify-center gap-2 text-[11px] text-zinc-600">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" /> KrushiVerseAI Mini v3 · 18.12M · Live
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
