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
    <div className="flex h-full min-h-screen flex-col bg-[#0a0a0b] text-zinc-100">
      <header className="flex items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-lg">🌿</div>
          <span className="font-display text-sm font-semibold tracking-tight">AI Krushi Mitra</span>
        </div>
        <span className="font-mono text-[11px] text-zinc-600">DipTech AI</span>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-4 pb-16">
        <div className="mb-8 flex h-16 w-16 items-center justify-center rounded-2xl border border-emerald-500/25 bg-emerald-500/10 text-3xl shadow-[0_0_40px_-10px_rgba(0,201,80,0.45)]">
          🌿
        </div>
        <h1 className="max-w-md text-center font-display text-3xl font-bold tracking-tight sm:text-4xl">
          Get answers for your farm
        </h1>
        <p className="mt-3 max-w-sm text-center text-sm leading-relaxed text-zinc-500">
          Crop disease, fertilizer, weather, schemes — in Marathi & English. Sign in to sync chats.
        </p>

        {error && (
          <div className="mt-6 w-full max-w-sm rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-100">
            {error}
          </div>
        )}

        <div className="mt-8 w-full max-w-sm space-y-3">
          <button
            type="button"
            onClick={onGoogle}
            className="flex w-full items-center justify-center gap-3 rounded-full bg-white py-3.5 text-sm font-semibold text-zinc-900 transition hover:bg-zinc-100"
          >
            <GoogleIcon />
            Continue with Google
          </button>
          {onContinueLocal && (
            <button
              type="button"
              onClick={onContinueLocal}
              className="w-full rounded-full border border-zinc-700 py-3 text-sm font-medium text-zinc-300 hover:bg-white/5"
            >
              Continue without account (local)
            </button>
          )}
        </div>

        <p className="mt-8 max-w-xs text-center text-[11px] leading-relaxed text-zinc-600">
          By continuing you agree to use this assistant for general guidance only — not a legal or medical prescription.
        </p>
      </main>
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden>
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.3 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.3-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 16 19 12 24 12c3 0 5.8 1.1 7.9 3l5.7-5.7C34.2 6.1 29.4 4 24 4 16.3 4 9.6 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.3 26.7 36 24 36c-5.3 0-9.7-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.3 4.1-4.1 5.5l.1.1 6.2 5.2C39 37.3 44 33 44 24c0-1.3-.1-2.3-.4-3.5z" />
    </svg>
  );
}
