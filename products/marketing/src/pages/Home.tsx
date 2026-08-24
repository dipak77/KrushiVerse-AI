import { useState, useEffect, useRef } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import type { PageId } from "../data/content";
import { useI18n } from "../i18n/context";
import { NeoAnimatedQR } from "../components/NeoAnimatedQR";

const VISION_DEMO_CROPS = [
  {
    id: "cotton",
    name: "कापूस (Bt Cotton)",
    icon: "🌰",
    organ: "Boll",
    organConf: 96,
    disease: "Pink Bollworm",
    diseaseMarathi: "गुलाबी बोंड अळी",
    diseaseEn: "Pectinophora gossypiella",
    severity: 14.2,
    severityLabel: "मध्यम",
    severityLevel: "moderate",
    confidence: 98.4,
    route: "Fast Specialist Path",
    routeDetails: "28ms · ₹0 Cost",
    symptoms: "बोंडावर सूक्ष्म छिद्र, आतील गाभ्यात गुलाबी अळीचा प्रादुर्भाव व लिंटचे नुकसान.",
    cibrcSpray: "Emamectin Benzoate 5% SG @ 4g / 10L",
    altSpray: "Profenofos 50% EC @ 30ml / 15L पंप",
    phi: "14 दिवस",
    rei: "24 तास",
    accent: "#84cc16",
  },
  {
    id: "tomato",
    name: "टोमॅटो (Tomato)",
    icon: "🍅",
    organ: "Leaf",
    organConf: 99,
    disease: "Early Blight",
    diseaseMarathi: "अल्टरनेरिया करपा",
    diseaseEn: "Alternaria solani",
    severity: 6.8,
    severityLabel: "प्राथमिक",
    severityLevel: "early",
    confidence: 97.8,
    route: "Fast Specialist Path",
    routeDetails: "31ms · ₹0 Cost",
    symptoms: "पानांवर गोलाकार गडद तपकिरी ते काळे चक्राकार डाग (Target spot).",
    cibrcSpray: "Mancozeb 75% WP @ 2.5g/L",
    altSpray: "Azoxystrobin 18.2% + Difenoconazole 11.4% SC @ 1ml/L",
    phi: "7 दिवस",
    rei: "24 तास",
    accent: "#f43f5e",
  },
  {
    id: "pomegranate",
    name: "डाळिंब (Pomegranate)",
    icon: "🍎",
    organ: "Fruit & Leaf",
    organConf: 95,
    disease: "Bacterial Blight",
    diseaseMarathi: "तेल्या रोग",
    diseaseEn: "Xanthomonas axonopodis",
    severity: 11.5,
    severityLabel: "कृती आवश्यक",
    severityLevel: "actionable",
    confidence: 96.5,
    route: "Gemini 2.0 VLM Escalation",
    routeDetails: "810ms · VLM Routed",
    symptoms: "फळावर 'L' / 'Y' आकाराचे काळे तेलकट त्रिकोणी डाग व भेगा.",
    cibrcSpray: "Streptocycline @ 0.5g/L",
    altSpray: "Copper Hydroxide 53.8% DF @ 2g/L पाणी",
    phi: "21 दिवस",
    rei: "48 तास",
    accent: "#f59e0b",
  },
  {
    id: "soybean",
    name: "सोयाबीन (Soybean)",
    icon: "🫘",
    organ: "Leaf",
    organConf: 98,
    disease: "Yellow Mosaic Virus",
    diseaseMarathi: "पिवळा मोझॅक",
    diseaseEn: "MYMIV",
    severity: 22.0,
    severityLabel: "तीव्र",
    severityLevel: "high",
    confidence: 99.2,
    route: "Fast Specialist Path",
    routeDetails: "22ms · ₹0 Cost",
    symptoms: "पानांच्या शिरा हिरव्या राहून उर्वरित भाग चमकदार पिवळा.",
    cibrcSpray: "Thiamethoxam 25% WG @ 4g / 15L",
    altSpray: "5% निंबोळी अर्क",
    phi: "14 दिवस",
    rei: "24 तास",
    accent: "#eab308",
  },
];

const SAMPLE_VOICE_QUERIES = [
  {
    q: "कपाशीवरील बोंड अळीसाठी कोणती फवारणी करावी?",
    crop: "कापूस",
    ans: "गुलाबी बोंड अळीसाठी इमामेक्टिन बेंझोएट 5% SG (4 ग्रॅम/10 लिटर) फवारा. शेतात फेरोमोन ट्रॅप लावा.",
    duration: 8,
  },
  {
    q: "आजचा लासलगाव कांदा बाजारभाव काय आहे?",
    crop: "कांदा",
    ans: "लासलगाव APMC मध्ये कांदा सरासरी भाव ₹2,450 प्रति क्विंटल (कमाल ₹2,820, आवक 18,500 क्विंटल).",
    duration: 7,
  },
  {
    q: "सोयाबीन पिवळा पडत आहे काय करावे?",
    crop: "सोयाबीन",
    ans: "हा पिवळा मोझॅक असू शकतो. पांढऱ्या माशीच्या नियंत्रणासाठी थायामेथोक्साम 25% WG फवारा.",
    duration: 6,
  },
  {
    q: "उद्या नाशिकमध्ये फवारणीसाठी हवामान अनुकूल आहे का?",
    crop: "हवामान",
    ans: "होय! पुढील 48 तासांत पावसाची शक्यता 0%. दुपारी 4:30 ते 6:30 दरम्यान फवारणीसाठी 100% अनुकूल.",
    duration: 9,
  },
];

const TICKER_ITEMS = [
  { crop: "सोयाबीन", location: "लातूर", price: "₹4,850", change: "+2.3%", trend: "up" },
  { crop: "कापूस", location: "जळगाव", price: "₹7,120", change: "+1.1%", trend: "up" },
  { crop: "कांदा", location: "लासलगाव", price: "₹2,450", change: "-0.8%", trend: "down" },
  { crop: "ऊस", location: "कोल्हापूर", price: "₹3,150", change: "+0.5%", trend: "up" },
  { crop: "डाळिंब", location: "सोलापूर", price: "₹8,400", change: "+3.2%", trend: "up" },
  { crop: "द्राक्ष", location: "नाशिक", price: "₹6,800", change: "+1.8%", trend: "up" },
];

