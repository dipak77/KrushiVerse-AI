const SUGGESTIONS = [
  {
    icon: "🐛",
    title: "कापूस बोंड अळी",
    sub: "फवारणी डोस · PPE",
    query: "कापूस बोंड अळी नियंत्रण फवारणी डोस काय आहे?",
  },
  {
    icon: "🌤",
    title: "हवामान अंदाज",
    sub: "साप्ताहिक पाऊस",
    query: "या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?",
  },
  {
    icon: "📈",
    title: "बाजार भाव",
    sub: "आजचे APMC",
    query: "महाराष्ट्रातील आजचे ताजे APMC बाजार भाव",
  },
  {
    icon: "🏛",
    title: "नमो शेतकरी",
    sub: "योजना · अर्ज",
    query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?",
  },
];

export function Overview({
  onPrompt,
  userName,
}: {
  onPrompt: (q: string) => void;
  userName?: string;
}) {
  const first = userName?.split(/\s+/)[0] || "शेतकरी मित्र";

  return (
    <div className="mx-auto flex min-h-full w-full max-w-[720px] flex-col justify-center px-4 py-8 sm:px-6 sm:py-16">
      {/* Hero */}
      <div className="text-center">
        <div className="relative mx-auto mb-5 h-16 w-16 sm:mb-7 sm:h-[4.5rem] sm:w-[4.5rem]">
          <div className="absolute inset-[-10px] rounded-full bg-emerald-500/20 blur-xl" />
          <div className="relative flex h-full w-full items-center justify-center rounded-2xl border border-emerald-400/30 bg-gradient-to-br from-emerald-500/20 via-emerald-600/10 to-transparent text-[1.75rem] shadow-[0_0_40px_-8px_rgba(0,201,80,0.55)] sm:rounded-3xl sm:text-[2rem]">
            🌿
          </div>
        </div>

        <h1 className="font-display text-[1.75rem] font-semibold leading-[1.15] tracking-tight text-white sm:text-[2.35rem]">
          नमस्कार, <span className="brand-text">{first}</span>
        </h1>
        <p className="mx-auto mt-2.5 max-w-[22rem] text-[13px] leading-relaxed text-zinc-500 sm:mt-3.5 sm:max-w-md sm:text-[15px]">
          पिक, रोग, हवामान, बाजारभाव किंवा योजना — खाली टाइप करा किंवा एका टॅपने सुरू करा.
        </p>
      </div>

      {/* Starter cards — empty state only (not a top ticker) */}
      <div className="mt-8 grid grid-cols-1 gap-2.5 sm:mt-11 sm:grid-cols-2 sm:gap-3">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.query}
            type="button"
            onClick={() => onPrompt(s.query)}
            className="group relative flex items-center gap-3 overflow-hidden rounded-2xl border border-white/[0.07] bg-white/[0.025] p-3.5 text-left transition duration-200 hover:border-emerald-400/35 hover:bg-emerald-500/[0.07] active:scale-[0.985] sm:p-4"
          >
            <span className="pointer-events-none absolute inset-0 opacity-0 transition group-hover:opacity-100 bg-gradient-to-br from-emerald-500/[0.06] to-transparent" />
            <span className="relative flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-lg ring-1 ring-emerald-500/20 transition group-hover:ring-emerald-400/45 group-hover:shadow-[0_0_20px_-6px_rgba(0,201,80,0.6)]">
              {s.icon}
            </span>
            <span className="relative min-w-0 flex-1">
              <span className="block truncate text-[13.5px] font-semibold text-zinc-100 sm:text-[14px]">
                {s.title}
              </span>
              <span className="mt-0.5 block truncate text-[11.5px] text-zinc-500 sm:text-xs">
                {s.sub}
              </span>
            </span>
            <span className="relative hidden text-zinc-600 transition group-hover:text-emerald-400/80 sm:inline">
              →
            </span>
          </button>
        ))}
      </div>

      <p className="mt-6 text-center text-[11px] text-zinc-600 sm:mt-8">
        सामान्य मार्गदर्शन · लेबल डोस व स्थानिक तज्ज्ञ तपासा
      </p>
    </div>
  );
}
