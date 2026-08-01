const SUGGESTIONS = [
  {
    icon: "🐛",
    title: "कापूस बोंड अळी",
    sub: "फवारणी डोस व PPE",
    query: "कापूस बोंड अळी नियंत्रण फवारणी डोस काय आहे?",
  },
  {
    icon: "🌤",
    title: "हवामान अंदाज",
    sub: "या आठवड्याचा पाऊस",
    query: "या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?",
  },
  {
    icon: "📈",
    title: "बाजार भाव",
    sub: "APMC मार्गदर्शन",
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
    <div className="mx-auto flex h-full w-full max-w-2xl flex-col justify-center px-4 py-10 sm:px-6 sm:py-14">
      <div className="text-center">
        <div className="mx-auto mb-6 flex h-14 w-14 items-center justify-center rounded-2xl border border-emerald-500/30 bg-emerald-500/10 text-2xl shadow-glow sm:h-16 sm:w-16 sm:text-3xl">
          🌿
        </div>
        <h1 className="font-display text-[1.65rem] font-semibold leading-tight tracking-tight text-white sm:text-4xl">
          नमस्कार, <span className="brand-text">{first}</span>
        </h1>
        <p className="mx-auto mt-2 max-w-md text-[13px] leading-relaxed text-zinc-500 sm:mt-3 sm:text-[15px]">
          पिक, रोग, हवामान, बाजारभाव किंवा योजना — एका क्लिकने किंवा खाली टाइप करा.
        </p>
      </div>

      <div className="mt-8 grid grid-cols-1 gap-2.5 sm:mt-10 sm:grid-cols-2 sm:gap-3">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.query}
            type="button"
            onClick={() => onPrompt(s.query)}
            className="group flex items-start gap-3 rounded-2xl border border-white/[0.07] bg-white/[0.03] p-3.5 text-left transition hover:border-emerald-500/35 hover:bg-emerald-500/[0.06] active:scale-[0.99] sm:p-4"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-lg ring-1 ring-emerald-500/20 transition group-hover:ring-emerald-400/40">
              {s.icon}
            </span>
            <span className="min-w-0 pt-0.5">
              <span className="block truncate text-[13px] font-semibold text-zinc-100 sm:text-sm">
                {s.title}
              </span>
              <span className="mt-0.5 block text-[11px] text-zinc-500 sm:text-xs">{s.sub}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
