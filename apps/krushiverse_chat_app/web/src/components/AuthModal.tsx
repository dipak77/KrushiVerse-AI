export function AuthModal({
  open,
  onClose,
  onLogin,
  error,
}: {
  open: boolean;
  onClose: () => void;
  onLogin: () => void;
  error?: string | null;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/75 p-4 backdrop-blur-md">
      <div className="w-full max-w-md rounded-3xl border border-zinc-800 bg-zinc-950 p-6 shadow-2xl">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h2 className="font-display text-lg font-bold text-white">Google लॉगिन</h2>
            <p className="mt-1 text-xs text-zinc-500">Chat requires a real Firebase ID token (P0).</p>
          </div>
          <button type="button" onClick={onClose} className="text-zinc-500 hover:text-white">
            ✕
          </button>
        </div>
        {error && (
          <div className="mb-4 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            {error}
          </div>
        )}
        <ul className="mb-5 space-y-2 text-xs text-zinc-400">
          <li>· Session history sync across devices</li>
          <li>· Free daily chat quota (Firestore-backed)</li>
          <li>· Multi-agent agri path when configured</li>
        </ul>
        <button
          type="button"
          onClick={onLogin}
          className="w-full rounded-xl bg-emerald-500 py-3 text-sm font-bold text-black hover:bg-emerald-400"
        >
          Continue with Google
        </button>
      </div>
    </div>
  );
}
