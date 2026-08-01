const CAPS = [
  {
    icon: "🌿",
    title: "कृषी सल्ला",
    sub: "विशेषज्ञ मार्गदर्शन",
    query: "पिकांवरील कीड नियंत्रण व खत सल्ला सांगा",
  },
  {
    icon: "🐛",
    title: "रोग ओळख",
    sub: "लक्षणे · उपचार",
    query: "पानावरील रोग ओळख व उपचार सांगा",
  },
  {
    icon: "🌧️",
    title: "हवामान अंदाज",
    sub: "७ दिवस",
    query: "या आठवड्याचा हवामान अंदाज काय आहे?",
  },
  {
    icon: "📊",
    title: "बाजार भाव",
    sub: "APMC मार्गदर्शन",
    query: "आजचे ताजे बाजार भाव सांगा",
  },
];

const GRID = [
  { icon: "🌱", title: "पीक सल्ला", sub: "लागवड व निवड", q: "कापूस व सोयाबीन पीक लागवड सल्ला" },
  { icon: "🪲", title: "रोग सल्ला", sub: "मजकूर प्रश्न", q: "पानावरील रोग व कीड नियंत्रण" },
  { icon: "🧪", title: "माती आरोग्य", sub: "NPK · खते", q: "माती परीक्षण व खत मात्रा" },
  { icon: "🌧️", title: "हवामान", sub: "अचूक अंदाज", q: "पुणे हवामान अंदाज या आठवड्याचा" },
  { icon: "📈", title: "बाजार भाव", sub: "ताजे APMC", q: "कापूस सोयाबीन बाजार भाव आजचे" },
  { icon: "🏛️", title: "शासकीय योजना", sub: "अनुदान", q: "नमो शेतकरी योजना अर्ज" },
];

export function Overview({
  onPrompt,
  userName,
}: {
  onPrompt: (q: string) => void;
  userName?: string;
}) {
  const first = userName?.split(" ")[0] || "शेतकरी मित्र";

  return (
    <div className="mx-auto flex h-full max-w-5xl flex-col px-4 py-8 sm:py-10">
      {/* Hero glass panel */}
      <div className="glass relative overflow-hidden rounded-[22px] px-5 py-8 text-center sm:px-10 sm:py-10">
        <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-emerald-500/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-20 -left-10 h-40 w-40 rounded-full bg-amber-400/5 blur-3xl" />

        <div className="orb-wrap mx-auto mb-5 animate-float">
          <div className="orb-glow" />
          <div className="orb-ring-out" />
          <div className="orb-ring-in" />
          <span className="relative z-10 text-5xl">🌿</span>
        </div>

        <div className="mb-6 grid w-full max-w-3xl grid-cols-2 gap-3 sm:mx-auto md:grid-cols-4">
          {CAPS.map((c) => (
            <button
              key={c.title}
              type="button"
              onClick={() => onPrompt(c.query)}
              className="glass glass-hover flex items-center gap-2.5 rounded-2xl p-3 text-left"
            >
              <span className="text-xl">{c.icon}</span>
              <div>
                <b className="block text-xs text-emerald-300">{c.title}</b>
                <span className="text-[10px] text-zinc-500">{c.sub}</span>
              </div>
            </button>
          ))}
        </div>

        <h1 className="brand-text mb-2 text-3xl font-extrabold tracking-tight sm:text-5xl">
          AI Krushi Mitra 🍃
        </h1>
        <p className="text-sm font-bold text-emerald-400 sm:text-base">
          &ldquo;महाराष्ट्रातील सर्वात बुद्धिमान कृषी AI साथी&rdquo;
        </p>
        <p className="mx-auto mt-2 max-w-lg text-xs text-zinc-500 sm:text-sm">
          नमस्कार {first} — तुमच्या शेतीचा विश्वासू, ज्ञानाचा आणि उत्पादनाचा भागीदार
        </p>
      </div>

      {/* Capability grid */}
      <div className="mt-7 space-y-3">
        <h3 className="text-sm font-extrabold text-zinc-200 sm:text-base">AI Krushi काय काय करू शकते?</h3>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-6">
          {GRID.map((g) => (
            <button
              key={g.title}
              type="button"
              onClick={() => onPrompt(g.q)}
              className="glass glass-hover rounded-2xl p-3.5 text-left"
            >
              <div className="mb-1 text-2xl">{g.icon}</div>
              <b className="mb-0.5 block text-xs text-emerald-400">{g.title}</b>
              <span className="text-[10px] text-zinc-500">{g.sub}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Stats bar */}
      <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[
          { v: "10 Lakh+", l: "शेतकरी लक्ष्य" },
          { v: "100+", l: "पीक प्रकार" },
          { v: "1000+", l: "रोग माहिती" },
          { v: "24×7", l: "AI उपलब्ध" },
          { v: "100%", l: "मोफत सेवा" },
        ].map((s) => (
          <div key={s.l} className="glass rounded-2xl p-3 text-center">
            <div className="text-xs font-bold text-emerald-400">{s.v}</div>
            <div className="text-[10px] text-zinc-500">{s.l}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
