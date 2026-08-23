import { useState, useEffect } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES } from "../data/content";
import type { PageId } from "../data/content";
import { PrimaryCTA, SecondaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";
import { NeoAnimatedQR } from "../components/NeoAnimatedQR";

// Sample Vision V2 Demo Presets
const VISION_DEMO_CROPS = [
  {
    id: "cotton",
    name: "कापूस (Bt Cotton)",
    icon: "🌰",
    organ: "Boll (96% conf)",
    disease: "Pink Bollworm (गुलाबी बोंड अळी)",
    diseaseEn: "Pectinophora gossypiella",
    severity: 14.2,
    severityLabel: "मध्यम प्रादुर्भाव (Moderate)",
    confidence: "98.4%",
    route: "⚡ Fast Specialist Path (28ms · ₹0 Cost)",
    symptoms: "बोंडावर सूक्ष्म छिद्र, आतील गाभ्यात गुलाबी अळीचा प्रादुर्भाव व लिंटचे नुकसान.",
    cibrcSpray: "Emamectin Benzoate 5% SG @ 4g / 10L पाणी किंवा Profenofos 50% EC @ 30ml / 15L पंप.",
    phi: "14 दिवस (PHI)",
    rei: "24 तास (REI)",
    bgGradient: "from-amber-950/40 via-emerald-950/30 to-black/60",
    accentColor: "#D6FF3A",
  },
  {
    id: "tomato",
    name: "टोमॅटो (Tomato)",
    icon: "🍅",
    organ: "Leaf (99% conf)",
    disease: "Early Blight (अल्टरनेरिया करपा)",
    diseaseEn: "Alternaria solani",
    severity: 6.8,
    severityLabel: "प्राथमिक टप्पा (Early Stage)",
    confidence: "97.8%",
    route: "⚡ Fast Specialist Path (31ms · ₹0 Cost)",
    symptoms: "पानांवर गोलाकार गडद तपकिरी ते काळे चक्राकार डाग (Target spot pattern).",
    cibrcSpray: "Mancozeb 75% WP @ 2.5g/L किंवा Azoxystrobin 18.2% + Difenoconazole 11.4% SC @ 1ml/L.",
    phi: "7 दिवस (PHI)",
    rei: "24 तास (REI)",
    bgGradient: "from-rose-950/40 via-emerald-950/30 to-black/60",
    accentColor: "#f43f5e",
  },
  {
    id: "pomegranate",
    name: "डाळिंब (Pomegranate)",
    icon: "🍎",
    organ: "Fruit & Leaf (95% conf)",
    disease: "Bacterial Blight (तेल्या रोग)",
    diseaseEn: "Xanthomonas axonopodis",
    severity: 11.5,
    severityLabel: "कृती आवश्यक (Actionable)",
    confidence: "96.5%",
    route: "🧠 Gemini 2.0 VLM Escalation (810ms)",
    symptoms: "फळावर व पानांवर 'L' किंवा 'Y' आकाराचे काळे तेलकट त्रिकोणी डाग व भेगा.",
    cibrcSpray: "Streptocycline @ 0.5g/L + Copper Hydroxide 53.8% DF @ 2g/L पाणी.",
    phi: "21 दिवस (PHI)",
    rei: "48 तास (REI)",
    bgGradient: "from-amber-950/50 via-red-950/30 to-black/60",
    accentColor: "#f59e0b",
  },
  {
    id: "soybean",
    name: "सोयाबीन (Soybean)",
    icon: "🫘",
    organ: "Leaf (98% conf)",
    disease: "Yellow Mosaic Virus (पिवळा मोझॅक)",
    diseaseEn: "Mungbean Yellow Mosaic India Virus",
    severity: 22.0,
    severityLabel: "तीव्र प्रादुर्भाव (High Spread)",
    confidence: "99.2%",
    route: "⚡ Fast Specialist Path (22ms · ₹0 Cost)",
    symptoms: "पानांच्या शिरा हिरव्या राहून उर्वरित भाग चमकदार पिवळा पडणे (पांढऱ्या माशीचा प्रसार).",
    cibrcSpray: "पांढरी माशी नियंत्रणासाठी Thiamethoxam 25% WG @ 4g / 15L पंप + 5% निंबोळी अर्क.",
    phi: "14 दिवस (PHI)",
    rei: "24 तास (REI)",
    bgGradient: "from-yellow-950/40 via-emerald-950/30 to-black/60",
    accentColor: "#eab308",
  },
];

// Interactive Voice Queries
const SAMPLE_VOICE_QUERIES = [
  {
    q: "कपाशीवरील बोंड अळीसाठी कोणती फवारणी करावी?",
    crop: "कापूस",
    ans: "गुलाबी बोंड अळीसाठी इमामेक्टिन बेंझोएट 5% SG (4 ग्रॅम/10 लिटर) फवारा. शेतात फेरोमोन ट्रॅप लावा.",
  },
  {
    q: "आजचा लासलगाव कांदा बाजारभाव काय आहे?",
    crop: "कांदा",
    ans: "लासलगाव APMC मध्ये कांदा सरासरी भाव ₹2,450 प्रति क्विंटल चालू आहे (कमाल ₹2,820, आवक 18,500 क्विंटल).",
  },
  {
    q: "सोयाबीन पिवळा पडत आहे काय करावे?",
    crop: "सोयाबीन",
    ans: "हा पिवळा मोझॅक असू शकतो. पांढऱ्या माशीच्या नियंत्रणासाठी थायामेथोक्साम 25% WG (4 ग्रॅम/15 लिटर) फवारा.",
  },
  {
    q: "उद्या नाशिकमध्ये फवारणीसाठी हवामान अनुकूल आहे का?",
    crop: "हवामान",
    ans: "होय! पुढील 48 तासांत पावसाची शक्यता 0% आहे. दुपारी 4:30 ते 6:30 दरम्यान फवारणीसाठी 100% अनुकूल वेळ.",
  },
];

export function Home({ onNavigate }: { onNavigate: (id: PageId, slug?: string) => void }) {
  const { t, tagline } = useI18n();
  const h: any = t.home;
  const latestRelease = RELEASES[0];
  const latestPosts = BLOG_POSTS.slice(0, 2);

  // Vision Demo States
  const [selectedCropIndex, setSelectedCropIndex] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(false);
  const [isScanning, setIsScanning] = useState(false);

  // Voice Demo States
  const [activeVoiceIndex, setActiveVoiceIndex] = useState(0);
  const [isPlayingVoice, setIsPlayingVoice] = useState(false);

  // ROI Calculator State
  const [acreage, setAcreage] = useState(5);

  const selectedCrop = VISION_DEMO_CROPS[selectedCropIndex];
  const selectedVoice = SAMPLE_VOICE_QUERIES[activeVoiceIndex];

  // Trigger Scanning Effect on crop toggle
  const handleCropSelect = (idx: number) => {
    setSelectedCropIndex(idx);
    setIsScanning(true);
    setTimeout(() => setIsScanning(false), 1400);
  };

  const handleVoicePlay = (idx: number) => {
    setActiveVoiceIndex(idx);
    setIsPlayingVoice(true);
    setTimeout(() => setIsPlayingVoice(false), 3500);
  };

  const tickerItems = h.ticker?.items || [
    { crop: "सोयाबीन (लातूर)", price: "₹4,850", change: "+2.3%" },
    { crop: "कापूस (जळगाव)", price: "₹7,120", change: "+1.1%" },
    { crop: "कांदा (लासलगाव)", price: "₹2,450", change: "-0.8%" },
    { crop: "ऊस (कोल्हापूर)", price: "₹3,150", change: "+0.5%" },
    { crop: "डाळिंब (सोलापूर)", price: "₹8,400", change: "+3.2%" },
    { crop: "द्राक्ष (नाशिक)", price: "₹6,800", change: "+1.8%" },
  ];

  return (
    <div className="fade-in relative overflow-hidden">
      {/* Ambient Lighting Orbs */}
      <div className="glow-orb-emerald -top-32 -left-32 h-[500px] w-[500px]" />
      <div className="glow-orb-lime top-[600px] -right-32 h-[600px] w-[600px]" />

      {/* ─── 1. LIVE APMC MANDI TICKER BAR ─── */}
      <div className="marquee border-b border-white/[0.06] bg-black/50 py-2.5 backdrop-blur-md">
        <div className="marquee-track gap-10">
          {[...tickerItems, ...tickerItems, ...tickerItems].map((it: any, i: number) => (
            <span key={i} className="inline-flex items-center gap-3 text-[12px]">
              <span className="inline-flex items-center gap-1 font-mono text-[10px] font-bold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-full border border-emerald-500/20">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                LIVE APMC
              </span>
              <span className="font-semibold text-white">{it.crop}</span>
              <span className="font-mono text-zinc-200">{it.price}</span>
              <span className={`font-mono font-medium ${it.change.startsWith("+") ? "text-emerald-400" : "text-rose-400"}`}>
                {it.change}
              </span>
              <span className="text-zinc-700">|</span>
            </span>
          ))}
        </div>
      </div>

      {/* ─── 2. HERO SECTION WITH INTERACTIVE VISION AI V2 PLAYGROUND ─── */}
      <section className="relative pt-8 pb-16 sm:pt-14 sm:pb-24 lg:pt-20 lg:pb-32">
        <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-8">
            
            {/* Left Hero Pitch */}
            <div className="text-center lg:col-span-6 lg:text-left">
              {/* Live Badge */}
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-gradient-to-r from-emerald-500/15 via-[#D6FF3A]/10 to-transparent px-4 py-1.5 text-[12px] font-semibold text-emerald-300 shadow-[0_0_24px_rgba(0,229,91,0.2)]">
                <span className="live-dot h-2 w-2 rounded-full bg-[#D6FF3A]" />
                <span className="font-mono text-white font-bold tracking-wide">AI KRUSHI MITRA V2.0</span>
                <span className="text-emerald-400/40">|</span>
                <span className="text-[#D6FF3A] font-semibold">18.12M Edge SLM</span>
                <span className="text-emerald-400/40">|</span>
                <span className="text-zinc-300">12k+ शेतकरी</span>
              </div>

              {/* Main Headline */}
              <h1 className="mt-6 title-luxury text-[2.6rem] sm:text-5xl lg:text-[4rem]">
                <span className="brand-text block">{COMPANY.product}</span>
                <span className="mt-3 block title-marathi text-white text-[2rem] sm:text-[2.6rem] lg:text-[3.2rem] leading-tight font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-white via-zinc-100 to-zinc-300">
                  {h.heroTitle || "महाराष्ट्रातील शेतकऱ्यांचे विश्वासू AI साथीदार"}
                </span>
              </h1>

              {/* Subtitles */}
              <p className="mx-auto mt-5 max-w-xl text-[16px] leading-relaxed text-zinc-300 sm:text-[18px] lg:mx-0 font-normal">
                {h.heroSub || "पिकावरील रोग ओळखणे, बाजारभाव, हवामान आणि अचूक फवारणी सल्ला — 100% मराठीत आणि थेट शेतावर ऑफलाइन."}
              </p>
              <p className="mx-auto mt-2 max-w-xl font-mono text-[12.5px] text-emerald-400/90 lg:mx-0 tracking-wide">
                ✦ ICAR · CIBRC प्रमाणित शिफारसी · शून्य भ्रामक माहिती (Zero Hallucination)
              </p>

              {/* CTAs */}
              <div className="mt-8 flex flex-col items-center gap-3.5 sm:flex-row sm:justify-center lg:justify-start">
                <PrimaryCTA label={h.ctaChat || "AI Krushi Mitra मोफत वापरा"} />
                <a
                  href="#vision-demo"
                  className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.04] px-6 py-3.5 text-sm font-semibold text-zinc-200 backdrop-blur transition hover:border-emerald-500/40 hover:bg-emerald-500/10 hover:text-white"
                >
                  <span>🔬 Vision AI V2 चाचणी</span>
                  <span className="text-emerald-400">↓</span>
                </a>
              </div>

              {/* Quick Trust Highlights */}
              <div className="mt-6 flex flex-wrap items-center justify-center gap-3 text-[12px] lg:justify-start">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#D6FF3A]/10 border border-[#D6FF3A]/30 px-3 py-1 font-semibold text-[#D6FF3A]">
                  ⚡ 20ms Edge SLM
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-zinc-300">
                  🎙️ मराठी व्हॉईस सपोर्ट
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-zinc-300">
                  📱 WhatsApp बॉट कनेक्ट
                </span>
              </div>

              {/* Key Numerical Metrics Grid */}
              <div className="mt-10 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {(h.stats || [
                  { icon: "🌾", value: "98.4%", label: "Vision अचूकता" },
                  { icon: "⚡", value: "<50ms", label: "अतिजलद निकाल" },
                  { icon: "🧑‍🌾", value: "12,000+", label: "सक्रिय शेतकरी" },
                  { icon: "💰", value: "₹4,200", label: "एकर बचत" },
                ]).map((s: any) => (
                  <div key={s.label} className="glass glass-hover rounded-2xl p-4 text-center">
                    <div className="text-[18px]">{s.icon}</div>
                    <div className="font-display mt-1 text-xl font-bold text-white">{s.value}</div>
                    <div className="mt-0.5 text-[11px] text-zinc-400">{s.label}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Right: INTERACTIVE VISION V2 LIVE TERMINAL SIMULATOR */}
            <div id="vision-demo" className="relative mx-auto w-full max-w-md lg:col-span-6 lg:max-w-none">
              <div className="relative overflow-hidden rounded-[2.2rem] border border-white/10 bg-gradient-to-b from-[#0a160d] to-[#040805] p-4 shadow-[0_24px_80px_rgba(0,0,0,0.8),0_0_80px_rgba(0,201,80,0.15)] sm:p-6">
                
                {/* Simulator Header */}
                <div className="flex items-center justify-between border-b border-white/[0.08] pb-3.5">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400 to-lime-300 text-[16px] text-black font-bold shadow-md">
                      🔬
                    </span>
                    <div>
                      <div className="text-[13px] font-bold text-white flex items-center gap-1.5">
                        Vision Intelligence V2 Playground
                        <span className="rounded-full bg-[#D6FF3A] px-1.5 py-0.2 text-[9px] font-black text-black">LIVE</span>
                      </div>
                      <div className="text-[11px] text-emerald-400 font-mono flex items-center gap-1">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                        Multi-Organ & Symptom Localizer
                      </div>
                    </div>
                  </div>
                  <button
                    onClick={() => setShowHeatmap(!showHeatmap)}
                    className={`rounded-xl px-2.5 py-1 text-[11px] font-bold border transition ${
                      showHeatmap
                        ? "bg-rose-500/20 border-rose-500/40 text-rose-300"
                        : "bg-white/5 border-white/10 text-zinc-400 hover:text-white"
                    }`}
                  >
                    {showHeatmap ? "🔥 Heatmap: ON" : "Grad-CAM Heatmap"}
                  </button>
                </div>

                {/* Crop Switcher Tabs */}
                <div className="mt-3.5 flex gap-1.5 overflow-x-auto pb-1.5 no-scrollbar">
                  {VISION_DEMO_CROPS.map((crop, idx) => (
                    <button
                      key={crop.id}
                      onClick={() => handleCropSelect(idx)}
                      className={`shrink-0 flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-[12px] font-semibold transition ${
                        selectedCropIndex === idx
                          ? "bg-[#D6FF3A] text-black shadow-md"
                          : "bg-white/[0.04] text-zinc-400 border border-white/[0.06] hover:bg-white/[0.08] hover:text-zinc-200"
                      }`}
                    >
                      <span>{crop.icon}</span>
                      <span>{crop.name.split(" ")[0]}</span>
                    </button>
                  ))}
                </div>

                {/* Simulated Image Scanner Container */}
                <div className="relative mt-3.5 overflow-hidden rounded-2xl border border-white/10 bg-black/60 p-4">
                  {/* Laser Scan Line Animation */}
                  {isScanning && <div className="laser-scan-line" />}

                  <div className={`relative flex flex-col justify-between rounded-xl bg-gradient-to-br ${selectedCrop.bgGradient} p-4 min-h-[190px] border border-white/10`}>
                    {/* Simulated Heatmap Overlay */}
                    {showHeatmap && <div className="heatmap-overlay absolute inset-0 rounded-xl" />}

                    <div className="relative z-10 flex items-start justify-between">
                      <div className="flex items-center gap-2">
                        <span className="rounded-full bg-black/60 backdrop-blur-md px-2.5 py-1 text-[11px] font-mono text-emerald-300 border border-white/10">
                          {selectedCrop.organ}
                        </span>
                        <span className="rounded-full bg-black/60 backdrop-blur-md px-2.5 py-1 text-[11px] font-mono text-zinc-300 border border-white/10">
                          तीव्रता: {selectedCrop.severity}%
                        </span>
                      </div>
                      <span className="rounded-full bg-emerald-500/20 border border-emerald-500/40 px-2.5 py-1 text-[11px] font-bold text-emerald-300">
                        {selectedCrop.confidence}
                      </span>
                    </div>

                    <div className="relative z-10 mt-auto">
                      <div className="text-[11px] font-mono text-zinc-400">{selectedCrop.route}</div>
                      <div className="text-[17px] font-bold text-white mt-0.5 flex items-center gap-2">
                        {selectedCrop.disease}
                      </div>
                      <div className="text-[12px] text-zinc-300 mt-1 leading-relaxed line-clamp-2">
                        {selectedCrop.symptoms}
                      </div>
                    </div>
                  </div>

                  {/* Diagnostic IPM Prescription Box */}
                  <div className="mt-3 rounded-xl border border-emerald-500/25 bg-emerald-950/30 p-3 text-left">
                    <div className="flex items-center justify-between text-[11px] font-bold text-emerald-400">
                      <span>💊 ICAR-CIBRC फवारणी शिफारस:</span>
                      <span className="font-mono text-[10px] text-zinc-400">{selectedCrop.phi} · {selectedCrop.rei}</span>
                    </div>
                    <div className="mt-1.5 text-[12.5px] font-medium text-white leading-relaxed">
                      {selectedCrop.cibrcSpray}
                    </div>
                  </div>
                </div>

                {/* Simulator Action Trigger */}
                <div className="mt-4 flex items-center justify-between gap-3">
                  <button
                    onClick={() => {
                      setIsScanning(true);
                      setTimeout(() => setIsScanning(false), 1400);
                    }}
                    className="flex-1 flex items-center justify-center gap-2 rounded-xl bg-white/[0.06] border border-white/10 py-2.5 text-[12.5px] font-semibold text-zinc-200 hover:bg-white/10 hover:border-emerald-500/30 transition"
                  >
                    <span>🔄 पुन्हा स्कॅन करा (Scan Again)</span>
                  </button>
                  <a
                    href={CHAT_URL}
                    className="flex-1 flex items-center justify-center gap-1.5 rounded-xl bg-[#D6FF3A] py-2.5 text-[12.5px] font-bold text-black shadow-md hover:bg-[#c2ed28] transition"
                  >
                    <span>तुमचा फोटो पाठवा</span>
                    <span>→</span>
                  </a>
                </div>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* ─── 3. INTERACTIVE AUDIO & VOICE ASSISTANT DEMO ─── */}
      <section className="border-t border-white/[0.06] bg-black/30 py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="grid items-center gap-8 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-1 text-[11px] font-bold text-emerald-400">
                🎙️ अस्सल मराठी व्हॉईस असिस्टंट
              </span>
              <h2 className="mt-3 font-display text-3xl font-bold text-white sm:text-4xl">
                टायपिंगची गरज नाही, थेट मराठीत बोला
              </h2>
              <p className="mt-3 text-[15px] leading-relaxed text-zinc-400">
                महाराष्ट्रातील ग्रामीण बोलीभाषा, पिकांची स्थानिक नावे आणि कीड-रोगांचे उच्चार अचूक ओळखून तात्काळ उत्तर मिळते.
              </p>

              <div className="mt-6 flex flex-wrap gap-2">
                {["खानदेशी", "मराठवाडी", "पश्चिम महाराष्ट्र", "विदर्भ"].map((dialect) => (
                  <span key={dialect} className="rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-[11px] text-zinc-300">
                    ✓ {dialect} बोलीभाषा
                  </span>
                ))}
              </div>
            </div>

            <div className="lg:col-span-7">
              <div className="glass glass-hover rounded-3xl p-6 border border-white/10">
                <div className="text-[12px] font-semibold text-zinc-400 mb-3">
                  खालीलपैकी कोणताही प्रश्न निवडा आणि AI चा आवाज ऐका:
                </div>

                {/* Voice Queries Pills */}
                <div className="grid gap-2 sm:grid-cols-2">
                  {SAMPLE_VOICE_QUERIES.map((vq, idx) => (
                    <button
                      key={idx}
                      onClick={() => handleVoicePlay(idx)}
                      className={`flex items-start gap-2.5 rounded-2xl p-3.5 text-left border transition ${
                        activeVoiceIndex === idx
                          ? "border-[#D6FF3A]/60 bg-[#D6FF3A]/10 text-white"
                          : "border-white/[0.06] bg-white/[0.02] text-zinc-300 hover:bg-white/[0.05]"
                      }`}
                    >
                      <span className="mt-0.5 text-[15px]">🎤</span>
                      <div className="text-[13px] font-medium leading-snug">{vq.q}</div>
                    </button>
                  ))}
                </div>

                {/* Simulated Audio Response Waveform Box */}
                <div className="mt-4 rounded-2xl border border-white/10 bg-[#071209] p-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#D6FF3A] text-black text-[16px] font-bold">
                        {isPlayingVoice ? "🔊" : "▶"}
                      </div>
                      <div>
                        <div className="text-[12px] font-bold text-white flex items-center gap-2">
                          AI Krushi Mitra Voice
                          {isPlayingVoice && <span className="text-[10px] text-emerald-400 animate-pulse">बोलत आहे...</span>}
                        </div>
                        <div className="text-[11px] text-zinc-400">मराठी ध्वनी प्रतिसाद (Neural TTS)</div>
                      </div>
                    </div>

                    {/* Equalizer Waveform Bars */}
                    <div className="flex items-center gap-1.5 h-6 px-2">
                      <div className={`eq-bar ${!isPlayingVoice && "opacity-40"}`} />
                      <div className={`eq-bar ${!isPlayingVoice && "opacity-40"}`} />
                      <div className={`eq-bar ${!isPlayingVoice && "opacity-40"}`} />
                      <div className={`eq-bar ${!isPlayingVoice && "opacity-40"}`} />
                      <div className={`eq-bar ${!isPlayingVoice && "opacity-40"}`} />
                    </div>
                  </div>

                  <div className="mt-3 rounded-xl bg-black/40 p-3 text-[13px] text-emerald-200 border border-white/5 leading-relaxed">
                    "{selectedVoice.ans}"
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── 4. INTERACTIVE FARMER ROI & SPRAY SAVINGS CALCULATOR ─── */}
      <section className="border-t border-white/[0.06] py-16 sm:py-20">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <div className="text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-amber-500/30 bg-amber-500/10 px-3.5 py-1 text-[11px] font-bold text-amber-400">
              💰 शेतकरी बचत कॅल्क्युलेटर (ROI Calculator)
            </span>
            <h2 className="mt-3 font-display text-3xl font-bold text-white sm:text-4xl">
              अनावश्यक फवारणी खर्च वाचवा
            </h2>
            <p className="mt-2 text-[15px] text-zinc-400">
              अचूक रोग निदान आणि वेळेवर फवारणीमुळे शेतकऱ्यांचे सरासरी ₹4,200 प्रति एकर वाचतात.
            </p>
          </div>

          <div className="mt-10 glass glass-hover rounded-3xl p-6 sm:p-8 border border-white/10">
            <div className="grid items-center gap-8 md:grid-cols-12">
              
              {/* Slider Control */}
              <div className="md:col-span-6">
                <div className="flex items-center justify-between">
                  <label className="text-[14px] font-semibold text-white">तुमचे शेत क्षेत्र (जमीन एकर):</label>
                  <span className="font-display text-2xl font-bold text-[#D6FF3A] bg-[#D6FF3A]/10 border border-[#D6FF3A]/30 px-3.5 py-1 rounded-xl">
                    {acreage} एकर
                  </span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="50"
                  value={acreage}
                  onChange={(e) => setAcreage(Number(e.target.value))}
                  className="mt-6 w-full accent-[#D6FF3A] h-2.5 rounded-lg bg-zinc-800 cursor-pointer"
                />
                <div className="mt-2 flex justify-between font-mono text-[11px] text-zinc-500">
                  <span>1 एकर</span>
                  <span>10 एकर</span>
                  <span>25 एकर</span>
                  <span>50 एकर</span>
                </div>
              </div>

              {/* Calculated Output Cards */}
              <div className="grid grid-cols-2 gap-3 md:col-span-6">
                <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/20 p-4 text-center">
                  <div className="text-[12px] text-zinc-400 font-medium">हंगामातील अंदाजे बचत</div>
                  <div className="font-display mt-1 text-2xl font-black text-emerald-400 sm:text-3xl">
                    ₹{(acreage * 4200).toLocaleString("en-IN")}
                  </div>
                  <div className="mt-0.5 text-[10px] text-emerald-300 font-mono">अनावश्यक औषध खर्च बचत</div>
                </div>

                <div className="rounded-2xl border border-amber-500/30 bg-amber-950/20 p-4 text-center">
                  <div className="text-[12px] text-zinc-400 font-medium">उत्पादन गुणवत्ता वाढ</div>
                  <div className="font-display mt-1 text-2xl font-black text-amber-400 sm:text-3xl">
                    +18% ते 25%
                  </div>
                  <div className="mt-0.5 text-[10px] text-amber-300 font-mono">वेळेवर किडींचा बंदोबस्त</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── 5. BHARAT TECH PILLARS & ARCHITECTURAL ADVANTAGES ─── */}
      <section className="border-t border-white/[0.06] bg-black/20 py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">{h.bharatEyebrow || "ENGINEERED FOR MAHARASHTRA"}</p>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">{h.bharatTitle || "भारताच्या शेतांसाठी खास बनवलेले तंत्रज्ञान"}</h2>
            <p className="mt-3 text-[15px] text-zinc-400">{h.bharatSub || "केवळ इंटरनेटवरील सामान्य बॉट नाही, तर ICAR आणि कृषी विज्ञान केंद्राच्या प्रत्यक्ष संशोधनावर आधारित."}</p>
          </div>

          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {(h.pillars || [
              { icon: "🔬", title: "Vision AI V2", body: "Multi-organ localizer & ConvNeXt द्वारे पानांवरील, बोंडावरील व फळांवरील रोग ओळखणे." },
              { icon: "⚡", title: "18.12M Edge SLM", body: "मोबाईलवर इंटरनेटशिवाय चालणारे हलके व अतिजलद कृषी मॉडेल (20ms latency)." },
              { icon: "📜", title: "CIBRC प्रमाणित शिफारस", body: "रासायनिक कीटकनाशकांचे प्रति एकर व प्रति पंप अचूक प्रमाण आणि PHI/REI सुरक्षा दिवस." },
              { icon: "📈", title: "APMC थेट बाजारभाव", body: "महाराष्ट्रातील सर्व प्रमुख बाजार समित्यांचे आजचे दर, आवक आणि तेजी-मंदी अंदाज." },
            ]).map((p: any) => (
              <div key={p.title} className="glass glass-hover relative overflow-hidden rounded-3xl p-6 border border-white/10">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/10 text-2xl border border-emerald-500/20">
                  {p.icon}
                </div>
                <h3 className="mt-4 text-[16px] font-bold text-white">{p.title}</h3>
                <p className="mt-2 text-[13px] leading-relaxed text-zinc-400">{p.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── 6. ROADMAP & PRODUCT ECOSYSTEM ─── */}
      <section className="border-t border-white/[0.06] py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">{h.productEyebrow || "ECOSYSTEM"}</p>
          <h2 className="mt-2 font-display text-3xl font-bold text-white">{h.productTitle || "AI Krushi Mitra उत्पादन शृंखला"}</h2>
          
          <div className="mt-8 grid gap-4 lg:grid-cols-3">
            {(h.products || [
              {
                id: "chat",
                name: "AI Krushi Mitra Chat",
                badge: "Live",
                host: "chat.aikrushimitra.in",
                summary: "शेतकऱ्यांसाठी मोफत AI चॅट व व्हॉईस असिस्टंट. फोटो पाठवा आणि तत्काळ मराठीत अचूक उपाय मिळवा.",
                points: ["कॅमेरा फोटो स्कॅन", "मराठी व्हॉईस इनपुट", "बाजारभाव व हवामान अलर्ट"],
              },
              {
                id: "vision",
                name: "KrushiVision Edge V2",
                badge: "Production V2",
                host: "core/vision/v2",
                summary: "कपाशीची बोंड अळी, डाळिंबाचा तेल्या, सोयाबीन रस्ट यांसाठी 4-Branch मल्टिमोडल AI व्हिजन इंजिन.",
                points: ["Multi-Organ Bounding Box", "Grad-CAM++ Heatmap", "Calibrated Router (₹0 Fast Path)"],
              },
              {
                id: "slm",
                name: "KrushiLM 18.12M",
                badge: "Edge Ready",
                host: "models/slm-v3",
                summary: "कमी मेमरी व विना इंटरनेट चालणारे छोटे भाषा मॉडेल (Small Language Model).",
                points: ["18.12M पॅरामीटर्स", "अँड्रॉइड ऑन-डिव्हाइस", "स्थानिक मराठी ज्ञान"],
              },
            ]).map((prod: any) => (
              <article key={prod.id} className="glass glass-hover rounded-3xl p-7 border border-white/10 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-xl font-bold text-white">{prod.name}</h3>
                    <span className="rounded-full bg-[#D6FF3A] px-2.5 py-0.5 text-[10px] font-black text-black">
                      {prod.badge}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-[11px] text-zinc-500">{prod.host}</p>
                  <p className="mt-3 text-[13.5px] leading-relaxed text-zinc-300">{prod.summary}</p>
                  <ul className="mt-4 space-y-2 text-[12.5px] text-zinc-400">
                    {prod.points.map((pt: string) => (
                      <li key={pt} className="rounded-xl border border-white/[0.06] bg-black/30 px-3 py-2 text-zinc-300 flex items-center gap-2">
                        <span className="text-emerald-400">✓</span> {pt}
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="mt-6">
                  <a
                    href={CHAT_URL}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-white/[0.06] border border-white/10 py-3 text-[13px] font-bold text-white hover:bg-[#D6FF3A] hover:text-black transition"
                  >
                    <span>वापरा</span>
                    <span>→</span>
                  </a>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ─── 7. FARMER TESTIMONIALS ─── */}
      <section className="border-t border-white/[0.06] bg-black/25 py-16 sm:py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">{h.testiEyebrow || "शेतकऱ्यांचे अनुभव"}</p>
          <h2 className="mt-2 font-display text-3xl font-bold text-white">{h.testiTitle || "12,000+ शेतकऱ्यांचा विश्वास"}</h2>
          
          <div className="mt-8 grid gap-4 sm:grid-cols-3">
            {[
              {
                name: "ज्ञानेश्वर पाटील",
                meta: "कापूस शेतकरी, जळगाव",
                quote: "बोंड अळीचा सुरुवातीचा प्रादुर्भाव कॅमेरा फोटोतून 1 सेकंदात ओळखला. योग्य कीटकनाशकामुळे एकरी ₹5,000 चा खर्च वाचला.",
                lift: "₹25,000 बचत",
                avatar: "👨‍🌾",
              },
              {
                name: "गणेश शिंदे",
                meta: "कांदा व द्राक्ष उत्पादक, लासलगाव",
                quote: "द्राक्षावरील भुरी रोगाचे वेळेवर निदान झाले आणि लासलगावचे थेट कांदा बाजारभाव रोज सकाळी मोबाईलवर मिळतात.",
                lift: "+20% उत्पादन",
                avatar: "🍇",
              },
              {
                name: "सुरेश चव्हाण",
                meta: "सोयाबीन शेतकरी, अकोला",
                quote: "मराठीत बोलून विचारले तरी लगेच अचूक उत्तर देते. औषधांचे योग्य प्रमाण समजल्यामुळे फवारणीचा वाया जाणारा खर्च टळला.",
                lift: "100% समाधान",
                avatar: "🌱",
              },
            ].map((tm: any) => (
              <div key={tm.name} className="glass rounded-3xl p-6 border border-white/10">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-2xl bg-white/10 flex items-center justify-center text-xl">{tm.avatar}</div>
                  <div>
                    <div className="text-[14px] font-bold text-white">{tm.name}</div>
                    <div className="text-[11px] text-zinc-400">{tm.meta}</div>
                  </div>
                  <div className="ml-auto rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-1 text-[11px] font-bold text-emerald-300">
                    {tm.lift}
                  </div>
                </div>
                <p className="mt-4 text-[13.5px] leading-relaxed text-zinc-300">"{tm.quote}"</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── 8. NEO ANIMATED QR CODE SCAN & LAUNCH ─── */}
      <section className="border-t border-white/[0.06] bg-gradient-to-b from-black/40 via-[#051108]/50 to-black/40 py-16 sm:py-24">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            
            {/* Left Description */}
            <div className="text-center lg:col-span-6 lg:text-left">
              <span className="inline-flex items-center gap-2 rounded-full border border-[#D6FF3A]/30 bg-[#D6FF3A]/10 px-3.5 py-1 text-[11px] font-bold text-[#D6FF3A]">
                📱 मोबाईलवरून थेट स्कॅन करा
              </span>
              <h2 className="mt-4 font-display text-3xl font-bold text-white sm:text-4xl">
                तुमच्या मोबाईल कॅमेऱ्याने QR स्कॅन करा
              </h2>
              <p className="mt-3 text-[15px] leading-relaxed text-zinc-300">
                कोणतेही ॲप इन्स्टॉल करण्याची गरज नाही. थेट मोबाईल कॅमेऱ्याने स्कॅन करा किंवा ब्राउझरमध्ये <a href={CHAT_URL} className="text-emerald-400 font-mono underline hover:text-emerald-300">chat.aikrushimitra.in</a> उघडा.
              </p>

              <div className="mt-6 space-y-2.5 text-[13px] text-zinc-400">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-300 text-[12px]">✓</span>
                  <span>शून्य ॲप डाऊनलोड — थेट ब्राउझरमध्ये सुरू होते</span>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-300 text-[12px]">✓</span>
                  <span>कॅमेऱ्यातून थेट पिकांचा फोटो पाठवून त्वरित उपाय</span>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-300 text-[12px]">✓</span>
                  <span>100% मोफत, विना जाहिरात आणि सुरक्षित</span>
                </div>
              </div>
            </div>

            {/* Right Neo Animated QR Component */}
            <div className="flex justify-center lg:col-span-6">
              <NeoAnimatedQR size={230} />
            </div>

          </div>
        </div>
      </section>

      {/* ─── 9. BOTTOM HERO CTA ─── */}
      <section className="relative border-t border-white/[0.06] py-20 text-center">
        <div className="glow-orb-emerald -bottom-20 left-1/2 -translate-x-1/2 h-[400px] w-[600px]" />
        <div className="relative z-10 mx-auto max-w-3xl px-4 sm:px-6">
          <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-4 py-1 text-[12px] font-bold text-emerald-300">
            🌱 आजच मोफत सुरुवात करा
          </span>
          <h2 className="mt-4 font-display text-3xl font-extrabold text-white sm:text-5xl">
            तुमच्या शेतीसाठी आजच AI Krushi Mitra जोडा
          </h2>
          <p className="mx-auto mt-4 max-w-lg text-[15px] text-zinc-300">
            कोणतेही शुल्क नाही. थेट ब्राउझर किंवा WhatsApp वरून त्वरित वापरा.
          </p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3.5 sm:flex-row">
            <PrimaryCTA label="AI Krushi Mitra Chat सुरू करा →" />
            <button
              type="button"
              onClick={() => onNavigate("about")}
              className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.04] px-7 py-3.5 text-sm font-semibold text-zinc-200 transition hover:border-emerald-500/40 hover:bg-emerald-500/10 hover:text-white"
            >
              कंपनी व ध्येयाबद्दल जाणून घ्या
            </button>
          </div>
          <p className="mt-8 font-mono text-[11px] text-zinc-500">
            {COMPANY.founder}, {COMPANY.founderRole} · {COMPANY.address}
          </p>
        </div>
      </section>
    </div>
  );
}
