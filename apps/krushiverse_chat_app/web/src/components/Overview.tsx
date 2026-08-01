const CAPABILITIES = [
  {
    icon: "🌿",
    title: "कृषी सल्ला",
    sub: "रोग · खत · फवारणी",
    query: "कापूस बोंड अळी नियंत्रण फवारणी डोस काय आहे?",
  },
  {
    icon: "🌤",
    title: "हवामान",
    sub: "७ दिवस अंदाज",
    query: "पुणे या आठवड्याचा हवामान अंदाज काय आहे?",
  },
  {
    icon: "📈",
    title: "बाजार भाव",
    sub: "APMC मार्गदर्शन",
    query: "कापूस आजचे बाजार भाव सांगा",
  },
  {
    icon: "🏛",
    title: "योजना",
    sub: "नमो · PM-Kisan",
    query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?",
  },
];

export function Overview({ onPrompt }: { onPrompt: (q: string) => void }) {
  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center px-4 py-10 text-center">
      <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl border border-emerald-500/30 bg-emerald-500/10 text-3xl shadow-glow">
        🌿
      </div>
      <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">
        <span className="brand-text">AI Krushi Mitra</span>
      </h1>
      <p className="mt-3 max-w-md text-sm leading-relaxed text-zinc-400">
        महाराष्ट्रातील शेतकऱ्यांसाठी Grok-style कृषी सहाय्यक — edge cache + multi-agent RAG + local 18M model.
      </p>

      <div className="mt-10 grid w-full max-w-2xl grid-cols-1 gap-3 sm:grid-cols-2">
        {CAPABILITIES.map((c) => (
          <button
            key={c.title}
            type="button"
            onClick={() => onPrompt(c.query)}
            className="group rounded-2xl border border-zinc-800 bg-zinc-900/40 p-4 text-left transition hover:border-emerald-500/35 hover:bg-zinc-900/80"
          >
            <div className="mb-2 text-xl">{c.icon}</div>
            <div className="text-sm font-semibold text-zinc-100 group-hover:text-white">{c.title}</div>
            <div className="mt-0.5 text-xs text-zinc-500">{c.sub}</div>
          </button>
        ))}
      </div>

      <p className="mt-10 font-mono text-[11px] text-zinc-600">
        DipTech AI Pune · kv-agri-18m · Firebase Auth
      </p>
    </div>
  );
}
