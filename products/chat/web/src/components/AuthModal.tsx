
export function AuthModal({ open, onClose, onLogin, error }: { open: boolean; onClose: () => void; onLogin: () => void; error?: string | null }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
      <button type="button" className="absolute inset-0 bg-[#030a05]/80 backdrop-blur-[16px] backdrop-saturate-[140%]" onClick={onClose} aria-label="Close" />
      <div className="relative w-full max-w-md overflow-hidden rounded-[24px] border border-white/[0.08] bg-[rgba(12,18,14,0.92)] p-0 shadow-[0_24px_64px_-16px_rgba(0,0,0,0.7),inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-[32px] backdrop-saturate-[160%] animate-[msg-in_0.32s_cubic-bezier(0.22,1,0.36,1)]">
        <div className="absolute inset-0 bg-gradient-to-br from-[#D6FF3A]/[0.04] via-transparent to-emerald-500/[0.03]" />
        <div className="relative p-6 sm:p-7">
          <div className="mb-6 flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#D6FF3A]/20 bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 text-xl shadow-[0_0_20px_-4px_rgba(214,255,58,0.4)]">🔑</div>
              <div><h2 className="font-display text-[16px] font-bold tracking-tight text-white">Google लॉगिन</h2><p className="mt-0.5 text-[12px] font-medium text-zinc-500">Chat requires real Firebase ID token</p></div>
            </div>
            <button type="button" onClick={onClose} className="flex h-8 w-8 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-zinc-500 backdrop-blur-xl transition hover:border-white/[0.1] hover:bg-white/[0.08] hover:text-white">✕</button>
          </div>
          {error && <div className="mb-5 rounded-[14px] border border-amber-500/20 bg-gradient-to-br from-amber-500/15 to-orange-500/10 px-4 py-3 text-[12px] font-medium text-amber-100 backdrop-blur-xl shadow-[0_8px_24px_-8px_rgba(245,158,11,0.2)]">{error}</div>}
          <ul className="mb-6 space-y-2.5">
            {[{icon:"⚡",t:"Session history sync across devices"},{icon:"📜",t:"Free daily chat quota (Firestore-backed)"},{icon:"🌾",t:"Multi-agent agri path when configured"}].map(i=>(
              <li key={i.t} className="flex items-center gap-2.5 text-[13px] text-zinc-400"><span className="flex h-6 w-6 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-[11px]">{i.icon}</span>{i.t}</li>
            ))}
          </ul>
          <button type="button" onClick={onLogin} className="btn-lime group relative flex w-full items-center justify-center gap-2.5 overflow-hidden rounded-[14px] py-3.5 text-[14px] font-black tracking-tight shadow-[0_0_0_1px_rgba(214,255,58,0.2)_inset,0_1px_0_0_rgba(255,255,255,0.6)_inset,0_12px_32px_-8px_rgba(214,255,58,0.6)] transition-all duration-300 hover:-translate-y-0.5 hover:shadow-[0_0_0_1px_rgba(214,255,58,0.3)_inset,0_1px_0_0_rgba(255,255,255,0.7)_inset,0_16px_40px_-12px_rgba(214,255,58,0.7)] active:translate-y-0"><span className="relative z-10">Continue with Google</span><span className="relative z-10 text-[14px]">↗</span></button>
          <p className="mt-4 text-center text-[11px] leading-relaxed text-zinc-600">By continuing you agree to Firebase Auth & Firestore sync. Local review mode keeps data only on this browser.</p>
        </div>
      </div>
    </div>
  );
}
