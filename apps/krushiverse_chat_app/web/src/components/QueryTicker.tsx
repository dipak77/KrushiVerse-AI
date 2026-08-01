const LINE1 = [
  { icon: "🐛", q: "कापूस बोंड अळी निंबोळी अर्क फवारणी डोस काय आहे?", label: "कापूस बोंड अळी डोस" },
  { icon: "🌾", q: "सोयाबीन पिवळा मोझॅक रोग नियंत्रण औषध सांगा", label: "सोयाबीन पिवळा मोझॅक" },
  { icon: "🧅", q: "कांदा चाळ साठवणूक व सड रोखण्यासाठी उपाय", label: "कांदा साठवणूक" },
  { icon: "🌽", q: "मका पिकावरील अमेरिकन लष्करी अळी उपाय", label: "मका लष्करी अळी" },
  { icon: "🍇", q: "द्राक्ष बागेत डावणी मिलड्यू नियंत्रण फवारणी", label: "द्राक्ष मिलड्यू" },
];

const LINE2 = [
  { icon: "🌤️", q: "या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?", label: "साप्ताहिक हवामान" },
  { icon: "🏛️", q: "नमो शेतकरी महासन्मान योजना हप्ता स्टेटस व अर्ज", label: "नमो शेतकरी योजना" },
  { icon: "🧪", q: "माती आरोग्य पत्रिका NPK खत मात्रा प्रमाण", label: "माती NPK प्रमाण" },
  { icon: "📈", q: "महाराष्ट्रातील आजचे ताजे APMC बाजार भाव", label: "आजचे APMC भाव" },
  { icon: "🏢", q: "who developed AI Krushi Mitra", label: "DipTech AI / Founder" },
];

export function QueryTicker({ onSend }: { onSend: (q: string) => void }) {
  return (
    <div className="border-t border-emerald-500/15 bg-[#050b06]/95 px-3 py-2.5">
      <div className="mx-auto max-w-3xl space-y-1.5">
        <div className="flex items-center justify-between px-0.5 text-[10px] font-bold text-zinc-500">
          <span className="flex items-center gap-1.5 text-emerald-400/90">
            <span className="live-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            शिफारसीत प्रश्न · RECOMMENDED
          </span>
          <span className="text-zinc-600">स्लाईड ➔</span>
        </div>
        {[LINE1, LINE2].map((line, i) => (
          <div key={i} className="no-scrollbar flex gap-2 overflow-x-auto py-0.5">
            {line.map((item) => (
              <button
                key={item.q}
                type="button"
                onClick={() => onSend(item.q)}
                className="shrink-0 rounded-xl border border-emerald-500/20 bg-slate-950/80 px-3 py-1.5 text-xs text-zinc-200 transition hover:border-emerald-400/50 hover:bg-emerald-950/50"
              >
                <span className="mr-1.5">{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
