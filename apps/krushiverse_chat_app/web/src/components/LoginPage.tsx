import { getSiteUrl } from "../lib/config";

export function LoginPage({
  onGoogle,
  onContinueLocal,
  error,
}: {
  onGoogle: () => void;
  onContinueLocal?: () => void;
  error?: string | null;
}) {
  return (
    <div className="app-ultra flex h-full min-h-screen flex-col text-slate-100">
      <header className="flex items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-500/35 bg-emerald-500/15 text-lg shadow-glow">
            🌿
          </div>
          <div>
            <div className="brand-text text-sm font-bold tracking-tight">AI Krushi Mitra</div>
            <div className="font-mono text-[10px] text-zinc-500">DipTech AI Pune</div>
          </div>
        </div>
        <span className="chip-pro hidden sm:inline-flex">
          <span className="live-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
          Live
        </span>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-4 pb-16">
        <div className="orb-wrap mb-6 animate-float">
          <div className="orb-glow" />
          <div className="orb-ring-out" />
          <div className="orb-ring-in" />
          <span className="relative z-10 text-5xl">🌿</span>
        </div>

        <h1 className="brand-text max-w-lg text-center text-3xl font-extrabold tracking-tight sm:text-5xl">
          AI Krushi Mitra
        </h1>
        <p className="mt-3 text-center text-sm font-bold text-emerald-400 sm:text-base">
          &ldquo;महाराष्ट्रातील सर्वात बुद्धिमान कृषी AI साथी&rdquo;
        </p>
        <p className="mt-2 max-w-md text-center text-xs leading-relaxed text-zinc-500 sm:text-sm">
          Crop disease, fertilizer, weather, schemes — Marathi & English. Sign in to sync chats and unlock full model path.
        </p>

        {error && (
          <div className="mt-6 w-full max-w-sm rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-100">
            {error}
          </div>
        )}

        <div className="glass mt-8 w-full max-w-sm space-y-3 rounded-3xl p-5">
          <button
            type="button"
            onClick={onGoogle}
            className="flex w-full items-center justify-center gap-3 rounded-2xl bg-emerald-500 py-3.5 text-sm font-extrabold text-black shadow-glow transition hover:bg-emerald-400"
          >
            <GoogleIcon />
            Continue with Google · गूगल लॉगिन
          </button>
          {onContinueLocal && (
            <button
              type="button"
              onClick={onContinueLocal}
              className="w-full rounded-2xl border border-emerald-500/25 py-3 text-sm font-medium text-zinc-300 transition hover:bg-emerald-950/40"
            >
              Continue without account (local)
            </button>
          )}
          <div className="space-y-1.5 pt-1 text-left text-[11px] text-zinc-500">
            <div>⚡ अमर्याद कृषी सल्ला · रोग व खत</div>
            <div>📜 संवाद इतिहास क्लाउड सिंक</div>
            <div>🌾 वैयक्तिक शेतकरी प्रोफाईल</div>
          </div>
        </div>

        <p className="mt-8 max-w-xs text-center text-[11px] leading-relaxed text-zinc-600">
          By continuing you agree this is general agri guidance — not a legal/medical prescription. Use PPE & label rates.
        </p>
        <a
          href={getSiteUrl()}
          className="mt-5 text-[12px] font-medium text-zinc-500 transition hover:text-emerald-400"
        >
          ← Product, blog & releases
        </a>
      </main>
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden>
      <path
        fill="#000"
        d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.3-.4-3.5z"
        opacity="0.15"
      />
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.3-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 16 19 12 24 12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 16.3 4 9.6 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.3 26.7 36 24 36c-5.3 0-9.7-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.3 4.1-4.1 5.5l.1.1 6.2 5.2C39 37.3 44 33 44 24c0-1.3-.1-2.3-.4-3.5z" />
    </svg>
  );
}
