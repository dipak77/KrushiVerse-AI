import { useState } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import type { PageId } from "../data/content";
import { cn } from "../lib/cn";
import { useI18n } from "../i18n/context";
import { LangSwitch } from "./LangSwitch";

const NAV_IDS: PageId[] = ["home", "product", "blog", "releases", "about"];

export function Nav({
  page,
  onNavigate,
}: {
  page: PageId;
  onNavigate: (id: PageId) => void;
}) {
  const [open, setOpen] = useState(false);
  const { t } = useI18n();
  const labels: Record<PageId, string> = {
    home: t.nav.home,
    product: t.nav.product,
    blog: t.nav.blog,
    releases: t.nav.releases,
    about: t.nav.about,
  };

  return (
    <header className="sticky top-0 z-50 border-b border-white/[0.06] bg-[#040805]/80 backdrop-blur-2xl">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-2 px-3 sm:h-16 sm:gap-3 sm:px-6">
        <button
          type="button"
          onClick={() => onNavigate("home")}
          className="flex min-w-0 items-center gap-2 sm:gap-2.5"
        >
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/12 text-base shadow-glow">
            🌿
          </span>
          <span className="min-w-0 text-left">
            <span className="brand-text block truncate text-[12px] font-bold sm:text-sm">
              {COMPANY.product}
            </span>
            <span className="hidden font-mono text-[10px] text-zinc-600 sm:block">
              {COMPANY.name} · {t.nav.productLabel}
            </span>
          </span>
        </button>

        <nav className="hidden items-center gap-0.5 lg:flex">
          {NAV_IDS.map((id) => (
            <button
              key={id}
              type="button"
              onClick={() => onNavigate(id)}
              className={cn(
                "rounded-lg px-2.5 py-2 text-[12.5px] font-medium transition xl:px-3 xl:text-[13px]",
                page === id
                  ? "bg-white/[0.06] text-white"
                  : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100"
              )}
            >
              {labels[id]}
            </button>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          <LangSwitch />
          {page === "home" && (
            <a
              href="#mission"
              className="hidden rounded-full border border-white/[0.08] px-3 py-1.5 text-[12px] font-medium text-zinc-400 transition hover:border-emerald-500/30 hover:text-emerald-300 xl:inline-flex"
            >
              {t.nav.mission}
            </a>
          )}
          <a
            href={CHAT_URL}
            className="hidden rounded-full bg-emerald-500 px-3.5 py-2 text-[12px] font-bold text-black shadow-[0_0_28px_-8px_rgba(0,201,80,0.7)] transition hover:bg-emerald-400 sm:inline-flex sm:px-4 sm:text-[13px]"
          >
            {t.nav.tryChat}
          </a>
          <button
            type="button"
            className="rounded-xl p-2.5 text-zinc-400 hover:bg-white/5 lg:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label="Menu"
          >
            {open ? "✕" : "☰"}
          </button>
        </div>
      </div>

      {open && (
        <div className="border-t border-white/[0.06] bg-[#060c08] px-4 py-3 lg:hidden">
          <div className="mb-3 flex justify-center">
            <LangSwitch />
          </div>
          <div className="flex flex-col gap-1">
            {NAV_IDS.map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => {
                  onNavigate(id);
                  setOpen(false);
                }}
                className={cn(
                  "rounded-xl px-3 py-3 text-left text-sm font-medium",
                  page === id ? "bg-emerald-500/12 text-emerald-100" : "text-zinc-300"
                )}
              >
                {labels[id]}
              </button>
            ))}
            <a
              href={CHAT_URL}
              className="mt-2 rounded-xl bg-emerald-500 py-3 text-center text-sm font-bold text-black"
            >
              {t.nav.tryChatLong}
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
