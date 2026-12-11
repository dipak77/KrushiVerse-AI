import { useState, useEffect, useRef } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import type { PageId } from "../data/content";
import { MANDI_TICKER_ITEMS } from "../data/content";
import { cn } from "../lib/cn";
import { useI18n } from "../i18n/context";
import { LangSwitch, MobileLangCards } from "./LangSwitch";
import { BrandLogo } from "./Logo";

const NAV_IDS: PageId[] = ["home", "product", "blog", "releases", "about"];

const NAV_ICONS: Record<PageId, string> = {
  home: "🏠",
  product: "⚡",
  blog: "📰",
  releases: "🚀",
  about: "🏢",
};

export function Nav({ page, onNavigate }: { page: PageId; onNavigate: (id: PageId) => void }) {
  const [open, setOpen] = useState(false);
  const [qrOpen, setQrOpen] = useState(false);
  const [qrCopied, setQrCopied] = useState(false);
  const [mobileQrOpen, setMobileQrOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const qrRef = useRef<HTMLDivElement>(null);
  const { t, lang } = useI18n();
  const isMr = lang === "mr";
  const isHi = lang === "hi";
  const lKey = (lang === "hi" ? "hi" : lang === "en" ? "en" : "mr") as "mr" | "hi" | "en";
  const liveLabel = isHi ? "मंडी भाव (बाजार स्नैपशॉट)" : isMr ? "बाजार भाव (बाजार संदर्भ)" : "Mandi Rates (Market Snapshot)";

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

  // Close menu on escape key or outside click for QR popover
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        setQrOpen(false);
      }
    };
    const onDocDown = (e: MouseEvent) => {
      if (qrOpen && qrRef.current && !qrRef.current.contains(e.target as Node)) {
        setQrOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDocDown);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDocDown);
    };
  }, [qrOpen]);

  return (
    <div className="fixed top-0 inset-x-0 z-50 w-full max-w-[100vw]">
      {/* ═══ 1. LATEST PRICE ROTATING SLIDER (ABOVE HEADER) ═══ */}
      <div className="border-b border-emerald-400/12 bg-[#04170D]/95 backdrop-blur-xl w-full max-w-[100vw] overflow-hidden">
        <div className="mx-auto max-w-[1400px] px-2.5 sm:px-6 lg:px-8">
          <div className="marquee relative overflow-hidden py-1 w-full !border-y-0 !bg-transparent">
            {/* Gradient masks */}
            <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-6 sm:w-16 bg-gradient-to-r from-[#04170D] to-transparent" />
            <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-6 sm:w-16 bg-gradient-to-l from-[#04170D] to-transparent" />

            <div className="marquee-track flex gap-5 sm:gap-10">
              {[...MANDI_TICKER_ITEMS, ...MANDI_TICKER_ITEMS, ...MANDI_TICKER_ITEMS].map((it: any, i: number) => (
                <div key={i} className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
                  <div className="flex items-center gap-1 sm:gap-1.5">
                    <span className="relative flex h-1.5 w-1.5">
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#4ADE80] opacity-75" />
                      <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-[#4ADE80] shadow-[0_0_8px_#4ADE80]" />
                    </span>
                    <span className="font-mono text-[9px] sm:text-[9.5px] font-bold uppercase tracking-wider text-[#4ADE80]">
                      {liveLabel}
                    </span>
                  </div>
                  <span className="font-semibold text-[11px] sm:text-[12px] text-white">
                    {it.crop[lKey]}
                  </span>
                  <span className="font-mono text-[9.5px] sm:text-[10.5px] text-emerald-200/70">
                    ({it.location[lKey]})
                  </span>
                  <span className="font-mono text-[11px] sm:text-[12px] font-bold text-white">
                    {it.price}
                  </span>
                  <span
                    className={`flex items-center gap-0.5 font-mono text-[9.5px] sm:text-[10.5px] font-bold ${
                      it.trend === "up" ? "text-[#4ADE80]" : "text-rose-400"
                    }`}
                  >
                    {it.trend === "up" ? "↑" : "↓"} {it.change}
                  </span>
                  <span className="text-emerald-400/30 text-xs">·</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ═══ 2. MAIN FIXED NAVIGATION BAR ═══ */}
      <header className={cn(
        "transition-all duration-300 w-full max-w-[100vw] pt-[env(safe-area-inset-top)] backdrop-blur-2xl border-b",
        scrolled
          ? "bg-gradient-to-r from-[#051F11]/96 via-[#072B17]/96 to-[#062213]/96 border-emerald-400/20 shadow-[0_14px_36px_-12px_rgba(4,26,14,0.65)]"
          : "bg-gradient-to-r from-[#062113]/90 via-[#08301B]/88 to-[#062213]/90 border-emerald-400/12"
      )}>
        {/* Top Animated Aurora Hairline */}
        <div className="header-aurora-bar pointer-events-none absolute inset-x-0 top-0 h-[1.5px] opacity-80" />

        <div className="mx-auto flex h-[56px] max-w-[1280px] items-center justify-between gap-3 px-3 sm:h-[66px] sm:px-6 lg:px-8">
          {/* Logo with responsive scaling */}
          <button type="button" onClick={() => onNavigate("home")} className="group flex min-w-0 items-center gap-2 sm:gap-3 text-left">
            <BrandLogo size="responsive" variant="dark" />
          </button>

          {/* Desktop Nav — clean open links with glowing lime-emerald active pill */}
          <nav className="hidden items-center gap-1 lg:flex">
            {NAV_IDS.map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => onNavigate(id)}
                className={cn(
                  "relative rounded-full px-3.5 py-1.5 text-[13px] font-semibold transition-all duration-300",
                  page === id
                    ? "bg-gradient-to-r from-[#A3E635] via-[#4ADE80] to-[#22C55E] text-[#041D0F] font-bold shadow-[0_4px_18px_-4px_rgba(74,222,128,0.55)]"
                    : "text-emerald-50/85 hover:text-white hover:bg-white/[0.08]"
                )}
              >
                {labels[id]}
                {id === "product" && (
                  <span
                    className={cn(
                      "ml-1.5 inline-flex rounded-full px-1.5 py-0.5 text-[9px] font-bold tracking-wider",
                      page === id
                        ? "bg-[#041D0F]/15 text-[#041D0F] border border-[#041D0F]/20"
                        : "bg-[#4ADE80]/15 text-[#4ADE80] border border-[#4ADE80]/30"
                    )}
                  >
                    NEW
                  </span>
                )}
              </button>
            ))}
          </nav>

          {/* Actions */}
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {/* Desktop Header QR Code Access Button */}
            <div className="relative" ref={qrRef}>
              <button
                type="button"
                onClick={() => setQrOpen((v) => !v)}
                className={cn(
                  "hidden sm:inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-[12px] font-semibold transition backdrop-blur-md",
                  qrOpen
                    ? "border-[#4ADE80]/50 bg-[#4ADE80]/15 text-[#4ADE80]"
                    : "border-white/15 bg-white/[0.08] text-white hover:bg-white/15"
                )}
                title="Scan QR Code to Chat"
              >
                <svg className="h-3.5 w-3.5 text-[#4ADE80]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                  <rect x="3" y="3" width="7" height="7" rx="1" />
                  <rect x="14" y="3" width="7" height="7" rx="1" />
                  <rect x="3" y="14" width="7" height="7" rx="1" />
                  <path d="M14 14h3v3h-3zM20 14v3h-3M14 20h6" />
                </svg>
                <span>{isMr ? "QR स्कॅन" : isHi ? "QR स्कैन" : "Scan QR"}</span>
              </button>

              {/* QR Floating Modal/Dropdown (Desktop) */}
              {qrOpen && (
                <div className="absolute right-0 top-11 z-50 w-72 rounded-3xl border border-[#DCE2D5] bg-white p-5 shadow-[0_24px_60px_-16px_rgba(15,23,20,0.18)] animate-[fade-in_0.2s_ease]">
                  <div className="flex items-center justify-between">
                    <span className="badge-pill-emerald text-[10px]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#0B6B45] animate-pulse" /> Mobile AI Chat
                    </span>
                    <button
                      onClick={() => setQrOpen(false)}
                      className="h-6 w-6 rounded-full bg-[#F2F5EE] text-xs text-[#415149] hover:text-[#0F1714] flex items-center justify-center"
                    >
                      ✕
                    </button>
                  </div>

                  <div className="mt-3 overflow-hidden rounded-2xl bg-[#FAFBF8] p-3 border border-[#E2E7DC] shadow-inner">
                    <img
                      src="/qr-code.png"
                      alt="AI Krushi Mitra QR Code"
                      className="block aspect-square w-full rounded-lg object-contain"
                    />
                  </div>

                  <p className="mt-3 text-center text-[12px] text-[#415149]">
                    {isMr
                      ? "मोबाईल कॅमेऱ्याने स्कॅन करा आणि चॅट सुरू करा."
                      : isHi
                      ? "मोबाइल कैमरे से स्कैन करें और तुरंत चैट करें।"
                      : "Scan with your phone camera to start instant chat."}
                  </p>

                  <div className="mt-3 pt-3 border-t border-[#E5EAE0] flex items-center justify-between gap-2 text-[11px] font-mono text-[#66756D]">
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(CHAT_URL);
                        setQrCopied(true);
                        setTimeout(() => setQrCopied(false), 1800);
                      }}
                      className="rounded-lg border border-[#DCE2D5] bg-[#FAFBF8] px-2.5 py-1 text-[10.5px] text-[#3E4D45] hover:border-[#0B6B45]/45 hover:text-[#0F1714] transition"
                    >
                      {qrCopied ? "✓ Copied" : "Copy URL"}
                    </button>
                    <a
                      href={CHAT_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg bg-[#0B6B45] px-3 py-1 font-sans text-[11px] font-bold text-white hover:bg-[#085436] transition"
                    >
                      Open ↗
                    </a>
                  </div>
                </div>
              )}
            </div>

            {/* Language Switch */}
            <LangSwitch className="hidden md:inline-flex" variant="dark" />

            {/* Launch App CTA */}
            <a
              href={CHAT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 px-3.5 py-1.5 text-[12px] sm:px-4 sm:py-2 sm:text-[13px] rounded-full shrink-0 bg-gradient-to-r from-[#A3E635] via-[#4ADE80] to-[#22C55E] !text-[#041C0F] font-bold shadow-[0_8px_24px_-6px_rgba(74,222,128,0.45)] hover:brightness-105 transition-all"
              title={isMr ? "मोफत चॅट सुरू करा" : isHi ? "मुफ्त चैट शुरू करें" : "Open Chat"}
            >
              <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              </svg>
              <span className="sm:hidden font-bold">{isMr ? "चॅट" : isHi ? "चैट" : "Chat"}</span>
              <span className="hidden sm:inline font-bold">{isMr ? "चॅट सुरू करा" : isHi ? "चैट शुरू करें" : "Open Chat"}</span>
              <span className="text-[12px] sm:text-[14px] transition-transform group-hover:translate-x-0.5">→</span>
            </a>

            {/* Mobile Hamburger / Close Button */}
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              className={cn(
                "flex h-9 w-9 items-center justify-center rounded-xl border transition-all lg:hidden shrink-0 backdrop-blur-md",
                open
                  ? "border-[#4ADE80]/50 bg-[#4ADE80]/15 text-[#4ADE80]"
                  : "border-white/15 bg-white/[0.08] text-white hover:bg-white/15"
              )}
              aria-label={open ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={open}
            >
              {open ? (
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              ) : (
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              )}
            </button>
          </div>
        </div>

        {/* ═══ 3. MOBILE MENU DROPDOWN ═══ */}
        {open && (
          <div className="border-t border-[#E2E7DC] bg-[#FAFBF8]/98 px-3.5 py-4 backdrop-blur-2xl lg:hidden shadow-[0_20px_50px_rgba(15,23,20,0.14)] max-h-[calc(100dvh-85px)] overflow-y-auto no-scrollbar animate-menu-down">
            <div className="flex flex-col gap-3.5">
              <MobileLangCards />

              {/* ─── 2. NAVIGATION LINKS ─── */}
              <div className="rounded-2xl border border-[#E2E7DC] bg-white p-1.5 flex flex-col gap-1 shadow-sm">
                {NAV_IDS.map((id) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => {
                      onNavigate(id);
                      setOpen(false);
                    }}
                    className={cn(
                      "flex items-center justify-between rounded-xl px-3.5 py-2.5 text-left transition-all",
                      page === id
                        ? "bg-gradient-to-r from-[#E8F4ED] via-[#EFF8F3] to-[#E6F4F1] text-[#0B6B45] font-bold border-l-2 border-[#0B6B45] shadow-sm"
                        : "text-[#3E4D45] hover:bg-[#F5F7F2] hover:text-[#0F1714]"
                    )}
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="text-[15px]">{NAV_ICONS[id]}</span>
                      <span className="text-[13.5px]">{labels[id]}</span>
                    </div>
                    {id === "product" ? (
                      <span className="rounded-full bg-[#0B6B45] px-2 py-0.5 text-[9px] font-bold text-white tracking-wider">
                        NEW
                      </span>
                    ) : page === id ? (
                      <span className="h-1.5 w-1.5 rounded-full bg-[#0B6B45]" />
                    ) : (
                      <span className="text-[#94A39B] text-xs">›</span>
                    )}
                  </button>
                ))}
              </div>

              {/* ─── 3. ACTIONS: CHAT + QR CODE PREVIEW ─── */}
              <div className="flex flex-col gap-2 pt-0.5">
                <a
                  href={CHAT_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-primary-emerald flex items-center justify-center gap-2 py-3 text-center text-[13.5px] font-bold rounded-xl"
                >
                  <span className="text-[15px]">🌿</span>
                  <span>{isMr ? "मोफत AI चॅट सुरू करा" : isHi ? "मुफ्त AI चैट शुरू करें" : "Start Free AI Chat"}</span>
                  <span>→</span>
                </a>

                <button
                  type="button"
                  onClick={() => setMobileQrOpen((v) => !v)}
                  className="flex items-center justify-center gap-2 rounded-xl border border-[#DCE2D5] bg-white py-2 text-[12px] font-semibold text-[#3E4D45] hover:bg-[#F5F7F2] hover:text-[#0F1714] transition"
                >
                  <span>📱</span>
                  <span>{mobileQrOpen ? (isMr ? "QR लपवा" : isHi ? "QR छुपाएं" : "Hide QR") : (isMr ? "चॅट QR कोड दाखवा" : isHi ? "चैट QR कोड दिखाएं" : "Show Chat QR Code")}</span>
                  <span className="text-xs text-[#66756D]">{mobileQrOpen ? "▲" : "▼"}</span>
                </button>

                {mobileQrOpen && (
                  <div className="rounded-2xl border border-[#DCE2D5] bg-white p-4 text-center shadow-sm">
                    <div className="mx-auto w-44 rounded-xl bg-[#FAFBF8] border border-[#E2E7DC] p-2.5 shadow-inner">
                      <img
                        src="/qr-code.png"
                        alt="AI Krushi Mitra QR Code"
                        className="block aspect-square w-full rounded-lg object-contain"
                      />
                    </div>
                    <p className="mt-2.5 text-[11.5px] text-[#415149]">
                      {isMr
                        ? "दुसऱ्या मोबाईलने स्कॅन करा किंवा थेट लिंक उघडा."
                        : isHi
                        ? "दूसरे मोबाइल से स्कैन करें या सीधा लिंक खोलें।"
                        : "Scan with another phone or tap Open below."}
                    </p>
                    <a
                      href={CHAT_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-2 inline-flex items-center gap-1 text-[11.5px] font-mono text-[#0B6B45] font-semibold hover:underline"
                    >
                      chat.aikrushimitra.in ↗
                    </a>
                  </div>
                )}
              </div>

              {/* ─── 4. FOOTER CREDITS IN DRAWER ─── */}
              <div className="flex items-center justify-between px-1.5 pt-2 text-[10.5px] font-mono text-[#66756D] border-t border-[#E5EAE0]">
                <span className="text-[#0B6B45] font-semibold">⚡ 18.12M Pro · Offline Field AI</span>
                <span className="text-[#415149]">DipTech AI Pune</span>
              </div>
            </div>
          </div>
        )}
      </header>
    </div>
  );
}
