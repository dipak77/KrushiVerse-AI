const SUGGESTIONS = [
  { icon: "🐛", title: "कापूस बोंड अळी", sub: "फवारणी डोस · PPE", query: "कापूस बोंड अळी नियंत्रण फवारणी डोस काय आहे?", color: "emerald" },
  { icon: "🌤", title: "हवामान अंदाज", sub: "साप्ताहिक पाऊस", query: "या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?", color: "sky" },
  { icon: "📈", title: "बाजार भाव", sub: "आजचे APMC", query: "महाराष्ट्रातील आजचे ताजे APMC बाजार भाव", color: "lime" },
  { icon: "🏛", title: "नमो शेतकरी", sub: "योजना · अर्ज", query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?", color: "amber" },
];

export function Overview({ onPrompt, userName }: { onPrompt: (q: string) => void; userName?: string }) {
  const first = userName?.split(/\s+/)[0] || "शेतकरी मित्र";
  return (
    <div className="mx-auto flex min-h-full w-full max-w-[760px] flex-col justify-center px-4 py-8 sm:px-6 sm:py-12">
      <div className="text-center">
        <div className="relative mx-auto mb-8 h-24 w-24 sm:mb-10 sm:h-28 sm:w-28">
          <div className="absolute inset-[-20px] rounded-full bg-gradient-to-br from-emerald-500/20 via-[#D6FF3A]/10 to-transparent blur-2xl animate-pulse" />
          <div className="orb-wrap relative h-full w-full">
            <div className="orb-glow" />
            <div className="orb-ring-out" />
            <div className="orb-ring-in" />
            <span className="relative z-10 text-4xl sm:text-5xl">🌿</span>
          </div>
        </div>

        <h1 className="font-display text-[2rem] font-bold leading-[1.1] tracking-tight text-white sm:text-[2.75rem]">
          नमस्कार, <span className="brand-text relative inline-block"> {first} <span className="absolute -bottom-1 left-0 right-0 h-[2px] bg-gradient-to-r from-transparent via-[#D6FF3A]/40 to-transparent" /></span>
        </h1>
        <p className="mx-auto mt-4 max-w-[24rem] text-[14px] leading-relaxed text-zinc-400 sm:mt-5 sm:max-w-md sm:text-[15px]">पिक, रोग, हवामान, बाजारभाव किंवा योजना — खाली टाइप करा किंवा एका टॅपने सुरू करा.</p>
        
        <div className="mx-auto mt-6 flex items-center justify-center gap-2">
          <span className="flex items-center gap-1.5 rounded-full border border-[#D6FF3A]/20 bg-[#D6FF3A]/10 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[#D6FF3A] backdrop-blur-xl"><span className="h-1 w-1 animate-pulse rounded-full bg-[#D6FF3A]" /> Live • Edge Neural • 18.12M</span>
        </div>
      </div>

      <div className="mt-10 grid grid-cols-1 gap-3 sm:mt-12 sm:grid-cols-2 sm:gap-4">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.query}
            type="button"
            onClick={() => onPrompt(s.query)}
            className="group bento-card relative flex items-center gap-4 overflow-hidden rounded-[20px] border border-white/[0.06] bg-gradient-to-br from-white/[0.04] to-white/[0.02] p-5 text-left backdrop-blur-[20px] transition-all duration-500 hover:border-[#D6FF3A]/20 hover:from-white/[0.06] hover:to-white/[0.03] hover:shadow-[0_8px_32px_-12px_rgba(0,0,0,0.5),0_0_0_1px_rgba(214,255,58,0.08)_inset] hover:-translate-y-1 active:translate-y-0 active:scale-[0.99] sm:p-6"
          >
            <div className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100" style={{ background: `radial-gradient(400px circle at var(--mx) var(--my), ${s.color === 'emerald' ? 'rgba(16,185,129,0.12)' : s.color === 'sky' ? 'rgba(14,165,233,0.12)' : s.color === 'lime' ? 'rgba(214,255,58,0.1)' : 'rgba(245,158,11,0.1)'}, transparent 60%)` }} />
            <span className="relative flex h-12 w-12 shrink-0 items-center justify-center rounded-[14px] border border-white/[0.06] bg-gradient-to-br from-white/[0.08] to-white/[0.02] text-xl shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-xl transition-all duration-500 group-hover:scale-110 group-hover:border-[#D6FF3A]/20 group-hover:shadow-[0_0_20px_-6px_rgba(214,255,58,0.4)] sm:h-14 sm:w-14 sm:text-2xl">{s.icon}</span>
            <span className="relative min-w-0 flex-1">
              <span className="block truncate text-[14px] font-bold tracking-tight text-zinc-100 transition-colors group-hover:text-white sm:text-[15px]">{s.title}</span>
              <span className="mt-1 block truncate text-[12px] font-medium text-zinc-500 transition-colors group-hover:text-zinc-400 sm:text-[13px]">{s.sub}</span>
            </span>
            <span className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-zinc-500 backdrop-blur-xl transition-all duration-300 group-hover:border-[#D6FF3A]/30 group-hover:bg-[#D6FF3A] group-hover:text-black group-hover:shadow-[0_0_16px_rgba(214,255,58,0.5)] sm:inline-flex">→</span>
          </button>
        ))}
      </div>

      <div className="mt-10 flex items-center justify-center gap-2 text-[11px] text-zinc-600">
        <div className="h-px w-12 bg-gradient-to-r from-transparent to-white/10" />
        <span className="font-medium tracking-wide">सामान्य मार्गदर्शन · लेबल डोस व स्थानिक तज्ज्ञ तपासा</span>
        <div className="h-px w-12 bg-gradient-to-l from-transparent to-white/10" />
      </div>
    </div>
  );
}
