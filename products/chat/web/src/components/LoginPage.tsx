import { getSiteUrl } from "../lib/config";
import type { LanguagePref } from "../lib/settings";

export function LoginPage({
  onGoogle,
  onContinueLocal,
  onLanguageChange,
  loading = false,
  error,
  language = "mr",
}: {
  onGoogle: () => void;
  onContinueLocal?: () => void;
  onLanguageChange?: (lang: LanguagePref) => void;
  loading?: boolean;
  error?: string | null;
  language?: LanguagePref;
}) {
  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";

  const copy = {
    tagline: {
      mr: '"महाराष्ट्रातील सर्वात बुद्धिमान कृषी AI साथी"',
      hi: '"किसानों के लिए सबसे सटीक और विश्वसनीय कृषि AI साथी"',
      en: '"Intelligent Agricultural AI Assistant for Indian Farmers"',
    },
    sub: {
      mr: "पिक रोग, खत नियोजन, हवामान व सरकारी योजना — मराठी, हिंदी आणि इंग्रजी. Google ने साइन इन करा.",
      hi: "फसल रोग, खाद प्रबंधन, मौसम और सरकारी योजनाएं — हिंदी, मराठी व अंग्रेजी। गूगल से साइन इन करें।",
      en: "Crop health, fertilizer management, weather & schemes in Marathi, Hindi & English. Sign in with Google to sync.",
    },
    btn: {
      mr: "Continue with Google • गूगल लॉगिन",
      hi: "Continue with Google • गूगल से जारी रखें",
      en: "Continue with Google",
    },
    connecting: {
      mr: "लॉगिन होत आहे… (Connecting)",
      hi: "लॉगिन हो रहा है… (Connecting)",
      en: "Connecting to Google…",
    },
    bullets: {
      mr: ["⚡ दैनिक कृषी सल्ला (रोग व खत)", "📜 संवाद इतिहास सुरक्षित क्लाउड सिंक", "🛡️ ICAR / कृषी विद्यापीठ शिफारशी"],
      hi: ["⚡ दैनिक कृषि सलाह (रोग व खाद)", "📜 संवाद इतिहास सुरक्षित क्लाउड सिंक", "🛡️ ICAR / कृषि विश्वविद्यालय संस्तुतियां"],
      en: ["⚡ Real-time farm advisory & crop care", "📜 Cloud sync across your phone & desktop", "🛡️ Agricultural university verified recommendations"],
    },
    disclaimer: {
      mr: "चालू ठेवल्यास आपण मान्य करता की हे सर्वसाधारण कृषी मार्गदर्शन आहे. प्रत्यक्ष वापरापूर्वी लेबल व कृषी तज्ञांचा सल्ला घ्या.",
      hi: "जारी रखकर आप सहमत होते हैं कि यह सामान्य कृषि मार्गदर्शन है। उपयोग से पहले लेबल व स्थानीय विशेषज्ञ की सलाह लें।",
      en: "By continuing you agree this is general agricultural guidance — not a legal prescription. Always follow label rates and PPE.",
    },
  };

  return (
    <div className="site-bg flex h-full min-h-screen flex-col text-zinc-100">
      <header className="relative z-10 flex items-center justify-between px-4 py-5 backdrop-blur-xl sm:px-6 sm:py-6">
        <div className="flex items-center gap-3">
          <div className="relative flex h-11 w-11 items-center justify-center rounded-xl border border-[#D6FF3A]/25 bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 text-xl shadow-[0_0_20px_-4px_rgba(214,255,58,0.4)] backdrop-blur-xl">
            <svg width="24" height="24" viewBox="0 0 512 512" fill="none" aria-hidden>
              <path d="M 180 400 C 210 320, 250 220, 310 120" stroke="#4ade80" strokeWidth="24" strokeLinecap="round" />
              <path d="M 210 330 C 130 330, 110 260, 180 230 C 230 260, 230 310, 210 330 Z" fill="#D6FF3A" />
              <path d="M 245 240 C 170 210, 170 140, 230 130 C 265 170, 260 220, 245 240 Z" fill="#34d399" />
              <path d="M 305 130 C 360 80, 405 110, 375 160 C 335 165, 315 145, 305 130 Z" fill="#4ade80" />
            </svg>
            <div className="absolute inset-0 rounded-xl bg-gradient-to-br from-white/10 to-transparent" />
          </div>
          <div>
            <div className="brand-text text-[15px] font-bold tracking-tight">AI Krushi Mitra</div>
            <div className="flex items-center gap-1.5 font-mono text-[10px] text-zinc-400">
              <div className="live-dot h-1.5 w-1.5 rounded-full bg-[#D6FF3A]" /> DipTech AI Pune • 18.12M Edge
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {onLanguageChange && (
            <div className="flex items-center rounded-full border border-white/10 bg-black/40 p-0.5 backdrop-blur-xl">
              {(["mr", "hi", "en"] as const).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => onLanguageChange(lang)}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-bold transition ${
                    langKey === lang
                      ? "bg-[#D6FF3A] text-black shadow-[0_0_12px_rgba(214,255,58,0.4)]"
                      : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {lang === "mr" ? "मराठी" : lang === "hi" ? "हिंदी" : "EN"}
                </button>
              ))}
            </div>
          )}
          <span className="hidden items-center gap-1.5 rounded-full border border-[#D6FF3A]/20 bg-[#D6FF3A]/10 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[#D6FF3A] backdrop-blur-xl sm:inline-flex">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#D6FF3A]" /> Live
          </span>
        </div>
      </header>
      <main className="relative z-10 flex flex-1 flex-col items-center justify-center px-4 pb-16 pt-4">
        <div className="relative mb-8 h-32 w-32 sm:h-36 sm:w-36">
          <div className="absolute inset-[-24px] rounded-full bg-gradient-to-br from-emerald-500/20 via-[#D6FF3A]/15 to-transparent blur-[24px] animate-pulse" />
          <div className="orb-wrap relative h-full w-full animate-float">
            <div className="orb-glow" />
            <div className="orb-ring-out" />
            <div className="orb-ring-in" />
            <svg width="64" height="64" viewBox="0 0 512 512" fill="none" className="relative z-10 h-16 w-16 sm:h-[72px] sm:w-[72px] drop-shadow-[0_6px_22px_rgba(214,255,58,0.5)]">
              <path d="M 180 400 C 210 320, 250 220, 310 120" stroke="#4ade80" strokeWidth="20" strokeLinecap="round" />
              <path d="M 210 330 C 130 330, 110 260, 180 230 C 230 260, 230 310, 210 330 Z" fill="#D6FF3A" />
              <path d="M 245 240 C 170 210, 170 140, 230 130 C 265 170, 260 220, 245 240 Z" fill="#34d399" />
              <path d="M 285 160 C 240 110, 260 60, 305 75 C 320 110, 305 145, 285 160 Z" fill="#D6FF3A" />
              <path d="M 305 130 C 360 80, 405 110, 375 160 C 335 165, 315 145, 305 130 Z" fill="#4ade80" />
              <path d="M 270 220 C 350 200, 400 240, 360 280 C 310 280, 280 245, 270 220 Z" fill="#D6FF3A" />
              <path d="M 230 300 C 320 310, 350 370, 280 370 C 240 355, 230 330, 230 300 Z" fill="#34d399" />
            </svg>
          </div>
        </div>
        <h1 className="brand-text max-w-lg text-center text-4xl font-black tracking-tighter sm:text-6xl">AI Krushi Mitra</h1>
        <p className="mt-4 max-w-md text-center text-[15px] font-bold tracking-wide text-[#D6FF3A] sm:text-[17px]">
          {copy.tagline[langKey]}
        </p>
        <p className="mt-3 max-w-md text-center text-[13px] leading-relaxed text-zinc-400 sm:text-[14px]">
          {copy.sub[langKey]}
        </p>
        {error && (
          <div className="mt-6 w-full max-w-sm rounded-2xl border border-amber-500/20 bg-gradient-to-br from-amber-500/15 to-orange-500/10 px-4 py-3 text-[13px] text-amber-100 backdrop-blur-xl shadow-[0_8px_24px_-8px_rgba(245,158,11,0.3)]">
            {error}
          </div>
        )}
        <div className="glass-strong mt-10 w-full max-w-sm space-y-4 rounded-[24px] border border-white/[0.08] p-6 shadow-[0_16px_48px_-16px_rgba(0,0,0,0.6),inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-[32px]">
          <button
            type="button"
            disabled={loading}
            onClick={onGoogle}
            className="btn-lime group relative flex w-full items-center justify-center gap-3 overflow-hidden rounded-[16px] py-4 text-[14px] font-black tracking-tight shadow-[0_0_0_1px_rgba(214,255,58,0.2)_inset,0_1px_0_0_rgba(255,255,255,0.6)_inset,0_12px_32px_-8px_rgba(214,255,58,0.6)] transition-all duration-300 hover:-translate-y-0.5 hover:shadow-[0_0_0_1px_rgba(214,255,58,0.3)_inset,0_1px_0_0_rgba(255,255,255,0.7)_inset,0_16px_40px_-12px_rgba(214,255,58,0.7)] active:translate-y-0 active:scale-[0.98] disabled:opacity-60 disabled:cursor-not-allowed"
          >
            {loading ? (
              <span className="flex items-center gap-2">
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-black/30 border-t-black" />
                <span className="relative z-10">{copy.connecting[langKey]}</span>
              </span>
            ) : (
              <>
                <GoogleIcon />
                <span className="relative z-10">{copy.btn[langKey]}</span>
              </>
            )}
          </button>
          {onContinueLocal && (
            <button
              type="button"
              onClick={onContinueLocal}
              className="group w-full rounded-[14px] border border-dashed border-white/10 bg-white/[0.03] py-2.5 text-[12px] font-medium text-zinc-400 backdrop-blur-xl transition-all hover:border-white/20 hover:bg-white/[0.06] hover:text-zinc-200"
            >
              🧪 {langKey === "en" ? "Local review mode" : langKey === "hi" ? "स्थानीय परीक्षण मोड" : "स्थानिक चाचणी मोड"}
            </button>
          )}
          <div className="space-y-2 pt-2">
            {copy.bullets[langKey].map((t) => (
              <div key={t} className="flex items-center gap-2 text-[12px] text-zinc-400">
                <span className="h-1 w-1 rounded-full bg-emerald-400/60" /> {t}
              </div>
            ))}
          </div>
        </div>
        <p className="mt-8 max-w-xs text-center text-[11px] leading-relaxed text-zinc-600">
          {copy.disclaimer[langKey]}
        </p>
        <a
          href={getSiteUrl()}
          className="mt-6 inline-flex items-center gap-1.5 rounded-full border border-white/[0.06] bg-white/[0.03] px-4 py-2 text-[12px] font-medium text-zinc-500 backdrop-blur-xl transition-all hover:border-[#D6FF3A]/20 hover:bg-[#D6FF3A]/10 hover:text-[var(--theme-primary)]"
        >
          ← {langKey === "en" ? "Product, blog & releases" : langKey === "hi" ? "उत्पाद, ब्लॉग और रिलीज़" : "उत्पादन, ब्लॉग आणि प्रसिद्धी"}
        </a>
      </main>
    </div>
  );
}
function GoogleIcon() { return (<svg width="18" height="18" viewBox="0 0 48 48" aria-hidden><path fill="#000" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.3-.4-3.5z" opacity="0.15" /><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.3-.4-3.5z" /><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 16 19 12 24 12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 16.3 4 9.6 8.3 6.3 14.7z" /><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.3 26.7 36 24 36c-5.3 0-9.7-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" /><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.3 4.1-4.1 5.5l.1.1 6.2 5.2C39 37.3 44 33 44 24c0-1.3-.1-2.3-.4-3.5z" /></svg>); }
