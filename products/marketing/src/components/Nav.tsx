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
      <div className="border-b border-white/[0.06] bg-[#020504]/95 backdrop-blur-xl w-full max-w-[100vw] overflow-hidden">
        <div className="mx-auto max-w-[1400px] px-2.5 sm:px-6 lg:px-8">
          <div className="marquee relative overflow-hidden py-1 sm:py-1.5 w-full">
            {/* Gradient masks */}
            <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-6 sm:w-16 bg-gradient-to-r from-[#020504] to-transparent" />
            <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-6 sm:w-16 bg-gradient-to-l from-[#020504] to-transparent" />

            <div className="marquee-track flex gap-5 sm:gap-10">
              {[...MANDI_TICKER_ITEMS, ...MANDI_TICKER_ITEMS, ...MANDI_TICKER_ITEMS].map((it: any, i: number) => (
                <div key={i} className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
                  <div className="flex items-center gap-1 sm:gap-1.5">
                    <span className="relative flex h-1.5 w-1.5">
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                      <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
                    </span>
                    <span className="font-mono text-[9px] sm:text-[9.5px] font-bold uppercase tracking-wider text-emerald-400">
                      {liveLabel}
                    </span>
                  </div>
                  <span className="font-medium text-[11px] sm:text-[12px] text-white">
                    {it.crop[lKey]}
                  </span>
                  <span className="font-mono text-[9.5px] sm:text-[10.5px] text-zinc-400">
                    ({it.location[lKey]})
                  </span>
                  <span className="font-mono text-[11px] sm:text-[12px] font-semibold text-zinc-100">
                    {it.price}
                  </span>
                  <span
                    className={`flex items-center gap-0.5 font-mono text-[9.5px] sm:text-[10.5px] font-bold ${
                      it.trend === "up" ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {it.trend === "up" ? "↑" : "↓"} {it.change}
                  </span>
                  <span className="text-zinc-700 text-xs">·</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ═══ 2. MAIN FIXED NAVIGATION BAR ═══ */}
      <header className={cn(
        "transition-all duration-300 w-full max-w-[100vw] pt-[env(safe-area-inset-top)]",
        scrolled 
          ? "border-b border-white/[0.08] bg-[#040805]/95 backdrop-blur-2xl shadow-[0_8px_32px_rgba(0,0,0,0.6)]" 
          : "border-b border-white/[0.04] bg-[#040805]/85 backdrop-blur-xl"
      )}>
        {/* Top Glow Line */}
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#D6FF3A]/60 via-emerald-500/50 to-transparent" />
        
        <div className="mx-auto flex h-[54px] max-w-[1280px] items-center justify-between gap-2 px-3 sm:h-[64px] sm:px-6 lg:px-8">
          {/* Logo with responsive scaling */}
          <button type="button" onClick={() => onNavigate("home")} className="group flex min-w-0 items-center gap-2 sm:gap-3 text-left">
            <BrandLogo size="responsive" />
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
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {/* Desktop Header QR Code Access Button */}
            <div className="relative" ref={qrRef}>
              <button
                type="button"
                onClick={() => setQrOpen((v) => !v)}
                className={cn(
                  "hidden sm:inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-[12px] font-bold transition backdrop-blur-md",
                  qrOpen
                    ? "border-[#D6FF3A] bg-[#D6FF3A]/15 text-[#D6FF3A] shadow-[0_0_20px_rgba(214,255,58,0.25)]"
                    : "border-white/[0.08] bg-white/[0.03] text-zinc-300 hover:border-emerald-500/40 hover:text-white hover:bg-white/[0.06]"
                )}
                title="Scan QR Code to Chat"
              >
                <span className="text-[14px]">📱</span>
                <span>{isMr ? "QR स्कॅन" : isHi ? "QR स्कैन" : "Scan QR"}</span>
              </button>

              {/* QR Floating Modal/Dropdown (Desktop) */}
              {qrOpen && (
                <div className="absolute right-0 top-11 z-50 w-72 rounded-3xl border border-emerald-500/30 bg-[#061008]/95 p-5 shadow-[0_20px_60px_rgba(0,0,0,0.9),0_0_40px_rgba(0,201,80,0.15)] backdrop-blur-2xl animate-[fade-in_0.2s_ease]">
                  <div className="flex items-center justify-between">
                    <span className="badge-pill-emerald text-[10px]">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" /> Mobile AI Chat
                    </span>
                    <button
                      onClick={() => setQrOpen(false)}
                      className="h-6 w-6 rounded-full bg-white/[0.06] text-xs text-zinc-400 hover:text-white flex items-center justify-center"
                    >
                      ✕
                    </button>
                  </div>

                  <div className="mt-3 overflow-hidden rounded-2xl bg-white p-3 border border-emerald-500/20 shadow-inner">
                    <img
                      src="/qr-code.png"
                      alt="AI Krushi Mitra QR Code"
                      className="block aspect-square w-full rounded-lg object-contain"
                    />
                  </div>

                  <p className="mt-3 text-center text-[12px] text-zinc-300">
                    {isMr
                      ? "मोबाईल कॅमेऱ्याने स्कॅन करा आणि चॅट सुरू करा."
                      : isHi
                      ? "मोबाइल कैमरे से स्कैन करें और तुरंत चैट करें।"
                      : "Scan with your phone camera to start instant chat."}
                  </p>

                  <div className="mt-3 pt-3 border-t border-white/[0.08] flex items-center justify-between gap-2 text-[11px] font-mono text-zinc-400">
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(CHAT_URL);
                        setQrCopied(true);
                        setTimeout(() => setQrCopied(false), 1800);
                      }}
                      className="rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[10.5px] text-zinc-300 hover:border-emerald-400/40 hover:text-white transition"
                    >
                      {qrCopied ? "✓ Copied" : "Copy URL"}
                    </button>
                    <a
                      href={CHAT_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg bg-[#D6FF3A] px-3 py-1 font-sans text-[11px] font-bold text-black hover:bg-[#e5ff70] transition"
                    >
                      Open ↗
                    </a>
                  </div>
                </div>
              )}
            </div>

            {/* Language Switch: Hidden on mobile (< md), inside mobile menu drawer instead! */}
            <LangSwitch className="hidden md:inline-flex" />

            {/* Launch App CTA (Compact on mobile, full on tablet+) */}
            <a
              href={CHAT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-primary-emerald flex items-center gap-1 !px-2.5 !py-1.5 !text-[12px] sm:!px-4 sm:!py-2 sm:!text-[13px] rounded-full shadow-[0_0_20px_rgba(0,201,80,0.25)] shrink-0"
              title={isMr ? "मोफत चॅट सुरू करा" : isHi ? "मुफ्त चैट शुरू करें" : "Open Chat"}
            >
              <span className="text-[13px]">💬</span>
              <span className="sm:hidden font-bold">{isMr ? "चॅट" : isHi ? "चैट" : "Chat"}</span>
              <span className="hidden sm:inline font-bold">{isMr ? "चॅट सुरू करा" : isHi ? "चैट शुरू करें" : "Open Chat"}</span>
              <span className="text-[12px] sm:text-[14px]">→</span>
            </a>

            {/* Mobile Hamburger / Close Button */}
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              className={cn(
                "flex h-9 w-9 items-center justify-center rounded-xl border transition-all lg:hidden shrink-0",
                open
                  ? "border-[#D6FF3A]/60 bg-[#D6FF3A]/15 text-[#D6FF3A] shadow-[0_0_15px_rgba(214,255,58,0.25)]"
                  : "border-white/[0.08] bg-white/[0.04] text-zinc-300 hover:border-emerald-500/40 hover:text-white hover:bg-white/[0.08]"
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

        {/* ═══ 3. MOBILE MENU DROPDOWN (PREMIUM SMART DRAWER) ═══ */}
        {open && (
          <div className="border-t border-emerald-500/20 bg-[#030704]/98 px-3.5 py-4 backdrop-blur-2xl lg:hidden shadow-[0_25px_60px_rgba(0,0,0,0.9)] max-h-[calc(100dvh-85px)] overflow-y-auto no-scrollbar animate-menu-down">
            <div className="flex flex-col gap-3.5">
              {/* ─── 1. LANGUAGE SELECTOR (INSIDE MENU FOR MOBILE VIEW) ─── */}
              <MobileLangCards />

              {/* ─── 2. NAVIGATION LINKS ─── */}
              <div className="rounded-2xl border border-white/[0.06] bg-white/[0.02] p-1.5 flex flex-col gap-1">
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
                        ? "bg-emerald-500/15 text-[#D6FF3A] font-bold border-l-2 border-[#D6FF3A]"
                        : "text-zinc-300 hover:bg-white/[0.04] hover:text-white"
                    )}
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="text-[15px]">{NAV_ICONS[id]}</span>
                      <span className="text-[13.5px]">{labels[id]}</span>
                    </div>
                    {id === "product" ? (
                      <span className="rounded-full bg-[#D6FF3A] px-2 py-0.5 text-[9px] font-black text-black tracking-wider">
                        NEW
                      </span>
                    ) : page === id ? (
                      <span className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A]" />
                    ) : (
                      <span className="text-zinc-600 text-xs">›</span>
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
                  className="btn-primary-emerald flex items-center justify-center gap-2 py-3 text-center text-[13.5px] font-bold rounded-xl shadow-[0_0_25px_rgba(0,201,80,0.3)]"
                >
                  <span className="text-[15px]">🌿</span>
                  <span>{isMr ? "मोफत AI चॅट सुरू करा" : isHi ? "मुफ्त AI चैट शुरू करें" : "Start Free AI Chat"}</span>
                  <span>→</span>
                </a>

                {/* Mobile QR Quick Toggle */}
                <button
                  type="button"
                  onClick={() => setMobileQrOpen((v) => !v)}
                  className="flex items-center justify-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] py-2 text-[12px] font-semibold text-zinc-300 hover:bg-white/[0.06] hover:text-white transition"
                >
                  <span>📱</span>
                  <span>{mobileQrOpen ? (isMr ? "QR लपवा" : isHi ? "QR छुपाएं" : "Hide QR") : (isMr ? "चॅट QR कोड दाखवा" : isHi ? "चैट QR कोड दिखाएं" : "Show Chat QR Code")}</span>
                  <span className="text-xs text-zinc-500">{mobileQrOpen ? "▲" : "▼"}</span>
                </button>

                {mobileQrOpen && (
                  <div className="rounded-2xl border border-emerald-500/25 bg-[#071309] p-4 text-center animate-in fade-in zoom-in-95 duration-200">
                    <div className="mx-auto w-44 rounded-xl bg-white p-2.5 shadow-inner">
                      <img
                        src="/qr-code.png"
                        alt="AI Krushi Mitra QR Code"
                        className="block aspect-square w-full rounded-lg object-contain"
                      />
                    </div>
                    <p className="mt-2.5 text-[11.5px] text-zinc-300">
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
                      className="mt-2 inline-flex items-center gap-1 text-[11.5px] font-mono text-emerald-400 hover:underline"
                    >
                      chat.aikrushimitra.in ↗
                    </a>
                  </div>
                )}
              </div>

              {/* ─── 4. FOOTER CREDITS IN DRAWER ─── */}
              <div className="flex items-center justify-between px-1.5 pt-2 text-[10.5px] font-mono text-zinc-500 border-t border-white/[0.06]">
                <span className="text-emerald-400/90 font-medium">⚡ 18.12M Pro · Offline Field AI</span>
                <span className="text-zinc-400">DipTech AI Pune</span>
              </div>
            </div>
          </div>
        )}
      </header>
    </div>
  );
}