export function Home({ onNavigate }: { onNavigate: (id: PageId, slug?: string) => void }) {
  const { t } = useI18n();
  const h: any = t.home;
  const [selectedCropIndex, setSelectedCropIndex] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(false);
  const [isScanning, setIsScanning] = useState(false);
  const [activeVoiceIndex, setActiveVoiceIndex] = useState(0);
  const [isPlayingVoice, setIsPlayingVoice] = useState(false);
  const [voiceProgress, setVoiceProgress] = useState(0);
  const [acreage, setAcreage] = useState(5);
  const [mousePosition, setMousePosition] = useState({ x: 0, y: 0 });

  const selectedCrop = VISION_DEMO_CROPS[selectedCropIndex];
  const selectedVoice = SAMPLE_VOICE_QUERIES[activeVoiceIndex];
  const savings = acreage * 4200;

  // Parallax mouse tracking for hero
  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      setMousePosition({
        x: (e.clientX / window.innerWidth - 0.5) * 20,
        y: (e.clientY / window.innerHeight - 0.5) * 20,
      });
    };
    window.addEventListener("mousemove", handleMouseMove);
    return () => window.removeEventListener("mousemove", handleMouseMove);
  }, []);

  // Voice playback progress
  useEffect(() => {
    if (isPlayingVoice) {
      setVoiceProgress(0);
      const interval = setInterval(() => {
        setVoiceProgress((prev) => {
          if (prev >= 100) {
            setIsPlayingVoice(false);
            clearInterval(interval);
            return 0;
          }
          return prev + 100 / (selectedVoice.duration * 10);
        });
      }, 100);
      return () => clearInterval(interval);
    }
  }, [isPlayingVoice, selectedVoice.duration]);

  const handleCropSelect = (idx: number) => {
    setSelectedCropIndex(idx);
    setIsScanning(true);
    setTimeout(() => setIsScanning(false), 1800);
  };

  const handleVoicePlay = (idx: number) => {
    setActiveVoiceIndex(idx);
    setIsPlayingVoice(true);
  };

  return (
    <div className="relative overflow-hidden bg-[#030706] min-h-screen font-sans antialiased">
      {/* ═══ PREMIUM AMBIENT LIGHTING SYSTEM ═══ */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div
          className="absolute top-[-20%] left-[-10%] h-[800px] w-[800px] rounded-full opacity-[0.08]"
          style={{
            background: "radial-gradient(circle, #10b981 0%, transparent 70%)",
            transform: `translate(${mousePosition.x * 0.5}px, ${mousePosition.y * 0.5}px)`,
            transition: "transform 0.3s ease-out",
          }}
        />
        <div
          className="absolute top-[30%] right-[-10%] h-[700px] w-[700px] rounded-full opacity-[0.06]"
          style={{
            background: "radial-gradient(circle, #84cc16 0%, transparent 70%)",
            transform: `translate(${mousePosition.x * -0.3}px, ${mousePosition.y * -0.3}px)`,
            transition: "transform 0.3s ease-out",
          }}
        />
        <div
          className="absolute bottom-[-10%] left-[30%] h-[600px] w-[600px] rounded-full opacity-[0.04]"
          style={{
            background: "radial-gradient(circle, #06b6d4 0%, transparent 70%)",
          }}
        />
      </div>

      {/* Premium grain texture overlay */}
      <div
        className="pointer-events-none fixed inset-0 opacity-[0.015]"
        style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)'/%3E%3C/svg%3E")`,
        }}
      />

      {/* ═══ 1. LIVE APMC MANDI TICKER BAR ═══ */}
      <div className="relative z-50 border-b border-white/[0.06] bg-black/60 backdrop-blur-xl">
        <div className="mx-auto max-w-[1400px] px-6">
          <div className="marquee relative overflow-hidden py-3">
            {/* Gradient masks */}
            <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-20 bg-gradient-to-r from-black to-transparent" />
            <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-20 bg-gradient-to-l from-black to-transparent" />

            <div className="marquee-track flex gap-12">
              {[...TICKER_ITEMS, ...TICKER_ITEMS, ...TICKER_ITEMS].map((it: any, i: number) => (
                <div
                  key={i}
                  className="flex shrink-0 items-center gap-3"
                >
                  <div className="flex items-center gap-2">
                    <span className="relative flex h-2 w-2">
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                      <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
                    </span>
                    <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-emerald-400">
                      Live
                    </span>
                  </div>
                  <span className="font-medium text-[13px] text-white">
                    {it.crop}
                  </span>
                  <span className="font-mono text-[11px] text-zinc-500">
                    {it.location}
                  </span>
                  <span className="font-mono text-[13px] font-semibold text-zinc-200">
                    {it.price}
                  </span>
                  <span
                    className={`flex items-center gap-0.5 font-mono text-[11px] font-bold ${it.trend === "up" ? "text-emerald-400" : "text-rose-400"
                      }`}
                  >
                    {it.trend === "up" ? "↑" : "↓"} {it.change}
                  </span>
                  <span className="text-zinc-800">·</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ═══ 2. HERO SECTION ═══ */}
      <section className="relative overflow-hidden pt-6 pb-16 sm:pt-8 sm:pb-24 lg:pt-10 lg:pb-28">
        <div className="mx-auto max-w-[1400px] px-6 lg:px-8">
          <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">

            {/* Left: Hero Content */}
            <div className="relative lg:col-span-6">
              {/* Premium badge */}
              <div className="inline-flex items-center gap-3 rounded-full border border-emerald-500/20 bg-gradient-to-r from-emerald-500/[0.08] to-lime-500/[0.05] px-4 py-1.5 backdrop-blur-md">
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#D6FF3A] opacity-75" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-[#D6FF3A]" />
                </span>
                <span className="font-mono text-[11px] font-bold uppercase tracking-[0.15em] text-white">
                  AI Krushi Mitra V2.0
                </span>
                <span className="h-3 w-px bg-white/20" />
                <span className="font-mono text-[11px] font-medium text-[#D6FF3A]">
                  18.12M Edge SLM
                </span>
                <span className="h-3 w-px bg-white/20" />
                <span className="text-[11px] text-zinc-400">
                  12k+ शेतकरी
                </span>
              </div>

              {/* Main headline */}
              <h1 className="mt-5 sm:mt-6">
                <span className="block text-[clamp(2.5rem,6vw,4.5rem)] font-bold leading-[0.95] tracking-tight text-white">
                  <span className="bg-gradient-to-br from-white via-white to-zinc-400 bg-clip-text text-transparent">
                    {COMPANY.product}
                  </span>
                </span>
                <span className="mt-4 block text-[clamp(1.75rem,4vw,2.75rem)] font-bold leading-tight tracking-tight">
                  <span className="bg-gradient-to-r from-emerald-300 via-[#D6FF3A] to-lime-300 bg-clip-text text-transparent">
                    महाराष्ट्रातील शेतकऱ्यांचे
                  </span>
                  <br />
                  <span className="text-white">विश्वासू AI साथीदार</span>
                </span>
              </h1>

              {/* Description */}
              <p className="mt-6 max-w-lg text-[17px] leading-relaxed text-zinc-400">
                पिकावरील रोग ओळखणे, बाजारभाव, हवामान आणि अचूक फवारणी सल्ला —{" "}
                <span className="text-white">100% मराठीत</span> आणि थेट शेतावर ऑफलाइन.
              </p>

              {/* Trust badge */}
              <div className="mt-4 inline-flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/[0.06] px-3 py-1.5">
                <svg className="h-4 w-4 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M2.166 4.999A11.954 11.954 0 0010 1.944 11.954 11.954 0 0017.834 5c.11.65.166 1.32.166 2.001 0 5.225-3.34 9.67-8 11.317C5.34 16.67 2 12.225 2 7c0-.682.057-1.35.166-2.001zm11.541 3.708a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                </svg>
                <span className="font-mono text-[12px] font-semibold text-emerald-300">
                  ICAR · CIBRC प्रमाणित · Zero Hallucination
                </span>
              </div>

              {/* CTAs */}
              <div className="mt-10 flex flex-col gap-4 sm:flex-row sm:items-center">
                <a
                  href={CHAT_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full bg-gradient-to-r from-emerald-400 to-lime-300 px-8 py-4 text-[15px] font-bold text-black shadow-[0_0_40px_rgba(132,204,22,0.3)] transition-all hover:shadow-[0_0_60px_rgba(132,204,22,0.5)]"
                >
                  <span className="relative z-10">AI Krushi Mitra मोफत वापरा</span>
                  <svg className="relative z-10 h-5 w-5 transition-transform group-hover:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" />
                  </svg>
                  <div className="absolute inset-0 -translate-x-full bg-gradient-to-r from-lime-300 to-emerald-400 transition-transform duration-500 group-hover:translate-x-0" />
                </a>

                <a
                  href="#vision-demo"
                  className="group inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.03] px-7 py-4 text-[15px] font-semibold text-zinc-200 backdrop-blur-md transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] hover:text-white"
                >
                  <span className="text-lg">🔬</span>
                  <span>Vision AI V2 चाचणी</span>
                  <span className="ml-1 text-emerald-400 transition-transform group-hover:translate-y-0.5">↓</span>
                </a>
              </div>

              {/* Quick trust pills */}
              <div className="mt-8 flex flex-wrap items-center gap-2.5">
                {[
                  { icon: "⚡", text: "20ms Edge SLM", color: "lime" },
                  { icon: "🎙️", text: "मराठी व्हॉईस", color: "emerald" },
                  { icon: "📱", text: "WhatsApp बॉट", color: "cyan" },
                  { icon: "📶", text: "ऑफलाइन मोड", color: "purple" },
                ].map((pill) => (
                  <span
                    key={pill.text}
                    className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.02] px-3 py-1.5 text-[12px] text-zinc-400 backdrop-blur-sm"
                  >
                    <span>{pill.icon}</span>
                    <span>{pill.text}</span>
                  </span>
                ))}
              </div>

              {/* Metrics */}
              <div className="mt-12 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {[
                  { icon: "🌾", value: "98.4%", label: "Vision अचूकता", accent: "emerald" },
                  { icon: "⚡", value: "<50ms", label: "अतिजलद निकाल", accent: "lime" },
                  { icon: "🧑‍🌾", value: "12,000+", label: "सक्रिय शेतकरी", accent: "cyan" },
                  { icon: "💰", value: "₹4,200", label: "एकर बचत", accent: "amber" },
                ].map((s) => (
                  <div
                    key={s.label}
                    className="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-5 backdrop-blur-md transition-all hover:border-white/[0.12] hover:from-white/[0.06]"
                  >
                    <div className="absolute -right-6 -top-6 h-16 w-16 rounded-full bg-gradient-to-br from-emerald-500/20 to-transparent opacity-0 blur-xl transition-opacity group-hover:opacity-100" />
                    <div className="text-2xl">{s.icon}</div>
                    <div className="mt-2 font-mono text-2xl font-bold tracking-tight text-white">
                      {s.value}
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-500">{s.label}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Right: INTERACTIVE VISION V2 PLAYGROUND */}
            <div id="vision-demo" className="relative lg:col-span-6">
              {/* Decorative glow behind terminal */}
              <div
                className="absolute -inset-8 rounded-[3rem] opacity-50 blur-3xl"
                style={{
                  background: `radial-gradient(circle at center, ${selectedCrop.accent}22, transparent 70%)`,
                  transition: "background 0.5s ease",
                }}
              />

              {/* Terminal container */}
              <div className="relative overflow-hidden rounded-[2rem] border border-white/[0.08] bg-gradient-to-b from-[#0a0f0b] to-[#040604] p-1 shadow-[0_40px_80px_-20px_rgba(0,0,0,0.8)]">
                {/* Inner border glow */}
                <div className="absolute inset-0 rounded-[2rem] bg-gradient-to-b from-white/[0.05] to-transparent pointer-events-none" />

                <div className="relative rounded-[1.75rem] bg-[#060907] p-5">
                  {/* Header bar */}
                  <div className="flex items-center justify-between border-b border-white/[0.06] pb-4">
                    <div className="flex items-center gap-3">
                      {/* Window controls */}
                      <div className="flex items-center gap-1.5">
                        <div className="h-3 w-3 rounded-full bg-rose-500/80" />
                        <div className="h-3 w-3 rounded-full bg-amber-500/80" />
                        <div className="h-3 w-3 rounded-full bg-emerald-500/80" />
                      </div>
                      <div className="ml-3 flex items-center gap-2">
                        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-emerald-400 to-lime-300 text-[14px] shadow-lg shadow-emerald-500/20">
                          🔬
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-[13px] font-bold text-white">
                              Vision Intelligence
                            </span>
                            <span className="rounded-full bg-[#D6FF3A] px-1.5 py-0.5 text-[8px] font-black uppercase tracking-wider text-black">
                              Live
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                            <span className="font-mono text-[10px] text-emerald-400/80">
                              Multi-Organ Localizer · V2
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>

                    <button
                      onClick={() => setShowHeatmap(!showHeatmap)}
                      className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[11px] font-semibold border transition-all ${showHeatmap
                        ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
                        : "border-white/[0.08] bg-white/[0.03] text-zinc-400 hover:bg-white/[0.06] hover:text-white"
                        }`}
                    >
                      <span>{showHeatmap ? "🔥" : "🧠"}</span>
                      <span>Grad-CAM</span>
                    </button>
                  </div>

                  {/* Crop switcher */}
                  <div className="mt-4 flex gap-1.5 overflow-x-auto pb-1 no-scrollbar">
                    {VISION_DEMO_CROPS.map((crop, idx) => (
                      <button
                        key={crop.id}
                        onClick={() => handleCropSelect(idx)}
                        className={`relative shrink-0 flex items-center gap-2 rounded-xl px-4 py-2 text-[12px] font-semibold transition-all ${selectedCropIndex === idx
                          ? "bg-white text-black shadow-lg"
                          : "border border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-200"
                          }`}
                      >
                        <span className="text-[14px]">{crop.icon}</span>
                        <span>{crop.name.split(" ")[0]}</span>
                        {selectedCropIndex === idx && (
                          <span className="absolute inset-x-0 -bottom-px h-0.5 bg-gradient-to-r from-emerald-400 to-lime-300" />
                        )}
                      </button>
                    ))}
                  </div>

                  {/* Scan viewport */}
                  <div className="relative mt-4 overflow-hidden rounded-2xl border border-white/[0.08] bg-black/50">
                    {/* Scanning laser */}
                    {isScanning && (
                      <>
                        <div className="absolute inset-x-0 top-0 z-20 h-0.5 bg-gradient-to-r from-transparent via-emerald-400 to-transparent animate-scan-line" />
                        <div className="absolute inset-0 z-10 bg-gradient-to-b from-emerald-500/10 via-transparent to-transparent animate-pulse" />
                      </>
                    )}

                    {/* Simulated crop image area */}
                    <div
                      className="relative flex min-h-[220px] flex-col justify-between p-5 transition-all duration-500"
                      style={{
                        background: `linear-gradient(135deg, ${selectedCrop.accent}18, transparent 60%), linear-gradient(to bottom, #0a120c, #060907)`,
                      }}
                    >
                      {/* Heatmap overlay */}
                      {showHeatmap && (
                        <div className="absolute inset-0 flex items-center justify-center">
                          <div
                            className="h-32 w-32 rounded-full animate-pulse"
                            style={{
                              background: `radial-gradient(circle, ${selectedCrop.accent}80, ${selectedCrop.accent}40 40%, transparent 70%)`,
                            }}
                          />
                          <div className="absolute font-mono text-[10px] text-white/80">
                            BBOX: [{(Math.random() * 100).toFixed(0)}, {(Math.random() * 100).toFixed(0)}, {(Math.random() * 100 + 100).toFixed(0)}, {(Math.random() * 100 + 100).toFixed(0)}]
                          </div>
                        </div>
                      )}

                      {/* Top badges */}
                      <div className="relative z-10 flex items-start justify-between">
                        <div className="flex items-center gap-2">
                          <span className="rounded-lg border border-white/10 bg-black/60 px-2.5 py-1 font-mono text-[10px] text-emerald-300 backdrop-blur-md">
                            {selectedCrop.organ} · {selectedCrop.organConf}%
                          </span>
                          <span
                            className={`rounded-lg border px-2.5 py-1 font-mono text-[10px] backdrop-blur-md ${selectedCrop.severityLevel === "early"
                              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                              : selectedCrop.severityLevel === "moderate"
                                ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                                : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                              }`}
                          >
                            {selectedCrop.severity}% · {selectedCrop.severityLabel}
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 backdrop-blur-md">
                          <svg className="h-3 w-3 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
                            <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                          </svg>
                          <span className="font-mono text-[11px] font-bold text-emerald-300">
                            {selectedCrop.confidence}%
                          </span>
                        </div>
                      </div>

                      {/* Diagnosis result */}
                      <div className="relative z-10 mt-auto">
                        <div className="flex items-center gap-2 font-mono text-[10px] text-zinc-500">
                          <span className="inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
                          <span>{selectedCrop.route}</span>
                          <span className="text-zinc-700">·</span>
                          <span>{selectedCrop.routeDetails}</span>
                        </div>
                        <div className="mt-1.5 flex items-center gap-2">
                          <h3 className="text-lg font-bold text-white">{selectedCrop.disease}</h3>
                        </div>
                        <div className="text-[12px] text-zinc-400">{selectedCrop.diseaseEn}</div>
                        <p className="mt-2 text-[12px] leading-relaxed text-zinc-400 line-clamp-2">
                          {selectedCrop.symptoms}
                        </p>
                      </div>
                    </div>

                    {/* IPM Prescription Card */}
                    <div className="border-t border-white/[0.06] bg-gradient-to-b from-emerald-950/30 to-transparent p-5">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500/15 text-[12px]">
                            💊
                          </div>
                          <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                            ICAR-CIBRC Prescription
                          </span>
                        </div>
                        <div className="flex items-center gap-3 font-mono text-[10px] text-zinc-500">
                          <span className="flex items-center gap-1">
                            <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                            PHI: {selectedCrop.phi}
                          </span>
                          <span className="flex items-center gap-1">
                            <span className="h-1.5 w-1.5 rounded-full bg-rose-400" />
                            REI: {selectedCrop.rei}
                          </span>
                        </div>
                      </div>
                      <div className="mt-3 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] p-3.5">
                        <div className="text-[13px] font-semibold text-white">
                          {selectedCrop.cibrcSpray}
                        </div>
                        <div className="mt-1 text-[11px] text-zinc-400">
                          किंवा: {selectedCrop.altSpray}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="mt-4 flex items-center gap-3">
                    <button
                      onClick={() => handleCropSelect(selectedCropIndex)}
                      className="flex flex-1 items-center justify-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] py-3 text-[13px] font-semibold text-zinc-300 transition-all hover:border-white/[0.16] hover:bg-white/[0.06] hover:text-white"
                    >
                      <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                      </svg>
                      पुन्हा स्कॅन करा
                    </button>
                    <a
                      href={CHAT_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="group relative flex flex-1 items-center justify-center gap-2 overflow-hidden rounded-xl bg-gradient-to-r from-[#D6FF3A] to-emerald-300 py-3 text-[13px] font-bold text-black shadow-lg shadow-[#D6FF3A]/20 transition-all hover:shadow-[#D6FF3A]/40"
                    >
                      <span className="relative z-10">तुमचा फोटो पाठवा</span>
                      <svg className="relative z-10 h-4 w-4 transition-transform group-hover:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M17 8l4 4m0 0l-4 4m4-4H3" />
                      </svg>
                    </a>
                  </div>
                </div>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* ═══ 3. VOICE ASSISTANT DEMO ═══ */}
      <section className="relative border-y border-white/[0.06] bg-gradient-to-b from-black/40 via-[#050a07] to-black/40 py-20 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-6">
          <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-16">

            {/* Left */}
            <div className="lg:col-span-5">
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/[0.06] px-4 py-1.5">
                <span className="text-[14px]">🎙️</span>
                <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                  Voice Intelligence
                </span>
              </div>

              <h2 className="mt-5 text-[clamp(2rem,4vw,3rem)] font-bold leading-tight tracking-tight text-white">
                टायपिंगची गरज नाही,
                <br />
                <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                  थेट मराठीत बोला
                </span>
              </h2>

              <p className="mt-5 text-[16px] leading-relaxed text-zinc-400">
                महाराष्ट्रातील ग्रामीण बोलीभाषा, पिकांची स्थानिक नावे आणि कीड-रोगांचे उच्चार अचूक ओळखून तात्काळ उत्तर.
              </p>

              {/* Dialect badges */}
              <div className="mt-6 flex flex-wrap gap-2">
                {["खानदेशी", "मराठवाडी", "पश्चिम महाराष्ट्र", "विदर्भ", "कोकण"].map((dialect) => (
                  <span
                    key={dialect}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-1.5 text-[11px] text-zinc-300"
                  >
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                    {dialect}
                  </span>
                ))}
              </div>

              {/* Audio waveform visualization */}
              <div className="mt-10 flex items-center gap-1 h-16">
                {Array.from({ length: 32 }).map((_, i) => (
                  <div
                    key={i}
                    className="flex-1 rounded-full bg-gradient-to-t from-emerald-500/40 to-emerald-400"
                    style={{
                      height: `${20 + Math.sin(i * 0.5) * 30 + Math.random() * 20}%`,
                      animation: `waveform 1.5s ease-in-out ${i * 0.05}s infinite alternate`,
                    }}
                  />
                ))}
              </div>
            </div>

            {/* Right: Interactive voice demo */}
            <div className="lg:col-span-7">
              <div className="relative overflow-hidden rounded-3xl border border-white/[0.06] bg-gradient-to-b from-white/[0.03] to-transparent p-6 backdrop-blur-md">
                {/* Subtle glow */}
                <div className="absolute -inset-px rounded-3xl bg-gradient-to-b from-emerald-500/10 via-transparent to-transparent pointer-events-none opacity-50" />

                <div className="relative">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                    खालीलपैकी प्रश्न निवडा · AI उत्तर ऐका
                  </div>

                  {/* Voice queries grid */}
                  <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                    {SAMPLE_VOICE_QUERIES.map((vq, idx) => (
                      <button
                        key={idx}
                        onClick={() => handleVoicePlay(idx)}
                        className={`group relative flex items-start gap-3 rounded-2xl border p-4 text-left transition-all ${activeVoiceIndex === idx && isPlayingVoice
                          ? "border-[#D6FF3A]/40 bg-[#D6FF3A]/[0.06]"
                          : "border-white/[0.06] bg-white/[0.02] hover:border-white/[0.12] hover:bg-white/[0.04]"
                          }`}
                      >
                        <div
                          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-[14px] transition-all ${activeVoiceIndex === idx && isPlayingVoice
                            ? "bg-[#D6FF3A] text-black"
                            : "bg-white/[0.06] text-zinc-400 group-hover:bg-white/[0.1] group-hover:text-white"
                            }`}
                        >
                          {activeVoiceIndex === idx && isPlayingVoice ? "🔊" : "🎤"}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="text-[13px] font-medium leading-snug text-zinc-200 line-clamp-2">
                            {vq.q}
                          </div>
                          <div className="mt-1.5 flex items-center gap-2">
                            <span className="rounded-md bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[9px] font-bold text-emerald-400">
                              {vq.crop}
                            </span>
                            <span className="font-mono text-[10px] text-zinc-600">
                              {vq.duration}s
                            </span>
                          </div>
                        </div>
                      </button>
                    ))}
                  </div>

                  {/* Audio response card */}
                  <div className="mt-4 overflow-hidden rounded-2xl border border-white/[0.08] bg-black/40">
                    {/* Player header */}
                    <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        <button
                          onClick={() => handleVoicePlay(activeVoiceIndex)}
                          className={`flex h-11 w-11 items-center justify-center rounded-full transition-all ${isPlayingVoice
                            ? "bg-[#D6FF3A] text-black shadow-lg shadow-[#D6FF3A]/30"
                            : "bg-white/[0.08] text-white hover:bg-white/[0.12]"
                            }`}
                        >
                          {isPlayingVoice ? (
                            <svg className="h-5 w-5" fill="currentColor" viewBox="0 0 20 20">
                              <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zM7 8a1 1 0 012 0v4a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v4a1 1 0 102 0V8a1 1 0 00-1-1z" clipRule="evenodd" />
                            </svg>
                          ) : (
                            <svg className="h-5 w-5 ml-0.5" fill="currentColor" viewBox="0 0 20 20">
                              <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" />
                            </svg>
                          )}
                        </button>
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-[13px] font-bold text-white">
                              AI Krushi Mitra Voice
                            </span>
                            {isPlayingVoice && (
                              <span className="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5">
                                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                                <span className="font-mono text-[9px] font-bold text-emerald-400">
                                  बोलत आहे
                                </span>
                              </span>
                            )}
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-zinc-500">
                            Neural Marathi TTS · {selectedVoice.duration}s
                          </div>
                        </div>
                      </div>

                      {/* Equalizer */}
                      <div className="flex items-end gap-0.5 h-8">
                        {Array.from({ length: 5 }).map((_, i) => (
                          <div
                            key={i}
                            className={`w-1 rounded-full transition-all ${isPlayingVoice ? "bg-emerald-400" : "bg-zinc-700"
                              }`}
                            style={{
                              height: isPlayingVoice ? `${30 + Math.sin(Date.now() / 200 + i) * 20}%` : "20%",
                              animation: isPlayingVoice ? `eq-bar 0.8s ease-in-out ${i * 0.1}s infinite alternate` : "none",
                            }}
                          />
                        ))}
                      </div>
                    </div>

                    {/* Progress bar */}
                    <div className="h-0.5 w-full bg-zinc-800">
                      <div
                        className="h-full bg-gradient-to-r from-emerald-400 to-lime-300 transition-all duration-100"
                        style={{ width: `${voiceProgress}%` }}
                      />
                    </div>

                    {/* Response text */}
                    <div className="p-5">
                      <p className="text-[14px] leading-relaxed text-zinc-300">
                        <span className="text-emerald-400">"</span>
                        {selectedVoice.ans}
                        <span className="text-emerald-400">"</span>
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* ═══ 4. ROI CALCULATOR ═══ */}
      <section className="relative py-20 sm:py-28">
        <div className="mx-auto max-w-[1100px] px-6">
          <div className="text-center">
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-500/20 bg-amber-500/[0.06] px-4 py-1.5">
              <span className="text-[14px]">💰</span>
              <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-amber-400">
                ROI Calculator
              </span>
            </div>
            <h2 className="mt-5 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
              अनावश्यक फवारणी खर्च{" "}
              <span className="bg-gradient-to-r from-amber-300 to-orange-300 bg-clip-text text-transparent">
                वाचवा
              </span>
            </h2>
            <p className="mt-4 text-[16px] text-zinc-400">
              अचूक रोग निदान आणि वेळेवर फवारणीमुळे शेतकऱ्यांचे सरासरी{" "}
              <span className="font-mono font-bold text-amber-300">₹4,200</span> प्रति एकर वाचतात.
            </p>
          </div>

          <div className="relative mt-12 overflow-hidden rounded-3xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-8 backdrop-blur-md sm:p-10">
            {/* Decorative gradient */}
            <div className="absolute -right-20 -top-20 h-60 w-60 rounded-full bg-amber-500/10 blur-3xl" />
            <div className="absolute -left-20 -bottom-20 h-60 w-60 rounded-full bg-emerald-500/10 blur-3xl" />

            <div className="relative grid items-center gap-10 lg:grid-cols-12">
              {/* Slider */}
              <div className="lg:col-span-6">
                <label className="block text-[14px] font-medium text-zinc-300">
                  तुमचे शेत क्षेत्र (एकर)
                </label>
                <div className="mt-4 flex items-baseline gap-3">
                  <span className="font-mono text-5xl font-bold text-white tabular-nums">
                    {acreage}
                  </span>
                  <span className="text-[16px] text-zinc-500">एकर</span>
                </div>

                {/* Premium slider */}
                <div className="mt-6 relative">
                  <input
                    type="range"
                    min="1"
                    max="50"
                    value={acreage}
                    onChange={(e) => setAcreage(Number(e.target.value))}
                    className="premium-slider w-full"
                  />
                  <div className="mt-3 flex justify-between font-mono text-[10px] text-zinc-600">
                    <span>1</span>
                    <span>10</span>
                    <span>25</span>
                    <span>50</span>
                  </div>
                </div>

                {/* Savings breakdown */}
                <div className="mt-6 space-y-2.5">
                  <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-black/30 px-4 py-3">
                    <span className="text-[12px] text-zinc-400">एकर बचत दर</span>
                    <span className="font-mono text-[13px] font-semibold text-emerald-300">
                      ₹4,200
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-black/30 px-4 py-3">
                    <span className="text-[12px] text-zinc-400">एकूण बचत</span>
                    <span className="font-mono text-[13px] font-bold text-white">
                      ₹{savings.toLocaleString("en-IN")}
                    </span>
                  </div>
                </div>
              </div>

              {/* Results cards */}
              <div className="lg:col-span-6">
                <div className="grid gap-4">
                  {/* Main savings card */}
                  <div className="group relative overflow-hidden rounded-2xl border border-emerald-500/20 bg-gradient-to-br from-emerald-500/[0.08] to-transparent p-6">
                    <div className="absolute -right-10 -top-10 h-32 w-32 rounded-full bg-emerald-500/20 blur-2xl transition-all group-hover:scale-110" />
                    <div className="relative">
                      <div className="flex items-center gap-2">
                        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/15 text-[14px]">
                          💰
                        </div>
                        <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                          हंगामातील बचत
                        </span>
                      </div>
                      <div className="mt-4">
                        <span className="font-mono text-[15px] text-zinc-500">₹</span>
                        <span className="ml-1 font-mono text-4xl font-black tracking-tight text-emerald-300 sm:text-5xl tabular-nums">
                          {savings.toLocaleString("en-IN")}
                        </span>
                      </div>
                      <div className="mt-2 text-[12px] text-emerald-400/80">
                        अनावश्यक औषध खर्च बचत
                      </div>
                    </div>
                  </div>

                  {/* Quality improvement */}
                  <div className="group relative overflow-hidden rounded-2xl border border-amber-500/20 bg-gradient-to-br from-amber-500/[0.06] to-transparent p-6">
                    <div className="absolute -right-10 -top-10 h-32 w-32 rounded-full bg-amber-500/20 blur-2xl transition-all group-hover:scale-110" />
                    <div className="relative">
                      <div className="flex items-center gap-2">
                        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500/15 text-[14px]">
                          📈
                        </div>
                        <span className="text-[11px] font-bold uppercase tracking-wider text-amber-400">
                          उत्पादन गुणवत्ता
                        </span>
                      </div>
                      <div className="mt-4 flex items-baseline gap-2">
                        <span className="font-mono text-4xl font-black tracking-tight text-amber-300 tabular-nums">
                          +18%
                        </span>
                        <span className="text-[14px] text-zinc-500">ते</span>
                        <span className="font-mono text-4xl font-black tracking-tight text-amber-300 tabular-nums">
                          25%
                        </span>
                      </div>
                      <div className="mt-2 text-[12px] text-amber-400/80">
                        वेळेवर किडींचा बंदोबस्त
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ═══ 5. TECH PILLARS & MISSION ═══ */}
      <section id="mission" className="relative border-y border-white/[0.06] bg-gradient-to-b from-black/50 via-[#040806] to-black/50 py-20 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-6">
          <div className="text-center">
            <span className="font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-emerald-400">
              Engineered for Bharat
            </span>
            <h2 className="mt-4 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
              भारताच्या शेतांसाठी खास बनवलेले{" "}
              <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                तंत्रज्ञान
              </span>
            </h2>
            <p className="mt-4 max-w-2xl mx-auto text-[16px] text-zinc-400">
              केवळ इंटरनेटवरील सामान्य बॉट नाही, तर ICAR आणि कृषी विज्ञान केंद्राच्या प्रत्यक्ष संशोधनावर आधारित.
            </p>
          </div>

          <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                icon: "🔬",
                title: "Vision AI V2",
                body: "Multi-organ localizer & ConvNeXt द्वारे पानांवरील, बोंडावरील व फळांवरील रोग ओळखणे.",
                stat: "98.4%",
                statLabel: "Accuracy",
                gradient: "from-emerald-500/20 to-transparent",
              },
              {
                icon: "⚡",
                title: "18.12M Edge SLM",
                body: "मोबाईलवर इंटरनेटशिवाय चालणारे हलके व अतिजलद कृषी मॉडेल.",
                stat: "20ms",
                statLabel: "Latency",
                gradient: "from-lime-500/20 to-transparent",
              },
              {
                icon: "📜",
                title: "CIBRC प्रमाणित",
                body: "रासायनिक कीटकनाशकांचे प्रति एकर व प्रति पंप अचूक प्रमाण आणि PHI/REI सुरक्षा.",
                stat: "100%",
                statLabel: "Compliant",
                gradient: "from-amber-500/20 to-transparent",
              },
              {
                icon: "📈",
                title: "APMC Live Rates",
                body: "महाराष्ट्रातील सर्व प्रमुख बाजार समित्यांचे आजचे दर, आवक आणि तेजी-मंदी अंदाज.",
                stat: "30+",
                statLabel: "Mandis",
                gradient: "from-cyan-500/20 to-transparent",
              },
            ].map((p) => (
              <div
                key={p.title}
                className="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-white/[0.02] p-6 transition-all hover:border-white/[0.12] hover:bg-white/[0.04]"
              >
                {/* Hover gradient */}
                <div className={`absolute -right-20 -top-20 h-40 w-40 rounded-full bg-gradient-to-br ${p.gradient} blur-2xl opacity-0 transition-opacity group-hover:opacity-100`} />

                <div className="relative">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/[0.08] bg-white/[0.04] text-2xl">
                    {p.icon}
                  </div>
                  <h3 className="mt-5 text-[17px] font-bold text-white">{p.title}</h3>
                  <p className="mt-2.5 text-[13px] leading-relaxed text-zinc-400">
                    {p.body}
                  </p>
                  <div className="mt-5 flex items-baseline gap-2">
                    <span className="font-mono text-2xl font-bold text-white">{p.stat}</span>
                    <span className="text-[11px] text-zinc-500">{p.statLabel}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ═══ 6. PRODUCT ECOSYSTEM ═══ */}
      <section className="relative py-20 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-6">
          <div className="flex items-end justify-between">
            <div>
              <span className="font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-emerald-400">
                Ecosystem
              </span>
              <h2 className="mt-4 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
                AI Krushi Mitra{" "}
                <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                  उत्पादन शृंखला
                </span>
              </h2>
            </div>
            <span className="hidden rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-1.5 font-mono text-[11px] text-zinc-400 sm:inline-flex">
              3 Products · Production Ready
            </span>
          </div>

          <div className="mt-10 grid gap-5 lg:grid-cols-3">
            {[
              {
                id: "chat",
                name: "AI Krushi Mitra Chat",
                badge: "Live",
                badgeColor: "emerald",
                host: "chat.aikrushimitra.in",
                summary: "शेतकऱ्यांसाठी मोफत AI चॅट व व्हॉईस असिस्टंट. फोटो पाठवा आणि तत्काळ मराठीत अचूक उपाय मिळवा.",
                points: ["कॅमेरा फोटो स्कॅन", "मराठी व्हॉईस इनपुट", "बाजारभाव व हवामान अलर्ट"],
                cta: "Chat सुरू करा",
              },
              {
                id: "vision",
                name: "KrushiVision Edge V2",
                badge: "Production V2",
                badgeColor: "lime",
                host: "core/vision/v2",
                summary: "कपाशीची बोंड अळी, डाळिंबाचा तेल्या, सोयाबीन रस्ट यांसाठी 4-Branch मल्टिमोडल AI व्हिजन इंजिन.",
                points: ["Multi-Organ Bounding Box", "Grad-CAM++ Heatmap", "Calibrated Router (₹0 Fast Path)"],
                cta: "Try Vision Demo",
              },
              {
                id: "slm",
                name: "KrushiLM 18.12M",
                badge: "Edge Ready",
                badgeColor: "amber",
                host: "models/slm-v3",
                summary: "कमी मेमरी व विना इंटरनेट चालणारे छोटे भाषा मॉडेल (Small Language Model).",
                points: ["18.12M पॅरामीटर्स", "अँड्रॉइड ऑन-डिव्हाइस", "स्थानिक मराठी ज्ञान"],
                cta: "View Specs",
              },
            ].map((prod) => (
              <article
                key={prod.id}
                className="group relative overflow-hidden rounded-3xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-7 transition-all hover:border-white/[0.12] hover:from-white/[0.06]"
              >
                {/* Decorative corner */}
                <div className="absolute -right-12 -top-12 h-40 w-40 rounded-full bg-emerald-500/5 blur-2xl transition-all group-hover:bg-emerald-500/10" />

                <div className="relative">
                  {/* Header */}
                  <div className="flex items-start justify-between">
                    <div>
                      <h3 className="text-[18px] font-bold text-white">{prod.name}</h3>
                      <p className="mt-1 font-mono text-[10px] text-zinc-600">{prod.host}</p>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-1 text-[9px] font-black uppercase tracking-wider ${prod.badgeColor === "emerald"
                        ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                        : prod.badgeColor === "lime"
                          ? "bg-[#D6FF3A]/15 text-[#D6FF3A] border border-[#D6FF3A]/30"
                          : "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                        }`}
                    >
                      {prod.badge}
                    </span>
                  </div>

                  {/* Summary */}
                  <p className="mt-4 text-[13.5px] leading-relaxed text-zinc-300">
                    {prod.summary}
                  </p>

                  {/* Features */}
                  <ul className="mt-5 space-y-2">
                    {prod.points.map((pt) => (
                      <li
                        key={pt}
                        className="flex items-center gap-2.5 rounded-xl border border-white/[0.06] bg-black/30 px-3.5 py-2.5 text-[12px] text-zinc-300"
                      >
                        <svg className="h-3.5 w-3.5 shrink-0 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
                          <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                        </svg>
                        {pt}
                      </li>
                    ))}
                  </ul>

                  {/* CTA */}
                  {prod.id === "chat" && (
                    <a
                      href={CHAT_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] py-3 text-[13px] font-semibold text-white transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08]"
                    >
                      <span>{prod.cta}</span>
                      <svg className="h-4 w-4 transition-transform group-hover:translate-x-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" />
                      </svg>
                    </a>
                  )}
                  {prod.id === "vision" && (
                    <a
                      href="#vision-demo"
                      className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] py-3 text-[13px] font-semibold text-white transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08]"
                    >
                      <span>{prod.cta}</span>
                      <span className="text-emerald-400">↓</span>
                    </a>
                  )}
                  {prod.id === "slm" && (
                    <button
                      type="button"
                      onClick={() => onNavigate("product")}
                      className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] py-3 text-[13px] font-semibold text-white transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08]"
                    >
                      <span>{prod.cta}</span>
                      <span className="text-emerald-400">→</span>
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ═══ 7. TESTIMONIALS ═══ */}
      <section className="relative border-y border-white/[0.06] bg-gradient-to-b from-black/40 via-[#050a07] to-black/40 py-20 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-6">
          <div className="text-center">
            <span className="font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-emerald-400">
              Testimonials
            </span>
            <h2 className="mt-4 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
              12,000+ शेतकऱ्यांचा{" "}
              <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                विश्वास
              </span>
            </h2>
          </div>

          <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                name: "ज्ञानेश्वर पाटील",
                meta: "कापूस शेतकरी · जळगाव",
                quote: "बोंड अळीचा सुरुवातीचा प्रादुर्भाव कॅमेरा फोटोतून 1 सेकंदात ओळखला. योग्य कीटकनाशकामुळे एकरी ₹5,000 चा खर्च वाचला.",
                lift: "₹25,000 बचत",
                liftColor: "emerald",
                avatar: "👨‍🌾",
                avatarBg: "from-amber-500/20 to-orange-500/20",
              },
              {
                name: "गणेश शिंदे",
                meta: "कांदा व द्राक्ष · लासलगाव",
                quote: "द्राक्षावरील भुरी रोगाचे वेळेवर निदान झाले आणि लासलगावचे थेट कांदा बाजारभाव रोज सकाळी मोबाईलवर मिळतात.",
                lift: "+20% उत्पादन",
                liftColor: "lime",
                avatar: "🍇",
                avatarBg: "from-purple-500/20 to-pink-500/20",
              },
              {
                name: "सुरेश चव्हाण",
                meta: "सोयाबीन शेतकरी · अकोला",
                quote: "मराठीत बोलून विचारले तरी लगेच अचूक उत्तर देते. औषधांचे योग्य प्रमाण समजल्यामुळे फवारणीचा वाया जाणारा खर्च टळला.",
                lift: "100% समाधान",
                liftColor: "cyan",
                avatar: "🌱",
                avatarBg: "from-emerald-500/20 to-teal-500/20",
              },
            ].map((tm) => (
              <div
                key={tm.name}
                className="group relative overflow-hidden rounded-3xl border border-white/[0.06] bg-white/[0.02] p-6 transition-all hover:border-white/[0.12] hover:bg-white/[0.04]"
              >
                {/* Quote decoration */}
                <svg className="absolute right-6 top-6 h-12 w-12 text-white/[0.04]" fill="currentColor" viewBox="0 0 32 32">
                  <path d="M9.352 4C4.456 7.456 1 13.12 1 19.36c0 5.088 3.072 8.064 6.624 8.064 3.36 0 5.856-2.688 5.856-5.856 0-3.168-2.208-5.472-5.088-5.472-.576 0-1.152.096-1.536.192.576-2.4 2.496-5.472 4.896-7.2L9.352 4zm16.8 0C21.256 7.456 17.8 13.12 17.8 19.36c0 5.088 3.072 8.064 6.624 8.064 3.36 0 5.856-2.688 5.856-5.856 0-3.168-2.208-5.472-5.088-5.472-.576 0-1.152.096-1.536.192.576-2.4 2.496-5.472 4.896-7.2L26.152 4z" />
                </svg>

                {/* Header */}
                <div className="relative flex items-center gap-3">
                  <div className={`flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br ${tm.avatarBg} text-xl border border-white/[0.08]`}>
                    {tm.avatar}
                  </div>
                  <div>
                    <div className="text-[14px] font-bold text-white">{tm.name}</div>
                    <div className="text-[11px] text-zinc-500">{tm.meta}</div>
                  </div>
                  <div
                    className={`ml-auto rounded-full px-2.5 py-1 text-[10px] font-bold border ${tm.liftColor === "emerald"
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                      : tm.liftColor === "lime"
                        ? "border-[#D6FF3A]/30 bg-[#D6FF3A]/10 text-[#D6FF3A]"
                        : "border-cyan-500/30 bg-cyan-500/10 text-cyan-400"
                      }`}
                  >
                    {tm.lift}
                  </div>
                </div>

                {/* Stars */}
                <div className="mt-4 flex items-center gap-0.5">
                  {[...Array(5)].map((_, i) => (
                    <svg key={i} className="h-4 w-4 text-amber-400" fill="currentColor" viewBox="0 0 20 20">
                      <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                    </svg>
                  ))}
                </div>

                {/* Quote */}
                <p className="mt-4 text-[14px] leading-relaxed text-zinc-300">
                  "{tm.quote}"
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ═══ 8. QR SCAN ═══ */}
      <section className="relative py-20 sm:py-28">
        <div className="mx-auto max-w-[1100px] px-6">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            {/* Left */}
            <div className="lg:col-span-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#D6FF3A]/20 bg-[#D6FF3A]/[0.06] px-4 py-1.5">
                <span className="text-[14px]">📱</span>
                <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#D6FF3A]">
                  Instant Access
                </span>
              </div>

              <h2 className="mt-5 text-[clamp(2rem,4vw,2.75rem)] font-bold tracking-tight text-white">
                तुमच्या मोबाईल कॅमेऱ्याने{" "}
                <span className="bg-gradient-to-r from-[#D6FF3A] to-lime-300 bg-clip-text text-transparent">
                  QR स्कॅन करा
                </span>
              </h2>

              <p className="mt-5 text-[16px] leading-relaxed text-zinc-400">
                कोणतेही ॲप इन्स्टॉल करण्याची गरज नाही. थेट मोबाईल कॅमेऱ्याने स्कॅन करा किंवा ब्राउझरमध्ये{" "}
                <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="font-mono text-emerald-400 underline decoration-emerald-400/30 hover:decoration-emerald-400">
                  chat.aikrushimitra.in
                </a>{" "}
                उघडा.
              </p>

              {/* Features */}
              <div className="mt-8 space-y-3">
                {[
                  "शून्य ॲप डाऊनलोड — थेट ब्राउझरमध्ये सुरू होते",
                  "कॅमेऱ्यातून थेट पिकांचा फोटो पाठवून त्वरित उपाय",
                  "100% मोफत, विना जाहिरात आणि सुरक्षित",
                ].map((feature, i) => (
                  <div key={i} className="flex items-center gap-3">
                    <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-500/15">
                      <svg className="h-3.5 w-3.5 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
                        <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                      </svg>
                    </div>
                    <span className="text-[14px] text-zinc-300">{feature}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Right QR */}
            <div className="flex justify-center lg:col-span-6">
              <div className="relative">
                {/* Decorative rings */}
                <div className="absolute inset-0 -m-8 rounded-full border border-emerald-500/10 animate-pulse" />
                <div className="absolute inset-0 -m-16 rounded-full border border-emerald-500/5" />
                <NeoAnimatedQR size={240} />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ═══ 9. FINAL CTA ═══ */}
      <section className="relative overflow-hidden border-t border-white/[0.06] bg-gradient-to-b from-[#040806] to-[#030706] py-24 sm:py-32">
        {/* Background orbs */}
        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 h-[500px] w-[800px] rounded-full bg-emerald-500/[0.07] blur-[100px]" />
        <div className="absolute left-1/4 top-1/3 h-[300px] w-[400px] rounded-full bg-lime-500/[0.05] blur-[80px]" />

        <div className="relative mx-auto max-w-3xl px-6 text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/[0.06] px-4 py-1.5">
            <span className="text-[14px]">🌱</span>
            <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-emerald-400">
              Get Started Free
            </span>
          </div>

          <h2 className="mt-6 text-[clamp(2rem,5vw,3.5rem)] font-bold tracking-tight text-white">
            तुमच्या शेतीसाठी आजच{" "}
            <span className="bg-gradient-to-r from-emerald-300 via-[#D6FF3A] to-lime-300 bg-clip-text text-transparent">
              AI Krushi Mitra
            </span>{" "}
            जोडा
          </h2>

          <p className="mt-5 text-[17px] text-zinc-400">
            कोणतेही शुल्क नाही. थेट ब्राउझर किंवा WhatsApp वरून त्वरित वापरा.
          </p>

          <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
            <a
              href={CHAT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full bg-gradient-to-r from-emerald-400 to-lime-300 px-10 py-4.5 text-[16px] font-bold text-black shadow-[0_0_50px_rgba(132,204,22,0.3)] transition-all hover:shadow-[0_0_70px_rgba(132,204,22,0.5)]"
            >
              <span className="relative z-10">AI Krushi Mitra Chat सुरू करा</span>
              <svg className="relative z-10 h-5 w-5 transition-transform group-hover:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M17 8l4 4m0 0l-4 4m4-4H3" />
              </svg>
            </a>

            <button
              type="button"
              onClick={() => onNavigate("about")}
              className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.04] px-8 py-4 text-[15px] font-semibold text-zinc-200 backdrop-blur-md transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] hover:text-white"
            >
              कंपनी व ध्येयाबद्दल जाणून घ्या
            </button>
          </div>

          {/* Footer attribution */}
          <div className="mt-14 flex items-center justify-center gap-4">
            <div className="h-px w-12 bg-gradient-to-r from-transparent to-zinc-800" />
            <span className="font-mono text-[11px] text-zinc-600">
              {COMPANY.founder} · {COMPANY.founderRole}
            </span>
            <div className="h-px w-12 bg-gradient-to-l from-transparent to-zinc-800" />
          </div>
          <p className="mt-2 text-[12px] text-zinc-700">{COMPANY.address}</p>
        </div>
      </section>

      {/* ═══ CUSTOM STYLES ═══ */}
      <style jsx>{`
        @keyframes scan-line {
          0% { transform: translateY(0); opacity: 1; }
          100% { transform: translateY(220px); opacity: 0; }
        }
        .animate-scan-line {
          animation: scan-line 1.8s ease-in-out;
        }
        @keyframes waveform {
          0% { height: 20%; }
          100% { height: 80%; }
        }
        @keyframes eq-bar {
          0% { height: 20%; }
          100% { height: 100%; }
        }
        .premium-slider {
          -webkit-appearance: none;
          appearance: none;
          height: 8px;
          border-radius: 4px;
          background: linear-gradient(to right, #10b981 0%, #84cc16 ${acreage * 2}%, #27272a ${acreage * 2}%);
          outline: none;
        }
        .premium-slider::-webkit-slider-thumb {
          -webkit-appearance: none;
          appearance: none;
          width: 24px;
          height: 24px;
          border-radius: 50%;
          background: #D6FF3A;
          cursor: pointer;
          box-shadow: 0 0 20px rgba(214, 255, 58, 0.4), 0 4px 12px rgba(0,0,0,0.3);
          border: 3px solid #030706;
          transition: transform 0.15s ease;
        }
        .premium-slider::-webkit-slider-thumb:hover {
          transform: scale(1.15);
        }
        .premium-slider::-moz-range-thumb {
          width: 24px;
          height: 24px;
          border-radius: 50%;
          background: #D6FF3A;
          cursor: pointer;
          box-shadow: 0 0 20px rgba(214, 255, 58, 0.4);
          border: 3px solid #030706;
        }
      `}</style>
    </div>
  );
}