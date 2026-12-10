
export function AuthModal({ open, onClose, onLogin, error }: { open: boolean; onClose: () => void; onLogin: () => void; error?: string | null }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
      <button type="button" className="absolute inset-0 bg-black/50 backdrop-blur-[12px]" onClick={onClose} aria-label="Close" />
      <div className="relative w-full max-w-md overflow-hidden rounded-[24px] border border-[var(--theme-line)] bg-[var(--theme-surface)] p-0 text-[var(--kv-ink)] shadow-2xl animate-[msg-in_0.32s_cubic-bezier(0.22,1,0.36,1)]">
        <div className="absolute inset-0 bg-gradient-to-br from-[var(--theme-primary)]/[0.04] via-transparent to-emerald-500/[0.03]" />
        <div className="relative p-6 sm:p-7">
          <div className="mb-6 flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[var(--kv-avatar-border)] bg-[var(--kv-avatar-1)] text-xl shadow-sm">🔑</div>
              <div><h2 className="font-display text-[16px] font-bold tracking-tight text-[var(--kv-ink)]">Google लॉगिन</h2><p className="mt-0.5 text-[12px] font-medium text-[var(--kv-ink-dim)]">Chat requires real Firebase ID token</p></div>
            </div>
            <button type="button" onClick={onClose} className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] transition hover:border-[var(--theme-primary)] hover:text-[var(--kv-ink)]">✕</button>
          </div>
          {error && <div className="mb-5 rounded-[14px] border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-[12px] font-medium text-[var(--kv-ink)]">{error}</div>}
          <ul className="mb-6 space-y-2.5">
            {[{icon:"⚡",t:"Session history sync across devices"},{icon:"📜",t:"Free daily chat quota (Firestore-backed)"},{icon:"🌾",t:"Multi-agent agri path when configured"}].map(i=>(
              <li key={i.t} className="flex items-center gap-2.5 text-[13px] text-[var(--kv-ink-soft)]"><span className="flex h-6 w-6 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--theme-raised)] text-[11px]">{i.icon}</span>{i.t}</li>
            ))}
          </ul>
          <button type="button" onClick={onLogin} className="btn-lime group relative flex w-full items-center justify-center gap-2.5 overflow-hidden rounded-[14px] py-3.5 text-[14px] font-bold tracking-tight transition-all duration-300 hover:-translate-y-0.5 active:translate-y-0"><span className="relative z-10">Continue with Google</span><span className="relative z-10 text-[14px]">↗</span></button>
          <p className="mt-4 text-center text-[11px] leading-relaxed text-[var(--kv-ink-dim)]">By continuing you agree to Firebase Auth & Firestore sync. Local review mode keeps data only on this browser.</p>
        </div>
      </div>
    </div>
  );
}
