const PROMPTS = [
  {
    title: "Cotton bollworm spray",
    sub: "Dose & PPE guidance",
    query: "कापूस बोंड अळी नियंत्रण फवारणी डोस काय आहे?",
    icon: "🐛",
  },
  {
    title: "Weekly weather",
    sub: "Pune / district forecast",
    query: "पुणे या आठवड्याचा हवामान अंदाज काय आहे?",
    icon: "🌤",
  },
  {
    title: "Market rates",
    sub: "APMC price guidance",
    query: "कापूस आजचे बाजार भाव सांगा",
    icon: "📈",
  },
  {
    title: "Govt schemes",
    sub: "Namo / PM-Kisan steps",
    query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?",
    icon: "🏛",
  },
];

export function Overview({
  onPrompt,
  userName,
}: {
  onPrompt: (q: string) => void;
  userName?: string;
}) {
  const first = userName?.split(" ")[0] || "there";
  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center px-4 py-12">
      <div className="mb-2 text-center">
        <h1 className="font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">
          Hello, {first}
        </h1>
        <p className="mt-2 text-base text-zinc-500">How can I help your farm today?</p>
      </div>

      <div className="mt-12 grid w-full grid-cols-1 gap-3 sm:grid-cols-2">
        {PROMPTS.map((p) => (
          <button
            key={p.title}
            type="button"
            onClick={() => onPrompt(p.query)}
            className="group rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4 text-left transition hover:border-white/15 hover:bg-white/[0.06]"
          >
            <div className="mb-3 text-xl opacity-90">{p.icon}</div>
            <div className="text-sm font-medium text-zinc-100 group-hover:text-white">{p.title}</div>
            <div className="mt-1 text-xs text-zinc-500">{p.sub}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
