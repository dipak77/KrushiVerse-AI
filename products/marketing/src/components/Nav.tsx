import { useState, useEffect } from "react";
import { CHAT_URL } from "../lib/config";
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
      "sticky top-0 z-50 transition-all duration-200",
      scrolled 
        ? "border-b border-white/[0.08] bg-black/85 backdrop-blur-xl" 
        : "border-b border-white/[0.04] bg-black/50 backdrop-blur-md"
    )}>
      <div className="mx-auto flex h-[58px] max-w-5xl items-center justify-between gap-3 px-4 sm:px-6">
        {/* Logo */}
        <button type="button" onClick={() => onNavigate("home")} className="group flex min-w-0 items-center">
          <BrandLogo size="md" />
        </button>

        {/* Desktop Navigation Links */}
        <nav className="hidden items-center gap-1 lg:flex">
          {NAV_IDS.map((id) => (
            <button
              key={id}
              type="button"
              onClick={() => onNavigate(id)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-xs font-medium transition",
                page === id
                  ? "bg-white/[0.08] text-white"
                  : "text-zinc-400 hover:text-white hover:bg-white/[0.04]"
              )}
            >
              {labels[id]}
            </button>
          ))}
        </nav>

        {/* Actions */}
        <div className="flex shrink-0 items-center gap-2.5">
          <LangSwitch className="hidden sm:inline-flex" />
          
          <a
            href={CHAT_URL}
            className="btn-solid-white hidden sm:inline-flex py-1.5 px-4 text-xs"
          >
            {t.nav.tryChat}
          </a>

          {/* Mobile Menu Button */}
          <button
            type="button"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/[0.08] bg-zinc-900/60 text-zinc-400 lg:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label="Menu"
          >
            <span className="text-sm">{open ? "✕" : "☰"}</span>
          </button>
        </div>
      </div>

      {/* Mobile Menu Panel */}
      {open && (
        <div className="border-t border-white/[0.08] bg-zinc-950 px-4 py-4 lg:hidden">
          <div className="mb-3 flex justify-center"><LangSwitch /></div>
          <div className="grid gap-1">
            {NAV_IDS.map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => { onNavigate(id); setOpen(false); }}
                className={cn(
                  "flex items-center justify-between rounded-lg px-3 py-2.5 text-left text-xs font-medium transition",
                  page === id ? "bg-white/[0.1] text-white" : "text-zinc-400 hover:text-white hover:bg-zinc-900"
                )}
              >
                <span>{labels[id]}</span>
                <span className="text-zinc-600">→</span>
              </button>
            ))}
            <a
              href={CHAT_URL}
              className="btn-solid-white mt-3 text-center py-2.5 text-xs"
            >
              {t.nav.tryChatLong}
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
