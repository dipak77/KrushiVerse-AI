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
  const [qrOpen, setQrOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { t, lang } = useI18n();
  const isMr = lang === "mr";
  const isHi = lang === "hi";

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
      "sticky top-0 z-50 transition-all duration-300 w-full max-w-[100vw] pt-[env(safe-area-inset-top)]",
      scrolled 
        ? "border-b border-white/[0.08] bg-[#040805]/95 backdrop-blur-2xl shadow-[0_8px_32px_rgba(0,0,0,0.6)]" 
        : "border-b border-white/[0.04] bg-[#040805]/85 backdrop-blur-xl"
    )}>
      {/* Top Glow Line */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#D6FF3A]/60 via-emerald-500/50 to-transparent" />
      
      <div className="mx-auto flex h-[60px] max-w-[1280px] items-center justify-between gap-2.5 px-3.5 sm:h-[72px] sm:px-6 lg:px-8">
        {/* Logo */}
        <button type="button" onClick={() => onNavigate("home")} className="group flex min-w-0 items-center gap-2 sm:gap-3">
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
          {/* Header QR Code Access Button */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setQrOpen((v) => !v)}
              className={cn(
                "hidden sm:inline-flex items-center gap-2 rounded-full border px-3 py-2 text-[12px] font-bold transition backdrop-blur-md",
                qrOpen
                  ? "border-[#D6FF3A] bg-[#D6FF3A]/15 text-[#D6FF3A] shadow-[0_0_20px_rgba(214,255,58,0.25)]"
                  : "border-white/[0.08] bg-white/[0.03] text-zinc-300 hover:border-emerald-500/40 hover:text-white hover:bg-white/[0.06]"
              )}
              title="Scan QR Code to Chat"
            >
              <span className="text-[14px]">📱</span>
              <span>{isMr ? "QR स्कॅन" : isHi ? "QR स्कैन" : "Scan QR"}</span>
            </button>

            {/* QR Floating Modal/Dropdown */}
            {qrOpen && (
              <div className="absolute right-0 top-12 z-50 w-72 rounded-3xl border border-emerald-500/30 bg-[#061008]/95 p-5 shadow-[0_20px_60px_rgba(0,0,0,0.9),0_0_40px_rgba(0,201,80,0.15)] backdrop-blur-2xl animate-[fade-in_0.2s_ease]">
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

                <div className="mt-3 pt-3 border-t border-white/[0.08] flex items-center justify-between text-[11px] font-mono text-zinc-400">
                  <span>chat.aikrushimitra.in</span>
                  <a
                    href={CHAT_URL}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[#D6FF3A] font-bold hover:underline"
                  >
                    Open Link →
                  </a>
                </div>
              </div>
            )}
          </div>

          <LangSwitch className="hidden sm:inline-flex" />

          {/* Try Chat CTA Button */}
          <a
            href={CHAT_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="group relative hidden items-center gap-2 overflow-hidden rounded-full bg-[#D6FF3A] px-5 py-2.5 text-[13px] font-bold text-black shadow-[0_0_30px_rgba(214,255,58,0.25)] transition hover:shadow-[0_0_40px_rgba(214,255,58,0.4)] hover:scale-[1.02] sm:inline-flex"
          >
            <span className="absolute inset-0 bg-gradient-to-r from-transparent via-white/20 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
            <span className="relative">{t.nav.tryChat}</span>
            <span className="relative transition-transform group-hover:translate-x-0.5">→</span>
          </a>

          {/* Mobile Hamburger Toggle */}
          <button
            type="button"
            className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.03] text-zinc-400 backdrop-blur hover:bg-white/[0.06] hover:text-white lg:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label="Menu"
          >
            <span className="text-[16px]">{open ? "✕" : "☰"}</span>
          </button>
        </div>
      </div>

      {/* Mobile Menu */}
      {open && (
        <div className="animate-[fade-in_0.25s_ease] border-t border-white/[0.06] bg-[#060c08]/95 backdrop-blur-2xl px-4 py-5 lg:hidden">
          <div className="mb-4 flex items-center justify-between">
            <LangSwitch />
            <span className="badge-pill-emerald text-[10px]">18.12M Model Live</span>
          </div>

          <div className="grid gap-1.5">
            {NAV_IDS.map((id) => (
              <button
                key={id}
                type="button"
                onClick={() => { onNavigate(id); setOpen(false); }}
                className={cn(
                  "flex items-center justify-between rounded-2xl px-4 py-3.5 text-left text-[14px] font-medium transition",
                  page === id ? "bg-[#D6FF3A] text-black" : "bg-white/[0.04] text-zinc-300 hover:bg-white/[0.08] hover:text-white"
                )}
              >
                <span>{labels[id]}</span>
                <span className="text-[12px] opacity-60">→</span>
              </button>
            ))}

            {/* Mobile QR Card */}
            <div className="mt-3 rounded-2xl border border-emerald-500/25 bg-emerald-500/[0.06] p-4 flex items-center gap-4">
              <img
                src="/qr-code.png"
                alt="QR Code"
                className="h-16 w-16 rounded-xl bg-white p-1 object-contain shrink-0"
              />
              <div className="min-w-0 flex-1">
                <div className="font-display text-sm font-bold text-white">
                  {isMr ? "मोबाईलवरून चॅट करा" : isHi ? "मोबाइल पर चैट करें" : "Scan QR on Mobile"}
                </div>
                <div className="mt-0.5 text-[11px] text-zinc-400 truncate">
                  chat.aikrushimitra.in
                </div>
                <a
                  href={CHAT_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-1 inline-block text-[11px] font-bold text-[#D6FF3A] hover:underline"
                >
                  {isMr ? "थेट उघडा →" : isHi ? "सीधे खोलें →" : "Direct Open →"}
                </a>
              </div>
            </div>

            <a
              href={CHAT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-3 flex items-center justify-center gap-2 rounded-2xl bg-[#D6FF3A] py-4 text-[15px] font-bold text-black shadow-[0_0_30px_rgba(214,255,58,0.3)]"
            >
              {t.nav.tryChatLong} <span>→</span>
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
