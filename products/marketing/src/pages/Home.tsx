import { useState, useEffect, useRef } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import type { PageId } from "../data/content";
import { useI18n } from "../i18n/context";
import { NeoAnimatedQR } from "../components/NeoAnimatedQR";

interface CropDemoItem {
  id: string;
  image: string;
  bbox: { top: string; left: string; width: string; height: string };
  name: { mr: string; hi: string; en: string };
  icon: string;
  organ: { mr: string; hi: string; en: string };
  organConf: number;
  disease: { mr: string; hi: string; en: string };
  diseaseEn: string;
  severity: number;
  severityLabel: { mr: string; hi: string; en: string };
  severityLevel: "early" | "moderate" | "high" | "actionable";
  confidence: number;
  route: string;
  routeDetails: string;
  symptoms: { mr: string; hi: string; en: string };
  cibrcSpray: { mr: string; hi: string; en: string };
  altSpray: { mr: string; hi: string; en: string };
  phi: { mr: string; hi: string; en: string };
  rei: { mr: string; hi: string; en: string };
  accent: string;
}

const VISION_DEMO_CROPS: CropDemoItem[] = [
  {
    id: "cotton",
    image: "/assets/crops/cotton_bollworm.webp",
    bbox: { top: "24%", left: "34%", width: "36%", height: "46%" },
    name: { mr: "कापूस (Bt Cotton)", hi: "कपास (Bt Cotton)", en: "Cotton (Bt Cotton)" },
    icon: "🌰",
    organ: { mr: "बोंड (Boll)", hi: "डोंडा (Boll)", en: "Boll" },
    organConf: 96,
    disease: { mr: "गुलाबी बोंड अळी", hi: "गुलाबी इल्ली", en: "Pink Bollworm" },
    diseaseEn: "Pectinophora gossypiella",
    severity: 14.2,
    severityLabel: { mr: "मध्यम", hi: "मध्यम", en: "Moderate" },
    severityLevel: "moderate",
    confidence: 98.4,
    route: "Fast Specialist Path",
    routeDetails: "28ms · ₹0 Cost",
    symptoms: {
      mr: "बोंडावर सूक्ष्म छिद्र, आतील गाभ्यात गुलाबी अळीचा प्रादुर्भाव व लिंटचे नुकसान.",
      hi: "कपास के डोंडे पर सूक्ष्म छेद, भीतरी भाग में गुलाबी इल्ली का प्रकोप और रेशे का नुकसान।",
      en: "Small bore holes on bolls, internal carpel damage, and stained lint by larvae.",
    },
    cibrcSpray: {
      mr: "Emamectin Benzoate 5% SG @ 4g / 10L पाणी",
      hi: "इमामेक्टिन बेंजोएट 5% SG @ 4g / 10L पानी",
      en: "Emamectin Benzoate 5% SG @ 4g / 10L water",
    },
    altSpray: {
      mr: "Profenofos 50% EC @ 30ml / 15L पंप",
      hi: "प्रोफेनोफॉस 50% EC @ 30ml / 15L पंप",
      en: "Profenofos 50% EC @ 30ml / 15L pump",
    },
    phi: { mr: "14 दिवस", hi: "14 दिन", en: "14 Days" },
    rei: { mr: "24 तास", hi: "24 घंटे", en: "24 Hours" },
    accent: "#84cc16",
  },
  {
    id: "tomato",
    image: "/assets/crops/tomato_blight.webp",
    bbox: { top: "20%", left: "28%", width: "42%", height: "48%" },
    name: { mr: "टोमॅटो (Tomato)", hi: "टमाटर (Tomato)", en: "Tomato (Tomato)" },
    icon: "🍅",
    organ: { mr: "पान (Leaf)", hi: "पत्ती (Leaf)", en: "Leaf" },
    organConf: 99,
    disease: { mr: "अल्टरनेरिया करपा", hi: "अगेती झुलसा", en: "Early Blight" },
    diseaseEn: "Alternaria solani",
    severity: 6.8,
    severityLabel: { mr: "प्राथमिक", hi: "प्राथमिक", en: "Early Stage" },
    severityLevel: "early",
    confidence: 97.8,
    route: "Fast Specialist Path",
    routeDetails: "31ms · ₹0 Cost",
    symptoms: {
      mr: "पानांवर गोलाकार गडद तपकिरी ते काळे चक्राकार डाग (Target spot).",
      hi: "पत्तियों पर गोलाकार गहरे भूरे से काले संकेंद्रित छल्ले (Target spot)।",
      en: "Concentric dark brown to black circular lesions forming target spots on leaves.",
    },
    cibrcSpray: {
      mr: "Mancozeb 75% WP @ 2.5g/L पाणी",
      hi: "मैंकोज़ेब 75% WP @ 2.5g/L पानी",
      en: "Mancozeb 75% WP @ 2.5g/L water",
    },
    altSpray: {
      mr: "Azoxystrobin 18.2% + Difenoconazole 11.4% SC @ 1ml/L",
      hi: "एज़ोक्सीस्ट्रोबिन 18.2% + डिफेनोकोनाज़ोल 11.4% SC @ 1ml/L",
      en: "Azoxystrobin 18.2% + Difenoconazole 11.4% SC @ 1ml/L",
    },
    phi: { mr: "7 दिवस", hi: "7 दिन", en: "7 Days" },
    rei: { mr: "24 तास", hi: "24 घंटे", en: "24 Hours" },
    accent: "#f43f5e",
  },
  {
    id: "pomegranate",
    image: "/assets/crops/pomegranate_telya.webp",
    bbox: { top: "26%", left: "30%", width: "40%", height: "44%" },
    name: { mr: "डाळिंब (Pomegranate)", hi: "अनार (Pomegranate)", en: "Pomegranate" },
    icon: "🍎",
    organ: { mr: "फळ व पान", hi: "फल व पत्ती", en: "Fruit & Leaf" },
    organConf: 95,
    disease: { mr: "तेल्या रोग", hi: "तेलिया जीवाणु रोग", en: "Bacterial Blight" },
    diseaseEn: "Xanthomonas axonopodis",
    severity: 11.5,
    severityLabel: { mr: "कृती आवश्यक", hi: "कार्रवाई आवश्यक", en: "Action Required" },
    severityLevel: "actionable",
    confidence: 96.5,
    route: "Gemini 2.0 VLM Escalation",
    routeDetails: "810ms · VLM Routed",
    symptoms: {
      mr: "फळावर 'L' किंवा 'Y' आकाराचे काळे तेलकट त्रिकोणी डाग व भेगा.",
      hi: "फलों पर 'L' या 'Y' आकार के काले तैलीय त्रिकोणीय धब्बे और दरारें।",
      en: "Oily, water-soaked 'L' or 'Y' shaped dark lesions and cracking on fruits.",
    },
    cibrcSpray: {
      mr: "Streptocycline @ 0.5g/L + Copper Oxychloride @ 2.5g/L",
      hi: "स्ट्रेप्टोसाइक्लिन @ 0.5g/L + कॉपर ऑक्सीक्लोराइड @ 2.5g/L",
      en: "Streptocycline @ 0.5g/L + Copper Oxychloride @ 2.5g/L",
    },
    altSpray: {
      mr: "Copper Hydroxide 53.8% DF @ 2g/L पाणी",
      hi: "कॉपर हाइड्रॉक्साइड 53.8% DF @ 2g/L पानी",
      en: "Copper Hydroxide 53.8% DF @ 2g/L water",
    },
    phi: { mr: "21 दिवस", hi: "21 दिन", en: "21 Days" },
    rei: { mr: "48 तास", hi: "48 घंटे", en: "48 Hours" },
    accent: "#f59e0b",
  },
  {
    id: "soybean",
    image: "/assets/crops/soybean_mosaic.webp",
    bbox: { top: "18%", left: "26%", width: "46%", height: "50%" },
    name: { mr: "सोयाबीन (Soybean)", hi: "सोयाबीन (Soybean)", en: "Soybean" },
    icon: "🫘",
    organ: { mr: "पान (Leaf)", hi: "पत्ती (Leaf)", en: "Leaf" },
    organConf: 98,
    disease: { mr: "पिवळा मोझॅक", hi: "पीला मोज़ेक", en: "Yellow Mosaic Virus" },
    diseaseEn: "MYMIV",
    severity: 22.0,
    severityLabel: { mr: "तीव्र", hi: "गंभीर", en: "High Severity" },
    severityLevel: "high",
    confidence: 99.2,
    route: "Fast Specialist Path",
    routeDetails: "22ms · ₹0 Cost",
    symptoms: {
      mr: "पानांच्या शिरा हिरव्या राहून उर्वरित भाग चमकदार पिवळा व पांढरी माशी.",
      hi: "पत्तियों की नसें हरी रहकर बाकी हिस्सा चमकदार पीला व सफेद मक्खी।",
      en: "Bright yellow patches on leaves with green vein banding transmitted by whitefly.",
    },
    cibrcSpray: {
      mr: "Thiamethoxam 25% WG @ 4g / 15L पंप",
      hi: "थियामेथोक्सम 25% WG @ 4g / 15L पंप",
      en: "Thiamethoxam 25% WG @ 4g / 15L pump",
    },
    altSpray: {
      mr: "5% निंबोळी अर्क + Acetamiprid 20% SP @ 5g/15L",
      hi: "5% नीम अर्क + एसिटामिप्रिड 20% SP @ 5g/15L",
      en: "5% NSKE Neem extract + Acetamiprid 20% SP @ 5g/15L",
    },
    phi: { mr: "14 दिवस", hi: "14 दिन", en: "14 Days" },
    rei: { mr: "24 तास", hi: "24 घंटे", en: "24 Hours" },
    accent: "#eab308",
  },
];

const SAMPLE_VOICE_QUERIES = [
  {
    q: {
      mr: "कपाशीवरील गुलाबी बोंड अळीसाठी कोणती फवारणी करावी?",
      hi: "कपास में गुलाबी इल्ली के लिए कौन सा कीटनाशक स्प्रे करें?",
      en: "What is the recommended spray for pink bollworm in cotton?",
    },
    crop: { mr: "कापूस", hi: "कपास", en: "Cotton" },
    ans: {
      mr: "गुलाबी बोंड अळीसाठी इमामेक्टिन बेंझोएट 5% SG 4 ग्रॅम प्रति 10 लिटर पाण्यात मिसळून फवारा. प्रादुर्भाव जास्त असल्यास प्रोफेनोफॉस 50% EC 30 मिली प्रति 15 लिटर वापरा.",
      hi: "गुलाबी इल्ली के लिए इमामेक्टिन बेंजोएट 5% SG 4 ग्राम प्रति 10 लीटर पानी में मिलाकर छिड़कें। गंभीर स्थिति में प्रोफेनोफॉस 50% EC 30 मिली प्रति 15 लीटर पंप उपयोग करें।",
      en: "For pink bollworm, spray Emamectin Benzoate 5% SG @ 4g per 10L water. In case of high infestation, use Profenofos 50% EC @ 30ml per 15L pump.",
    },
    duration: 12,
  },
  {
    q: {
      mr: "टोमॅटोवर करपा रोग पडला आहे, काय उपाय करावा?",
      hi: "टमाटर में झुलसा रोग लगा है, क्या उपाय करें?",
      en: "Tomato has blight disease, what is the best remedy?",
    },
    crop: { mr: "टोमॅटो", hi: "टमाटर", en: "Tomato" },
    ans: {
      mr: "अल्टरनेरिया करप्यासाठी मँकोझेब 75% WP 2.5 ग्रॅम प्रति लिटर पाणी फवारा. नवीन लागवडीत अझॉक्सीस्ट्रॉबिन + डायफेनोकोनाझोल 1 मिली प्रति लिटर वापरल्यास उत्तम नियंत्रण मिळते.",
      hi: "अगेती झुलसा के लिए मैंकोज़ेब 75% WP 2.5 ग्राम प्रति लीटर पानी छिड़कें। नई फसल में एज़ोक्सीस्ट्रोबिन + डिफेनोकोनाज़ोल 1 मिली/लीटर सर्वोत्तम परिणाम देता है।",
      en: "For early blight, spray Mancozeb 75% WP @ 2.5g per litre of water. For systemic control, Azoxystrobin + Difenoconazole @ 1ml/L is recommended.",
    },
    duration: 11,
  },
  {
    q: {
      mr: "डाळिंबावरील तेल्या रोगाचा प्रादुर्भाव कसा रोखावा?",
      hi: "अनार में तेलिया (जीवाणु रोग) की रोकथाम कैसे करें?",
      en: "How to prevent bacterial blight (Telya) in pomegranate?",
    },
    crop: { mr: "डाळिंब", hi: "अनार", en: "Pomegranate" },
    ans: {
      mr: "स्ट्रेप्टोसायक्लिन 0.5 ग्रॅम + कॉपर ऑक्सीक्लोराईड 2.5 ग्रॅम प्रति लिटर पाण्यात मिसळून फवारा. रोगट फांद्या छाटून बोर्डो पेस्ट लावा.",
      hi: "स्ट्रेप्टोसाइक्लिन 0.5 ग्राम + कॉपर ऑक्सीक्लोराइड 2.5 ग्राम प्रति लीटर पानी में मिलाकर स्प्रे करें। रोगग्रस्त टहनियों की छंटाई कर बोर्डो लेप लगाएं।",
      en: "Spray Streptocycline @ 0.5g + Copper Oxychloride @ 2.5g per litre water. Prune infected branches and apply 10% Bordeaux paste.",
    },
    duration: 14,
  },
  {
    q: {
      mr: "उद्या नाशिकमध्ये फवारणीसाठी हवामान अनुकूल आहे का?",
      hi: "क्या कल नासिक में कीटनाशक छिड़काव के लिए मौसम अनुकूल है?",
      en: "Is the weather suitable for spraying in Nashik tomorrow?",
    },
    crop: { mr: "हवामान", hi: "मौसम", en: "Weather" },
    ans: {
      mr: "होय! पुढील 48 तासांत पावसाची शक्यता 0%. दुपारी 4:30 ते 6:30 दरम्यान फवारणीसाठी 100% अनुकूल वातावरण राहील.",
      hi: "हाँ! अगले 48 घंटों में बारिश की संभावना 0% है। दोपहर 4:30 से शाम 6:30 के बीच छिड़काव के लिए मौसम पूरी तरह अनुकूल रहेगा।",
      en: "Yes! 0% chance of rain in the next 48 hours. The window between 4:30 PM and 6:30 PM is 100% optimal for spray absorption.",
    },
    duration: 9,
  },
];

export function Home({ onNavigate }: { onNavigate: (id: PageId, slug?: string) => void }) {
  const { t, lang } = useI18n();
  const h: any = t.home;
  const lKey = (lang === "hi" ? "hi" : lang === "en" ? "en" : "mr") as "mr" | "hi" | "en";

  const [selectedCropIndex, setSelectedCropIndex] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [isScanning, setIsScanning] = useState(false);
  const [activeVoiceIndex, setActiveVoiceIndex] = useState(0);
  const [isPlayingVoice, setIsPlayingVoice] = useState(false);
  const [voiceProgress, setVoiceProgress] = useState(0);
  const [acreage, setAcreage] = useState(5);
  const [selectedDemoDistrict, setSelectedDemoDistrict] = useState<string>("सोलापूर");
  const rootRef = useRef<HTMLDivElement>(null);

  const selectedCrop = VISION_DEMO_CROPS[selectedCropIndex] || VISION_DEMO_CROPS[0];
  const selectedVoice = SAMPLE_VOICE_QUERIES[activeVoiceIndex] || SAMPLE_VOICE_QUERIES[0];
  const savings = acreage * 4200;

  // Zero-rerender parallax tracking via CSS custom properties
  useEffect(() => {
    let raf = 0;
    const handleMouseMove = (e: MouseEvent) => {
      if (raf) return;
      raf = window.requestAnimationFrame(() => {
        raf = 0;
        const el = rootRef.current;
        if (!el) return;
        const px = (e.clientX / window.innerWidth - 0.5) * 24;
        const py = (e.clientY / window.innerHeight - 0.5) * 24;
        el.style.setProperty("--px", `${px.toFixed(1)}px`);
        el.style.setProperty("--py", `${py.toFixed(1)}px`);
      });
    };
    window.addEventListener("mousemove", handleMouseMove, { passive: true });
    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);

  // Voice playback progress + optional Web Speech preview
  useEffect(() => {
    if (!isPlayingVoice) {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        try { window.speechSynthesis.cancel(); } catch {}
      }
      return;
    }
    setVoiceProgress(0);
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(selectedVoice.ans[lKey]);
        u.lang = lKey === "hi" ? "hi-IN" : lKey === "en" ? "en-IN" : "mr-IN";
        u.rate = 0.98;
        window.speechSynthesis.speak(u);
      } catch {}
    }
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
    return () => {
      clearInterval(interval);
    };
  }, [isPlayingVoice, activeVoiceIndex, selectedVoice.duration, lKey]);

  const handleCropSelect = (idx: number) => {
    setSelectedCropIndex(idx);
    setIsScanning(true);
    setTimeout(() => setIsScanning(false), 1600);
  };

  const handleVoicePlay = (idx: number) => {
    if (idx === activeVoiceIndex && isPlayingVoice) {
      setIsPlayingVoice(false);
      setVoiceProgress(0);
      return;
    }
    setActiveVoiceIndex(idx);
    setIsPlayingVoice(true);
  };

  return (
    <div ref={rootRef} className="relative overflow-hidden bg-[#030706] min-h-screen font-sans antialiased w-full max-w-[100vw]">
      {/* ═══ PREMIUM AMBIENT LIGHTING & ARCHITECTURAL GRID ═══ */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden z-0 max-w-full">
        <div className="hero-grid-bg absolute inset-0 opacity-75" />
        <div
          className="hidden sm:block absolute top-[-18%] left-[-8%] h-[620px] lg:h-[820px] w-[620px] lg:w-[820px] rounded-full opacity-[0.11]"
          style={{
            background: "radial-gradient(circle, #10b981 0%, transparent 70%)",
            transform: "translate(calc(var(--px, 0px) * 0.5), calc(var(--py, 0px) * 0.5))",
            transition: "transform 0.35s ease-out",
          }}
        />
        <div
          className="hidden sm:block absolute top-[26%] right-[-10%] h-[520px] lg:h-[700px] w-[520px] lg:w-[700px] rounded-full opacity-[0.08]"
          style={{
            background: "radial-gradient(circle, #D6FF3A 0%, transparent 70%)",
            transform: "translate(calc(var(--px, 0px) * -0.35), calc(var(--py, 0px) * -0.35))",
            transition: "transform 0.35s ease-out",
          }}
        />
        <div
          className="absolute bottom-[-10%] left-[10%] sm:left-[30%] h-[400px] sm:h-[600px] w-[400px] sm:w-[600px] rounded-full opacity-[0.05]"
          style={{
            background: "radial-gradient(circle, #06b6d4 0%, transparent 70%)",
          }}
        />
      </div>

      {/* Premium grain texture overlay */}
      <div
        className="pointer-events-none fixed inset-0 opacity-[0.015] z-0 max-w-full"
        style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)'/%3E%3C/svg%3E")`,
        }}
      />

      {/* ═══ 1. HERO SECTION ═══ */}
      <section className="relative z-10 overflow-hidden pt-3 pb-14 sm:pt-6 sm:pb-24 lg:pt-8 lg:pb-28 w-full max-w-[100vw]">
        <div className="mx-auto max-w-[1400px] px-3.5 sm:px-6 lg:px-8">
          <div className="grid items-center gap-8 lg:grid-cols-12 lg:gap-12">
            {/* Left: Hero Content */}
            <div className="relative z-20 lg:col-span-6">
              {/* Premium badge */}
              <div className="inline-flex items-center gap-2 sm:gap-3 rounded-full border border-emerald-500/20 bg-gradient-to-r from-emerald-500/[0.08] to-lime-500/[0.05] px-3.5 py-1.5 backdrop-blur-md max-w-full">
                <span className="relative flex h-2 w-2 shrink-0">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#D6FF3A] opacity-75" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-[#D6FF3A]" />
                </span>
                <span className="font-mono text-[10.5px] sm:text-[11px] font-bold uppercase tracking-wider text-white shrink-0">
                  {COMPANY.product} V2.0
                </span>
                <span className="h-3 w-px bg-white/20" />
                <span className="font-mono text-[10.5px] sm:text-[11px] font-medium text-[#D6FF3A] truncate">
                  18.12M Edge SLM
                </span>
                <span className="hidden sm:inline-block h-3 w-px bg-white/20" />
                <span className="hidden sm:inline-block text-[11px] text-zinc-400 shrink-0">
                  {lKey === "hi" ? "बहुभाषी कृषि AI" : lKey === "en" ? "Vernacular AI" : "मराठी व बहुभाषिक कृषी AI"}
                </span>
              </div>

              {/* Main headline */}
              <h1 className="mt-4 sm:mt-6">
                <span className="block text-[clamp(2.1rem,6.5vw,4.5rem)] font-bold leading-[0.98] tracking-tight text-white break-words">
                  <span className="bg-gradient-to-br from-white via-white to-zinc-400 bg-clip-text text-transparent">
                    {COMPANY.product}
                  </span>
                </span>
                <span className="mt-3 sm:mt-4 block text-[clamp(1.4rem,4.2vw,2.75rem)] font-bold leading-tight tracking-tight break-words">
                  <span className="bg-gradient-to-r from-emerald-300 via-[#D6FF3A] to-lime-300 bg-clip-text text-transparent">
                    {lKey === "hi"
                      ? "किसानों का सबसे बुद्धिमान"
                      : lKey === "en"
                      ? "Intelligent Agri AI Companion"
                      : "महाराष्ट्रातील शेतकऱ्यांचे"}
                  </span>
                  <br className="hidden sm:block" />{" "}
                  <span className="text-white">
                    {lKey === "hi"
                      ? "विश्वसनीय AI साथी"
                      : lKey === "en"
                      ? "Built for Bharat & Field Use"
                      : "विश्वासू AI साथीदार"}
                  </span>
                </span>
              </h1>

              {/* Description */}
              <p className="mt-4 sm:mt-6 max-w-lg text-[15px] sm:text-[17px] leading-relaxed text-zinc-400">
                {h.heroSub ||
                  (lKey === "hi"
                    ? "फसल रोग पहचान, मंडी भाव, मौसम और सटीक स्प्रे सलाह — सीधे खेत पर ऑफलाइन और बिना इंटरनेट।"
                    : lKey === "en"
                    ? "Crop disease detection, APMC mandi rates, live weather, and scientific spray advisory — fast and offline on your farm."
                    : "पिकावरील रोग ओळखणे, बाजारभाव, हवामान आणि अचूक फवारणी सल्ला — 100% मराठीत आणि थेट शेतावर ऑफलाइन.")}
              </p>

              {/* Trust badge */}
              <div className="mt-3.5 sm:mt-4 inline-flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/[0.06] px-3 py-1.5 max-w-full">
                <svg className="h-4 w-4 text-emerald-400 shrink-0" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M2.166 4.999A11.954 11.954 0 0010 1.944 11.954 11.954 0 0017.834 5c.11.65.166 1.32.166 2.001 0 5.225-3.34 9.67-8 11.317C5.34 16.67 2 12.225 2 7c0-.682.057-1.35.166-2.001zm11.541 3.708a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                </svg>
                <span className="font-mono text-[11px] sm:text-[12px] font-semibold text-emerald-300 truncate">
                  {lKey === "hi" ? "ICAR · CIBRC प्रमाणित · शून्य भ्रम" : lKey === "en" ? "ICAR · CIBRC Certified · Zero Hallucination" : "ICAR · CIBRC प्रमाणित · Zero Hallucination"}
                </span>
              </div>

              {/* CTAs */}
              <div className="mt-7 sm:mt-10 flex flex-col gap-3 sm:flex-row sm:items-center relative z-20 w-full">
                <a
                  href={CHAT_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full bg-gradient-to-r from-emerald-400 to-lime-300 px-6 sm:px-8 py-3.5 sm:py-4 text-[14.5px] sm:text-[15px] font-bold text-black shadow-[0_0_40px_rgba(132,204,22,0.3)] transition-all hover:shadow-[0_0_60px_rgba(132,204,22,0.5)] hover:scale-[1.02] active:scale-[0.98] cursor-pointer w-full sm:w-auto"
                >
                  <span className="relative z-10">
                    {h.ctaChat || (lKey === "hi" ? "AI Krushi Mitra मुफ्त आज़माएँ" : lKey === "en" ? "Try AI Krushi Mitra Chat Free" : "AI Krushi Mitra मोफत वापरा")}
                  </span>
                  <svg className="relative z-10 h-5 w-5 transition-transform group-hover:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" />
                  </svg>
                  <div className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-lime-300 to-emerald-400 transition-transform duration-500 group-hover:translate-x-0" />
                </a>

                <a
                  href="#vision-demo"
                  className="group inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.03] px-6 sm:px-7 py-3.5 sm:py-4 text-[14.5px] sm:text-[15px] font-semibold text-zinc-200 backdrop-blur-md transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] hover:text-white w-full sm:w-auto"
                >
                  <span className="text-lg">🔬</span>
                  <span>{lKey === "hi" ? "Vision AI V2 परीक्षण" : lKey === "en" ? "Test Vision AI V2" : "Vision AI V2 चाचणी"}</span>
                  <span className="ml-1 text-emerald-400 transition-transform group-hover:translate-y-0.5">↓</span>
                </a>
              </div>

              {/* Quick trust pills */}
              <div className="mt-6 sm:mt-8 flex flex-wrap items-center gap-2 sm:gap-2.5">
                {[
                  { icon: "⚡", text: "20ms Edge SLM" },
                  { icon: "🎙️", text: lKey === "hi" ? "मल्टीलिंगुअल वॉइस" : lKey === "en" ? "Marathi/Hindi/EN Voice" : "मराठी व्हॉईस" },
                  { icon: "📱", text: lKey === "hi" ? "WhatsApp बॉट" : lKey === "en" ? "WhatsApp Bot" : "WhatsApp बॉट" },
                  { icon: "📶", text: lKey === "hi" ? "ऑफलाइन मोड" : lKey === "en" ? "Offline Edge Mode" : "ऑफलाइन मोड" },
                ].map((pill) => (
                  <span
                    key={pill.text}
                    className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.02] px-2.5 sm:px-3 py-1 sm:py-1.5 text-[11px] sm:text-[12px] text-zinc-400 backdrop-blur-sm"
                  >
                    <span>{pill.icon}</span>
                    <span>{pill.text}</span>
                  </span>
                ))}
              </div>

              {/* Metrics */}
              <div className="mt-8 sm:mt-12 grid grid-cols-2 gap-2.5 sm:gap-4 sm:grid-cols-4">
                {[
                  { icon: "🌱", value: "30+", label: lKey === "hi" ? "प्रमुख फसलें" : lKey === "en" ? "Major Crops" : "प्रमुख पिके" },
                  { icon: "⚡", value: "Multi-Agent", label: lKey === "hi" ? "कृषि ग्राफ ऑर्केस्ट्रेशन" : lKey === "en" ? "Agri Graph Engine" : "कृषी आलेख प्रणाली" },
                  { icon: "🌐", value: "३ भाषा", label: lKey === "hi" ? "मराठी • हिंदी • English" : lKey === "en" ? "MR • HI • EN" : "मराठी • हिंदी • English" },
                  { icon: "📜", value: "ICAR / CIBRC", label: lKey === "hi" ? "प्रमाणित मानक" : lKey === "en" ? "Verified Standards" : "प्रमाणित निकष" },
                ].map((s) => (
                  <div
                    key={s.label}
                    className="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-3.5 sm:p-5 backdrop-blur-md transition-all hover:border-white/[0.12] hover:from-white/[0.06]"
                  >
                    <div className="pointer-events-none absolute -right-6 -top-6 h-16 w-16 rounded-full bg-gradient-to-br from-emerald-500/20 to-transparent opacity-0 blur-xl transition-opacity group-hover:opacity-100" />
                    <div className="text-xl sm:text-2xl">{s.icon}</div>
                    <div className="mt-1.5 sm:mt-2 font-mono text-xl sm:text-2xl font-bold tracking-tight text-white">
                      {s.value}
                    </div>
                    <div className="mt-0.5 sm:mt-1 text-[10.5px] sm:text-[11px] text-zinc-500">{s.label}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Right: INTERACTIVE VISION V2 PLAYGROUND */}
            <div id="vision-demo" className="relative z-10 lg:col-span-6 w-full max-w-full">
              {/* Decorative glow behind terminal (POINTER-EVENTS-NONE) */}
              <div
                className="hidden sm:block pointer-events-none absolute -inset-8 rounded-[3rem] opacity-50 blur-3xl"
                style={{
                  background: `radial-gradient(circle at center, ${selectedCrop.accent}22, transparent 70%)`,
                  transition: "background 0.5s ease",
                }}
              />


              {/* Terminal container */}
              <div className="relative overflow-hidden rounded-[2rem] border border-white/[0.08] bg-gradient-to-b from-[#0a0f0b] to-[#040604] p-1 shadow-[0_40px_80px_-20px_rgba(0,0,0,0.8)]">
                <div className="pointer-events-none absolute inset-0 rounded-[2rem] bg-gradient-to-b from-white/[0.05] to-transparent" />

                <div className="relative rounded-[1.5rem] sm:rounded-[1.75rem] bg-[#060907] p-3.5 sm:p-5">
                  {/* Header bar */}
                  <div className="flex items-center justify-between border-b border-white/[0.06] pb-3 sm:pb-4 gap-2">
                    <div className="flex items-center gap-2 sm:gap-3 min-w-0">
                      <div className="hidden sm:flex items-center gap-1.5 shrink-0">
                        <div className="h-3 w-3 rounded-full bg-rose-500/80" />
                        <div className="h-3 w-3 rounded-full bg-amber-500/80" />
                        <div className="h-3 w-3 rounded-full bg-emerald-500/80" />
                      </div>
                      <div className="flex items-center gap-2 min-w-0">
                        <div className="flex h-7 w-7 sm:h-8 sm:w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-emerald-400 to-lime-300 text-[13px] sm:text-[14px] shadow-lg shadow-emerald-500/20">
                          🔬
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className="text-[12px] sm:text-[13px] font-bold text-white truncate">
                              Vision Intelligence
                            </span>
                            <span className="rounded-full bg-[#D6FF3A] px-1.5 py-0.5 text-[8px] font-black uppercase tracking-wider text-black shrink-0">
                              Live
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse shrink-0" />
                            <span className="font-mono text-[9.5px] sm:text-[10px] text-emerald-400/80 truncate">
                              Multi-Organ Localizer · V2
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => setShowHeatmap(!showHeatmap)}
                      className={`flex items-center gap-1.5 rounded-lg px-2.5 sm:px-3 py-1 sm:py-1.5 text-[10.5px] sm:text-[11px] font-semibold border transition-all shrink-0 ${
                        showHeatmap
                          ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
                          : "border-white/[0.08] bg-white/[0.03] text-zinc-400 hover:bg-white/[0.06] hover:text-white"
                      }`}
                    >
                      <span>{showHeatmap ? "🔥" : "🧠"}</span>
                      <span>Grad-CAM</span>
                    </button>
                  </div>

                  {/* Crop switcher */}
                  <div className="mt-3.5 sm:mt-4 flex gap-1.5 overflow-x-auto pb-1 no-scrollbar max-w-full">
                    {VISION_DEMO_CROPS.map((crop, idx) => (
                      <button
                        key={crop.id}
                        type="button"
                        onClick={() => handleCropSelect(idx)}
                        className={`relative shrink-0 flex items-center gap-1.5 sm:gap-2 rounded-xl px-3 sm:px-4 py-1.5 sm:py-2 text-[11.5px] sm:text-[12px] font-semibold transition-all ${
                          selectedCropIndex === idx
                            ? "bg-white text-black shadow-lg"
                            : "border border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:bg-white/[0.05] hover:text-zinc-200"
                        }`}
                      >
                        <span className="text-[13px] sm:text-[14px]">{crop.icon}</span>
                        <span>{crop.name[lKey].split(" ")[0]}</span>
                        {selectedCropIndex === idx && (
                          <span className="absolute inset-x-0 -bottom-px h-0.5 bg-gradient-to-r from-emerald-400 to-lime-300" />
                        )}
                      </button>
                    ))}
                  </div>

                  {/* Scan viewport */}
                  <div className="relative mt-3.5 sm:mt-4 overflow-hidden rounded-2xl border border-white/[0.08] bg-black/60">
                    {isScanning && (
                      <>
                        <div className="pointer-events-none absolute inset-x-0 top-0 z-30 h-0.5 bg-gradient-to-r from-transparent via-[#D6FF3A] to-transparent shadow-[0_0_16px_#D6FF3A] animate-scan-line" />
                        <div className="pointer-events-none absolute inset-0 z-20 bg-gradient-to-b from-emerald-500/15 via-transparent to-transparent animate-pulse" />
                      </>
                    )}

                    <div className="relative flex min-h-[240px] sm:min-h-[268px] flex-col justify-between p-4 sm:p-5 transition-all duration-500 overflow-hidden bg-[#060907]">
                      {/* Real Crop Specimen Photo Backdrop */}
                      <img
                        key={selectedCrop.id}
                        src={selectedCrop.image}
                        alt={selectedCrop.disease[lKey]}
                        className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-55 transition-all duration-700 scale-[1.03]"
                      />
                      {/* Cinematic Dark Gradient Scrim for Razor-Sharp Text Legibility */}
                      <div
                        className="pointer-events-none absolute inset-0 transition-all duration-500"
                        style={{
                          background: `linear-gradient(180deg, rgba(4,8,5,0.72) 0%, rgba(4,8,5,0.28) 42%, rgba(4,8,5,0.92) 86%, rgba(4,8,5,0.98) 100%), radial-gradient(circle at 60% 40%, ${selectedCrop.accent}24, transparent 70%)`,
                        }}
                      />

                      {/* HUD Lesion Bounding Box + Corner Reticle */}
                      <div
                        className="pointer-events-none absolute z-10 rounded-xl border border-dashed border-[#D6FF3A]/65 bg-[#D6FF3A]/[0.04] transition-all duration-500"
                        style={{
                          top: selectedCrop.bbox.top,
                          left: selectedCrop.bbox.left,
                          width: selectedCrop.bbox.width,
                          height: selectedCrop.bbox.height,
                        }}
                      >
                        <span className="absolute -top-0.5 -left-0.5 h-2.5 w-2.5 border-t-2 border-l-2 border-[#D6FF3A] rounded-tl" />
                        <span className="absolute -top-0.5 -right-0.5 h-2.5 w-2.5 border-t-2 border-r-2 border-[#D6FF3A] rounded-tr" />
                        <span className="absolute -bottom-0.5 -left-0.5 h-2.5 w-2.5 border-b-2 border-l-2 border-[#D6FF3A] rounded-bl" />
                        <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 border-b-2 border-r-2 border-[#D6FF3A] rounded-br" />
                        <span className="absolute -top-5 left-0 rounded bg-black/80 px-1.5 py-0.5 font-mono text-[8.5px] font-bold uppercase tracking-wider text-[#D6FF3A] border border-[#D6FF3A]/30 backdrop-blur-sm whitespace-nowrap">
                          {selectedCrop.organ[lKey]} · {selectedCrop.organConf}%
                        </span>
                      </div>

                      {/* Multi-layer Grad-CAM++ Thermal Activation Overlay */}
                      {showHeatmap && (
                        <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center">
                          <div
                            className="h-36 w-36 sm:h-44 sm:w-44 rounded-full blur-md opacity-80 animate-pulse"
                            style={{
                              background: `radial-gradient(circle, rgba(239,68,68,0.68) 0%, rgba(245,158,11,0.52) 32%, ${selectedCrop.accent}35 58%, transparent 74%)`,
                            }}
                          />
                          <div className="absolute bottom-3 right-3 rounded-md border border-rose-500/40 bg-black/75 px-2 py-0.5 font-mono text-[8.5px] font-bold uppercase tracking-wider text-rose-300 backdrop-blur-md">
                            GRAD-CAM++ ACTIVE
                          </div>
                        </div>
                      )}

                      {/* Top badges */}
                      <div className="relative z-20 flex items-start justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                          <span className="rounded-lg border border-white/15 bg-black/75 px-2 py-0.5 sm:px-2.5 sm:py-1 font-mono text-[9.5px] sm:text-[10px] text-emerald-300 backdrop-blur-md">
                            {selectedCrop.organ[lKey]} · {selectedCrop.organConf}%
                          </span>
                          <span
                            className={`rounded-lg border px-2 py-0.5 sm:px-2.5 sm:py-1 font-mono text-[9.5px] sm:text-[10px] backdrop-blur-md ${
                              selectedCrop.severityLevel === "early"
                                ? "border-emerald-500/40 bg-emerald-950/75 text-emerald-300"
                                : selectedCrop.severityLevel === "moderate"
                                ? "border-amber-500/40 bg-amber-950/75 text-amber-300"
                                : "border-rose-500/40 bg-rose-950/75 text-rose-300"
                            }`}
                          >
                            {selectedCrop.severity}% · {selectedCrop.severityLabel[lKey]}
                          </span>
                        </div>
                        <div className="flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-950/80 px-2 py-0.5 sm:px-2.5 sm:py-1 backdrop-blur-md shrink-0 shadow-lg">
                          <svg className="h-3 w-3 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
                            <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
                          </svg>
                          <span className="font-mono text-[10.5px] sm:text-[11px] font-bold text-emerald-300">
                            {selectedCrop.confidence}%
                          </span>
                        </div>
                      </div>

                      {/* Diagnosis result */}
                      <div className="relative z-20 mt-auto pt-12">
                        <div className="flex items-center gap-2 font-mono text-[9.5px] sm:text-[10px] text-zinc-400 truncate">
                          <span className="inline-flex h-1.5 w-1.5 rounded-full bg-[#D6FF3A] shrink-0" />
                          <span>{selectedCrop.route}</span>
                          <span className="text-zinc-600">·</span>
                          <span className="truncate text-emerald-300/90">{selectedCrop.routeDetails}</span>
                        </div>
                        <div className="mt-1 flex items-center gap-2">
                          <h3 className="text-base sm:text-lg font-bold text-white drop-shadow">{selectedCrop.disease[lKey]}</h3>
                        </div>
                        <div className="text-[11px] sm:text-[12px] text-zinc-300 font-mono">{selectedCrop.diseaseEn}</div>
                        <p className="mt-1.5 text-[11.5px] sm:text-[12px] leading-relaxed text-zinc-300 line-clamp-2">
                          {selectedCrop.symptoms[lKey]}
                        </p>
                      </div>
                    </div>

                    {/* IPM Prescription Card */}
                    <div className="border-t border-white/[0.06] bg-gradient-to-b from-emerald-950/30 to-transparent p-4 sm:p-5">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <div className="flex h-6 w-6 sm:h-7 sm:w-7 items-center justify-center rounded-lg bg-emerald-500/15 text-[11px] sm:text-[12px]">
                            💊
                          </div>
                          <span className="text-[10px] sm:text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                            ICAR-CIBRC Prescription
                          </span>
                        </div>
                        <div className="flex items-center gap-2 sm:gap-3 font-mono text-[9px] sm:text-[10px] text-zinc-500 shrink-0">
                          <span className="flex items-center gap-1">
                            <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                            PHI: {selectedCrop.phi[lKey]}
                          </span>
                          <span className="flex items-center gap-1">
                            <span className="h-1.5 w-1.5 rounded-full bg-rose-400" />
                            REI: {selectedCrop.rei[lKey]}
                          </span>
                        </div>
                      </div>
                      <div className="mt-2.5 sm:mt-3 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] p-3 sm:p-3.5">
                        <div className="text-[12px] sm:text-[13px] font-semibold text-white">
                          {selectedCrop.cibrcSpray[lKey]}
                        </div>
                        <div className="mt-0.5 sm:mt-1 text-[10.5px] sm:text-[11px] text-zinc-400">
                          {lKey === "hi" ? "अथवा: " : lKey === "en" ? "Alt: " : "किंवा: "} {selectedCrop.altSpray[lKey]}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="mt-3.5 sm:mt-4 flex items-center gap-2 sm:gap-3">
                    <button
                      type="button"
                      onClick={() => handleCropSelect(selectedCropIndex)}
                      className="flex flex-1 items-center justify-center gap-1.5 sm:gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] py-2.5 sm:py-3 text-[12px] sm:text-[13px] font-semibold text-zinc-300 transition-all hover:border-white/[0.16] hover:bg-white/[0.06] hover:text-white cursor-pointer"
                    >
                      <svg className="h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                      </svg>
                      <span>{lKey === "hi" ? "फिर से स्कैन करें" : lKey === "en" ? "Scan Again" : "पुन्हा स्कॅन करा"}</span>
                    </button>
                    <a
                      href={CHAT_URL}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="group relative flex flex-1 items-center justify-center gap-1.5 sm:gap-2 overflow-hidden rounded-xl bg-gradient-to-r from-[#D6FF3A] to-emerald-300 py-2.5 sm:py-3 text-[12px] sm:text-[13px] font-bold text-black shadow-lg shadow-[#D6FF3A]/20 transition-all hover:shadow-[#D6FF3A]/40 cursor-pointer"
                    >
                      <span className="relative z-10">{lKey === "hi" ? "अपना फोटो भेजें" : lKey === "en" ? "Send Your Photo" : "तुमचा फोटो पाठवा"}</span>
                      <svg className="relative z-10 h-4 w-4 shrink-0 transition-transform group-hover:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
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

      {/* ═══ 2.5 INTERACTIVE CONTINUOUS CONVERSATION & CLARIFICATION PREVIEW ═══ */}
      <section className="relative py-12 sm:py-20 border-t border-white/[0.06] bg-[#070D09]">
        <div className="mx-auto max-w-[1200px] px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-14">
            {/* Left: Capability description */}
            <div className="lg:col-span-5">
              <div className="inline-flex items-center gap-2 rounded-full border border-amber-400/25 bg-amber-400/[0.08] px-3.5 py-1">
                <span className="text-[13px]">📍</span>
                <span className="font-mono text-[10.5px] font-bold uppercase tracking-wider text-amber-300">
                  {lKey === "hi" ? "सतत संवाद और संदर्भ" : lKey === "en" ? "Contextual Clarification" : "अखंड संवाद व संदर्भ"}
                </span>
              </div>
              <h2 className="mt-4 text-[clamp(1.8rem,3.5vw,2.75rem)] font-bold leading-tight tracking-tight text-white">
                {lKey === "hi" ? "अधूरे सवाल पर भटके नहीं," : lKey === "en" ? "A clearer next step," : "अपूर्ण प्रश्नावर अडखळू नका,"}
                <br />
                <span className="bg-gradient-to-r from-amber-300 via-lime-300 to-emerald-300 bg-clip-text text-transparent">
                  {lKey === "hi" ? "सटीक संदर्भ के साथ सही उत्तर" : lKey === "en" ? "Rooted in your farm's context" : "अचूक संदर्भ टिकवून योग्य सल्ला"}
                </span>
              </h2>
              <p className="mt-4 text-[15px] leading-relaxed text-zinc-400">
                {lKey === "hi"
                  ? "यदि आप मौसम या स्प्रे के बारे में पूछते हैं और जिले का उल्लेख छूट जाता है, तो AI Krushi Mitra तुरंत स्पष्टीकरण मांगता है और संदर्भ बनाए रखता है।"
                  : lKey === "en"
                  ? "When local conditions matter, the assistant asks for your missing district and preserves the entire conversation context across turns."
                  : "पाऊस, हवामान किंवा फवारणी विचारताना जिल्ह्याचा उल्लेख राहिल्यास, AI Krushi Mitra लगेच जिल्हा विचारतो आणि आधीचा संवाद टिकवून ठेवतो."}
              </p>

              {/* 2 Core Principles */}
              <div className="mt-6 space-y-3">
                <div className="flex items-start gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <span className="mt-0.5 text-base">🌱</span>
                  <div>
                    <div className="text-[13px] font-semibold text-white">
                      {lKey === "hi" ? "एक बातचीत, उपयोगी संदर्भ" : lKey === "en" ? "One conversation, useful context" : "एक अखंड संवाद, उपयुक्त संदर्भ"}
                    </div>
                    <div className="text-[11px] text-zinc-400">
                      {lKey === "hi" ? "जिला और फसल का विवरण सत्र में याद रहता है।" : lKey === "en" ? "District and crop stay scoped to the session." : "जिल्हा व पिकाचा संदर्भ सत्रात कायम राहतो."}
                    </div>
                  </div>
                </div>
                <div className="flex items-start gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <span className="mt-0.5 text-base">🔎</span>
                  <div>
                    <div className="text-[13px] font-semibold text-white">
                      {lKey === "hi" ? "सत्यापित स्रोत और तारीख" : lKey === "en" ? "Sources you can inspect" : "तपासण्यायोग्य स्रोत व तारीख"}
                    </div>
                    <div className="text-[11px] text-zinc-400">
                      {lKey === "hi" ? "ICAR, CIBRC और मौसम डेटा का स्रोत व अवलोकन।" : lKey === "en" ? "Shows agronomic publication and observation date." : "ICAR, CIBRC आणि हवामान निरीक्षणाची अचूक तारीख."}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Right: The Light Paper Preview Card */}
            <div className="lg:col-span-7">
              {/* Paper Card */}
              <div className="relative rounded-[22px] bg-[#F1F2E8] p-6 sm:p-7 text-[#14271C] shadow-[0_24px_60px_rgba(0,0,0,0.5)] border border-[#D7DEC9]">
                <div className="flex items-center justify-between border-b border-[#CBD4C7] pb-3.5">
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-[#2E7D32]" />
                    <strong className="text-[14px] font-bold text-[#14271C]">
                      {lKey === "hi" ? "आपकी खेती, आपका सवाल" : lKey === "en" ? "Your farm, your question" : "आपली शेती, आपला प्रश्न"}
                    </strong>
                  </div>
                  <span className="rounded-full bg-[#2E7D32]/10 px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#2E7D32]">
                    {lKey === "hi" ? "उदाहरण संवाद · स्नैपशॉट" : lKey === "en" ? "Interactive Demo" : "उदाहरण संवाद · स्नॅपशॉट"}
                  </span>
                </div>

                {/* Question bubble */}
                <div className="my-4 ml-6 sm:ml-12 rounded-2xl bg-[#E0E6D6] p-4 text-[14.5px] sm:text-[15.5px] leading-relaxed text-[#14271C] shadow-sm">
                  {lKey === "hi"
                    ? "बरसात और बादलों वाले मौसम में कीटनाशक छिड़काव करते समय क्या सावधानी बरतें?"
                    : lKey === "en"
                    ? "What precautions should I take before spraying pesticide during rainy and cloudy weather?"
                    : "पाऊस आणि ढगाळ हवामानात कीटकनाशक फवारणी करताना काय काळजी घ्यावी?"}
                </div>

                {/* AI Clarification response */}
                <div className="my-3 rounded-2xl bg-white p-4 sm:p-5 border border-[#D7DEC9] shadow-sm">
                  <div className="flex items-center gap-2 text-[12px] font-bold text-[#2E7D32]">
                    <span>🌿 AI Krushi Mitra</span>
                    <span className="rounded bg-[#EAF2E5] px-1.5 py-0.5 text-[9.5px] text-[#2E7D32]">Clarification</span>
                  </div>
                  <p className="mt-2 text-[14.5px] sm:text-[15.5px] font-semibold text-[#14271C]">
                    {lKey === "hi"
                      ? "स्थानीय मौसम और सटीक वर्षा पूर्वानुमान देखने के लिए आपका जिला कौन सा है?"
                      : lKey === "en"
                      ? "To check local rain probability and forecast, which district is your farm located in?"
                      : "स्थानिक पाऊस व हवामानाचा अंदाज तपासण्यासाठी आपला जिल्हा कोणता आहे?"}
                  </p>

                  {/* Interactive District Chips */}
                  <div className="mt-3.5 flex flex-wrap gap-2">
                    {[
                      { id: "solapur", mr: "सोलापूर", hi: "सोलापुर", en: "Solapur" },
                      { id: "pune", mr: "पुणे", hi: "पुणे", en: "Pune" },
                      { id: "nashik", mr: "नाशिक", hi: "नासिक", en: "Nashik" },
                      { id: "latur", mr: "लातूर", hi: "लातूर", en: "Latur" },
                    ].map((d) => (
                      <button
                        key={d.id}
                        type="button"
                        onClick={() => setSelectedDemoDistrict(d[lKey as "mr" | "hi" | "en"] || d.mr)}
                        className={`min-h-[38px] rounded-lg border px-3 py-1.5 text-[13px] font-semibold transition-all ${
                          selectedDemoDistrict === (d[lKey as "mr" | "hi" | "en"] || d.mr)
                            ? "border-[#2E7D32] bg-[#2E7D32] text-white shadow-sm"
                            : "border-[#9FAD98] bg-[#F7F8F2] text-[#14271C] hover:bg-[#EAF2E5]"
                        }`}
                      >
                        📍 {d[lKey as "mr" | "hi" | "en"] || d.mr}
                      </button>
                    ))}
                  </div>

                  {/* Dynamic Resolution Box */}
                  {selectedDemoDistrict && (
                    <div className="mt-3.5 rounded-xl border border-[#2E7D32]/30 bg-[#EAF2E5] p-3 text-[13px] leading-relaxed text-[#14271C] animate-[fade-in_0.2s_ease]">
                      <div className="font-bold text-[#1B5E20]">
                        ✓ {selectedDemoDistrict} {lKey === "hi" ? "का संदर्भ चुना गया:" : lKey === "en" ? "selected:" : "निवडला:"}
                      </div>
                      <p className="mt-1 text-[12.5px] text-[#2D3E33]">
                        {lKey === "hi"
                          ? `${selectedDemoDistrict} में अगले 48 घंटों में 35% बारिश की संभावना है। यदि आज स्प्रे करना जरूरी हो तो स्टीकर (Spreader/Sticker) का इस्तेमाल करें या बारिश रुकने तक 2 दिन रुकें।`
                          : lKey === "en"
                          ? `In ${selectedDemoDistrict}, 35% rain probability in next 48h. Postpone foliar spray by 2 days or use an approved silicone spreader.`
                          : `${selectedDemoDistrict} मध्ये पुढील ४८ तासांत ३५% पावसाची शक्यता. फवारणी २ दिवस पुढे ढकलावी किंवा सिलिकॉन स्प्रेडरचा वापर करावा.`}
                      </p>
                    </div>
                  )}
                </div>

                <div className="mt-4 flex flex-col sm:flex-row items-center justify-between gap-3 pt-3 border-t border-[#CBD4C7]">
                  <span className="text-[12px] text-[#526448]">
                    {lKey === "hi"
                      ? "अगले सवाल में यह जिला संदर्भ बना रहेगा।"
                      : lKey === "en"
                      ? "Conversation continuity is preserved across turns."
                      : "पुढील प्रश्नात हा जिल्हा संदर्भ कायम राहील."}
                  </span>
                  <a
                    href={CHAT_URL}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-[#2E7D32] px-4 py-2 text-[12.5px] font-bold text-white shadow-sm transition hover:bg-[#1B5E20]"
                  >
                    <span>{lKey === "hi" ? "चैट ऐप में पूरा सवाल पूछें" : lKey === "en" ? "Ask full question in Chat" : "चॅट ॲपमध्ये थेट विचारा"}</span>
                    <span>↗</span>
                  </a>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ═══ 3. VOICE ASSISTANT DEMO ═══ */}
      <section className="relative border-y border-white/[0.06] bg-gradient-to-b from-black/40 via-[#050a07] to-black/40 py-16 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-4 sm:px-6 lg:px-8">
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
                {lKey === "hi" ? "टाइपिंग की जरूरत नहीं," : lKey === "en" ? "No typing required," : "टायपिंगची गरज नाही,"}
                <br />
                <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                  {lKey === "hi" ? "सीधे अपनी भाषा में बोलें" : lKey === "en" ? "Speak directly by voice" : "थेट मराठीत बोला"}
                </span>
              </h2>

              <p className="mt-5 text-[16px] leading-relaxed text-zinc-400">
                {lKey === "hi"
                  ? "ग्रामीण बोलियां, फसलों के स्थानीय नाम और कीट-रोगों के उच्चारण को पहचानकर तुरंत सही सलाह।"
                  : lKey === "en"
                  ? "Understands regional dialects, local crop names, and pest terminology with instantaneous voice replies."
                  : "महाराष्ट्रातील ग्रामीण बोलीभाषा, पिकांची स्थानिक नावे आणि कीड-रोगांचे उच्चार अचूक ओळखून तात्काळ उत्तर."}
              </p>

              {/* Dialect badges */}
              <div className="mt-6 flex flex-wrap gap-2">
                {(lKey === "en"
                  ? ["Khandeshi", "Marathwada", "Western MH", "Vidarbha", "Konkan"]
                  : lKey === "hi"
                  ? ["खान्देशी", "मराठवाड़ी", "पश्चिम महाराष्ट्र", "विदर्भ", "कोकण"]
                  : ["खानदेशी", "मराठवाडी", "पश्चिम महाराष्ट्र", "विदर्भ", "कोकण"]
                ).map((dialect) => (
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
              <div className="mt-10 flex items-center gap-1 h-16 pointer-events-none">
                {Array.from({ length: 32 }).map((_, i) => (
                  <div
                    key={i}
                    className={`flex-1 rounded-full transition-colors duration-300 ${
                      isPlayingVoice
                        ? "bg-gradient-to-t from-emerald-500/60 to-[#D6FF3A]"
                        : "bg-gradient-to-t from-emerald-500/25 to-emerald-400/50"
                    }`}
                    style={{
                      height: `${isPlayingVoice ? 26 + Math.sin(i * 0.5) * 34 + (i % 3) * 10 : 18 + Math.sin(i * 0.5) * 12}%`,
                      animation: isPlayingVoice
                        ? `waveform 0.75s ease-in-out ${i * 0.04}s infinite alternate`
                        : `waveform 2.6s ease-in-out ${i * 0.06}s infinite alternate`,
                    }}
                  />
                ))}
              </div>
            </div>

            {/* Right: Interactive voice demo */}
            <div className="lg:col-span-7">
              <div className="relative overflow-hidden rounded-3xl border border-white/[0.06] bg-gradient-to-b from-white/[0.03] to-transparent p-6 backdrop-blur-md">
                <div className="pointer-events-none absolute -inset-px rounded-3xl bg-gradient-to-b from-emerald-500/10 via-transparent to-transparent opacity-50" />

                <div className="relative">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                    {lKey === "hi" ? "नीचे से प्रश्न चुनें · AI उत्तर सुनें" : lKey === "en" ? "Select a question below · Listen to AI response" : "खालीलपैकी प्रश्न निवडा · AI उत्तर ऐका"}
                  </div>

                  {/* Voice queries grid */}
                  <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                    {SAMPLE_VOICE_QUERIES.map((vq, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => handleVoicePlay(idx)}
                        className={`group relative flex items-start gap-3 rounded-2xl border p-4 text-left transition-all cursor-pointer ${
                          activeVoiceIndex === idx && isPlayingVoice
                            ? "border-[#D6FF3A]/40 bg-[#D6FF3A]/[0.06]"
                            : "border-white/[0.06] bg-white/[0.02] hover:border-white/[0.12] hover:bg-white/[0.04]"
                        }`}
                      >
                        <div
                          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-[14px] transition-all ${
                            activeVoiceIndex === idx && isPlayingVoice
                              ? "bg-[#D6FF3A] text-black"
                              : "bg-white/[0.06] text-zinc-400 group-hover:bg-white/[0.1] group-hover:text-white"
                          }`}
                        >
                          {activeVoiceIndex === idx && isPlayingVoice ? "🔊" : "🎤"}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="text-[13px] font-medium leading-snug text-zinc-200 line-clamp-2">
                            {vq.q[lKey]}
                          </div>
                          <div className="mt-1.5 flex items-center gap-2">
                            <span className="rounded-md bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[9px] font-bold text-emerald-400">
                              {vq.crop[lKey]}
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
                    <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        <button
                          type="button"
                          onClick={() => handleVoicePlay(activeVoiceIndex)}
                          className={`flex h-11 w-11 items-center justify-center rounded-full transition-all cursor-pointer ${
                            isPlayingVoice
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
                              {COMPANY.product} Voice
                            </span>
                            {isPlayingVoice && (
                              <span className="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5">
                                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                                <span className="font-mono text-[9px] font-bold text-emerald-400">
                                  {lKey === "hi" ? "बोल रहा है" : lKey === "en" ? "Speaking" : "बोलत आहे"}
                                </span>
                              </span>
                            )}
                          </div>
                          <div className="mt-0.5 font-mono text-[10px] text-zinc-500">
                            Neural Regional TTS · {selectedVoice.duration}s
                          </div>
                        </div>
                      </div>

                      {/* Equalizer */}
                      <div className="flex items-end gap-0.5 h-8 pointer-events-none">
                        {Array.from({ length: 5 }).map((_, i) => (
                          <div
                            key={i}
                            className={`w-1 rounded-full transition-all ${
                              isPlayingVoice ? "bg-emerald-400" : "bg-zinc-700"
                            }`}
                            style={{
                              height: isPlayingVoice ? `${30 + (i % 3) * 20}%` : "20%",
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
                        {selectedVoice.ans[lKey]}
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
      <section className="relative py-16 sm:py-28">
        <div className="mx-auto max-w-[1100px] px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <div className="inline-flex items-center gap-2 rounded-full border border-amber-500/20 bg-amber-500/[0.06] px-4 py-1.5">
              <span className="text-[14px]">💰</span>
              <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-amber-400">
                ROI Calculator
              </span>
            </div>
            <h2 className="mt-5 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
              {lKey === "hi" ? "अनावश्यक स्प्रे लागत " : lKey === "en" ? "Save Unnecessary Spray Cost with " : "अनावश्यक फवारणी खर्च "}
              <span className="bg-gradient-to-r from-amber-300 to-orange-300 bg-clip-text text-transparent">
                {lKey === "hi" ? "बचाएं" : lKey === "en" ? "Precision AI" : "वाचवा"}
              </span>
            </h2>
            <p className="mt-4 text-[16px] text-zinc-400">
              {lKey === "hi"
                ? "सटीक रोग निदान और समय पर छिड़काव से किसानों के औसतन "
                : lKey === "en"
                ? "Accurate diagnosis and timing saves farmers an average of "
                : "अचूक रोग निदान आणि वेळेवर फवारणीमुळे शेतकऱ्यांचे सरासरी "}
              <span className="font-mono font-bold text-amber-300">₹4,200</span>{" "}
              {lKey === "hi" ? "प्रति एकड़ बचते हैं।" : lKey === "en" ? "per acre per season." : "प्रति एकर वाचतात."}
            </p>
          </div>

          <div className="relative mt-12 overflow-hidden rounded-3xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-8 backdrop-blur-md sm:p-10">
            {/* Decorative gradient (POINTER-EVENTS-NONE) */}
            <div className="pointer-events-none absolute -right-20 -top-20 h-60 w-60 rounded-full bg-amber-500/10 blur-3xl" />
            <div className="pointer-events-none absolute -left-20 -bottom-20 h-60 w-60 rounded-full bg-emerald-500/10 blur-3xl" />

            <div className="relative grid items-center gap-10 lg:grid-cols-12">
              {/* Slider */}
              <div className="lg:col-span-6">
                <label className="block text-[14px] font-medium text-zinc-300">
                  {lKey === "hi" ? "आपका खेत क्षेत्र (एकड़)" : lKey === "en" ? "Your Farm Size (Acres)" : "तुमचे शेत क्षेत्र (एकर)"}
                </label>
                <div className="mt-4 flex flex-wrap items-baseline justify-between gap-3">
                  <div className="flex items-baseline gap-3">
                    <span className="font-mono text-5xl font-bold text-white tabular-nums">
                      {acreage}
                    </span>
                    <span className="text-[16px] text-zinc-500">{lKey === "hi" ? "एकड़" : lKey === "en" ? "Acres" : "एकर"}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {[2, 5, 10, 25].map((preset) => (
                      <button
                        key={preset}
                        type="button"
                        onClick={() => setAcreage(preset)}
                        className={`rounded-lg px-2.5 py-1 font-mono text-[11px] font-bold transition ${
                          acreage === preset
                            ? "bg-[#D6FF3A] text-black shadow-[0_0_16px_rgba(214,255,58,0.35)]"
                            : "border border-white/[0.08] bg-white/[0.03] text-zinc-400 hover:border-white/20 hover:text-white"
                        }`}
                      >
                        {preset} ac
                      </button>
                    ))}
                  </div>
                </div>

                {/* Premium slider */}
                <div className="mt-6 relative">
                  <input
                    type="range"
                    min="1"
                    max="50"
                    value={acreage}
                    onChange={(e) => setAcreage(Number(e.target.value))}
                    className="premium-slider w-full cursor-pointer"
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
                    <span className="text-[12px] text-zinc-400">{lKey === "hi" ? "प्रति एकड़ बचत दर" : lKey === "en" ? "Per Acre Savings Rate" : "एकर बचत दर"}</span>
                    <span className="font-mono text-[13px] font-semibold text-emerald-300">
                      ₹4,200
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-black/30 px-4 py-3">
                    <span className="text-[12px] text-zinc-400">{lKey === "hi" ? "कुल अनुमानित बचत" : lKey === "en" ? "Total Estimated Savings" : "एकूण बचत"}</span>
                    <span className="font-mono text-[13px] font-bold text-white">
                      ₹{savings.toLocaleString("en-IN")}
                    </span>
                  </div>
                </div>
              </div>

              {/* Results cards */}
              <div className="lg:col-span-6">
                <div className="grid gap-4">
                  <div className="group relative overflow-hidden rounded-2xl border border-emerald-500/20 bg-gradient-to-br from-emerald-500/[0.08] to-transparent p-6">
                    <div className="pointer-events-none absolute -right-10 -top-10 h-32 w-32 rounded-full bg-emerald-500/20 blur-2xl transition-all group-hover:scale-110" />
                    <div className="relative">
                      <div className="flex items-center gap-2">
                        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/15 text-[14px]">
                          💰
                        </div>
                        <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                          {lKey === "hi" ? "सीजन में कुल बचत" : lKey === "en" ? "Seasonal Total Savings" : "हंगामातील बचत"}
                        </span>
                      </div>
                      <div className="mt-4">
                        <span className="font-mono text-[15px] text-zinc-500">₹</span>
                        <span className="ml-1 font-mono text-4xl font-black tracking-tight text-emerald-300 sm:text-5xl tabular-nums">
                          {savings.toLocaleString("en-IN")}
                        </span>
                      </div>
                      <div className="mt-2 text-[12px] text-emerald-400/80">
                        {lKey === "hi" ? "अनावश्यक दवा और स्प्रे लागत में बचत" : lKey === "en" ? "Direct reduction in unnecessary chemical expense" : "अनावश्यक औषध खर्च बचत"}
                      </div>
                    </div>
                  </div>

                  <div className="group relative overflow-hidden rounded-2xl border border-amber-500/20 bg-gradient-to-br from-amber-500/[0.06] to-transparent p-6">
                    <div className="pointer-events-none absolute -right-10 -top-10 h-32 w-32 rounded-full bg-amber-500/20 blur-2xl transition-all group-hover:scale-110" />
                    <div className="relative">
                      <div className="flex items-center gap-2">
                        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500/15 text-[14px]">
                          📈
                        </div>
                        <span className="text-[11px] font-bold uppercase tracking-wider text-amber-400">
                          {lKey === "hi" ? "उत्पादन गुणवत्ता वृद्धि" : lKey === "en" ? "Crop Yield & Quality" : "उत्पादन गुणवत्ता"}
                        </span>
                      </div>
                      <div className="mt-4 flex items-baseline gap-2">
                        <span className="font-mono text-4xl font-black tracking-tight text-amber-300 tabular-nums">
                          +18%
                        </span>
                        <span className="text-[14px] text-zinc-500">{lKey === "hi" ? "से" : lKey === "en" ? "to" : "ते"}</span>
                        <span className="font-mono text-4xl font-black tracking-tight text-amber-300 tabular-nums">
                          25%
                        </span>
                      </div>
                      <div className="mt-2 text-[12px] text-amber-400/80">
                        {lKey === "hi" ? "कीट और रोगों का समय पर सटीक नियंत्रण" : lKey === "en" ? "Timely containment of pests and pathogens" : "वेळेवर किडींचा बंदोबस्त"}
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
      <section id="mission" className="relative border-y border-white/[0.06] bg-gradient-to-b from-black/50 via-[#040806] to-black/50 py-16 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <span className="font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-emerald-400">
              {h.bharatEyebrow || "Engineered for Bharat"}
            </span>
            <h2 className="mt-4 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
              {lKey === "hi" ? "भारत के खेतों के लिए निर्मित " : lKey === "en" ? "Technology Engineered for " : "भारताच्या शेतांसाठी खास बनवलेले "}
              <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                {lKey === "hi" ? "तकनीक" : lKey === "en" ? "Bharat's Farms" : "तंत्रज्ञान"}
              </span>
            </h2>
            <p className="mt-4 max-w-2xl mx-auto text-[16px] text-zinc-400">
              {h.bharatSub ||
                (lKey === "hi"
                  ? "केवल इंटरनेट आधारित बॉट नहीं, बल्कि ICAR और कृषि अनुसंधान पर आधारित वैज्ञानिक प्रणाली।"
                  : lKey === "en"
                  ? "Not a generic chatbot demo — scientifically grounded on ICAR, agricultural university advisories, and local APMC mandis."
                  : "केवळ इंटरनेटवरील सामान्य बॉट नाही, तर ICAR आणि कृषी विज्ञान केंद्राच्या प्रत्यक्ष संशोधनावर आधारित.")}
            </p>
          </div>

          <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                icon: "🔬",
                title: "Vision AI V2",
                body: lKey === "hi" ? "Multi-organ localizer & ConvNeXt द्वारा पत्तियों, फलों और तनों पर सटीक रोग पहचान।" : lKey === "en" ? "Multi-organ localizer & ConvNeXt identifying diseases across leaves, bolls, and fruits." : "Multi-organ localizer & ConvNeXt द्वारे पानांवरील, बोंडावरील व फळांवरील रोग ओळखणे.",
                stat: "98.4%",
                statLabel: "Accuracy",
                gradient: "from-emerald-500/20 to-transparent",
              },
              {
                icon: "⚡",
                title: "18.12M Edge SLM",
                body: lKey === "hi" ? "मोबाइल पर बिना इंटरनेट चलने वाला हल्का और अति-तेज कृषि भाषा मॉडल।" : lKey === "en" ? "Ultra-fast, on-device agricultural SLM operating with zero internet dependency." : "मोबाईलवर इंटरनेटशिवाय चालणारे हलके व अतिजलद कृषी मॉडेल.",
                stat: "20ms",
                statLabel: "Latency",
                gradient: "from-lime-500/20 to-transparent",
              },
              {
                icon: "📜",
                title: lKey === "hi" ? "CIBRC प्रमाणित" : lKey === "en" ? "CIBRC Certified" : "CIBRC प्रमाणित",
                body: lKey === "hi" ? "कीटनाशकों की प्रति एकड़ सही मात्रा, PHI और REI सुरक्षा अनुपालन।" : lKey === "en" ? "Verified label rates per acre/pump with strict adherence to PHI and REI intervals." : "रासायनिक कीटकनाशकांचे प्रति एकर व प्रति पंप अचूक प्रमाण आणि PHI/REI सुरक्षा.",
                stat: "100%",
                statLabel: "Compliant",
                gradient: "from-amber-500/20 to-transparent",
              },
              {
                icon: "📈",
                title: lKey === "hi" ? "APMC ताजा भाव" : lKey === "en" ? "APMC Live Rates" : "APMC Live Rates",
                body: lKey === "hi" ? "सभी प्रमुख कृषि उपज मंडी समितियों के आज के भाव, आवक और रुझान।" : lKey === "en" ? "Real-time daily mandi arrivals, prices, and price trend analytics across Maharashtra." : "महाराष्ट्रातील सर्व प्रमुख बाजार समित्यांचे आजचे दर, आवक आणि तेजी-मंदी अंदाज.",
                stat: "300+",
                statLabel: "Mandis",
                gradient: "from-cyan-500/20 to-transparent",
              },
            ].map((p) => (
              <div
                key={p.title}
                className="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-white/[0.02] p-6 transition-all hover:border-white/[0.12] hover:bg-white/[0.04]"
              >
                <div className={`pointer-events-none absolute -right-20 -top-20 h-40 w-40 rounded-full bg-gradient-to-br ${p.gradient} blur-2xl opacity-0 transition-opacity group-hover:opacity-100`} />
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
      <section className="relative py-16 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-4 sm:px-6 lg:px-8">
          <div className="flex items-end justify-between">
            <div>
              <span className="font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-emerald-400">
                {h.productEyebrow || "Ecosystem"}
              </span>
              <h2 className="mt-4 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
                {COMPANY.product}{" "}
                <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                  {lKey === "hi" ? "उत्पाद श्रृंखला" : lKey === "en" ? "Product Suite" : "उत्पादन शृंखला"}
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
                summary: lKey === "hi" ? "किसानों के लिए मुफ्त AI चैट और वॉइस असिस्टेंट। फोटो भेजें और तुरंत क्षेत्रीय भाषा में सटीक समाधान पाएं।" : lKey === "en" ? "Free AI chat & voice assistant for farmers. Send crop photos and receive instant guidance with zero hallucination." : "शेतकऱ्यांसाठी मोफत AI चॅट व व्हॉईस असिस्टंट. फोटो पाठवा आणि तत्काळ मराठीत अचूक उपाय मिळवा.",
                points: lKey === "hi" ? ["कैमरा फोटो स्कैन", "क्षेत्रीय वॉइस इनपुट", "मंडी भाव व मौसम अलर्ट"] : lKey === "en" ? ["Camera Photo Scan", "Regional Voice Input", "Live Weather & Mandi Rates"] : ["कॅमेरा फोटो स्कॅन", "मराठी व्हॉईस इनपुट", "बाजारभाव व हवामान अलर्ट"],
                cta: lKey === "hi" ? "चैट शुरू करें" : lKey === "en" ? "Start Chat" : "Chat सुरू करा",
              },
              {
                id: "vision",
                name: "KrushiVision Edge V2",
                badge: "Production V2",
                badgeColor: "lime",
                host: "core/vision/v2",
                summary: lKey === "hi" ? "कपास की गुलाबी इल्ली, अनार का तेलिया और सोयाबीन रस्ट के लिए 4-ब्रांच मल्टीमॉडल AI विज़न इंजन।" : lKey === "en" ? "4-branch multi-organ crop pest & disease diagnostic engine with Grad-CAM visual heatmaps." : "कपाशीची बोंड अळी, डाळिंबाचा तेल्या, सोयाबीन रस्ट यांसाठी 4-Branch मल्टिमोडल AI व्हिजन इंजिन.",
                points: lKey === "hi" ? ["Multi-Organ Bounding Box", "Grad-CAM++ Heatmap", "Calibrated Router (₹0 Fast Path)"] : ["Multi-Organ Bounding Box", "Grad-CAM++ Heatmap", "Calibrated Router (₹0 Fast Path)"],
                cta: lKey === "hi" ? "Vision डेमो देखें" : lKey === "en" ? "Try Vision Demo" : "Try Vision Demo",
              },
              {
                id: "slm",
                name: "KrushiLM 18.12M",
                badge: "Edge Ready",
                badgeColor: "amber",
                host: "models/slm-v3",
                summary: lKey === "hi" ? "कम मेमोरी और बिना इंटरनेट चलने वाला छोटा क्षेत्रीय कृषि भाषा मॉडल (SLM)।" : lKey === "en" ? "Compact 18.12M parameter small language model optimized for on-device Indian agricultural inference." : "कमी मेमरी व विना इंटरनेट चालणारे छोटे भाषा मॉडेल (Small Language Model).",
                points: lKey === "hi" ? ["18.12M पैरामीटर्स", "एंड्रॉइड ऑन-डिवाइस", "क्षेत्रीय कृषि ज्ञान"] : lKey === "en" ? ["18.12M Parameters", "Android On-Device", "Regional Domain Grounded"] : ["18.12M पॅरामीटर्स", "अँड्रॉइड ऑन-डिव्हाइस", "स्थानिक मराठी ज्ञान"],
                cta: lKey === "hi" ? "आर्किटेक्चर देखें" : lKey === "en" ? "View Architecture Specs" : "View Specs",
              },
            ].map((prod) => (
              <article
                key={prod.id}
                className="group relative overflow-hidden rounded-3xl border border-white/[0.06] bg-gradient-to-b from-white/[0.04] to-transparent p-7 transition-all hover:border-white/[0.12] hover:from-white/[0.06]"
              >
                <div className="pointer-events-none absolute -right-12 -top-12 h-40 w-40 rounded-full bg-emerald-500/5 blur-2xl transition-all group-hover:bg-emerald-500/10" />

                <div className="relative flex flex-col h-full justify-between">
                  <div>
                    <div className="flex items-start justify-between">
                      <div>
                        <h3 className="text-[18px] font-bold text-white">{prod.name}</h3>
                        <p className="mt-1 font-mono text-[10px] text-zinc-600">{prod.host}</p>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-1 text-[9px] font-black uppercase tracking-wider ${
                          prod.badgeColor === "emerald"
                            ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                            : prod.badgeColor === "lime"
                            ? "bg-[#D6FF3A]/15 text-[#D6FF3A] border border-[#D6FF3A]/30"
                            : "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                        }`}
                      >
                        {prod.badge}
                      </span>
                    </div>

                    <p className="mt-4 text-[13.5px] leading-relaxed text-zinc-300">
                      {prod.summary}
                    </p>

                    <ul className="mt-5 space-y-2">
                      {prod.points.map((pt) => (
                        <li
                          key={pt}
                          className="flex items-center gap-2.5 rounded-xl border border-white/[0.06] bg-black/30 px-3.5 py-2.5 text-[12px] text-zinc-300"
                        >
                          <svg className="h-3.5 w-3.5 shrink-0 text-emerald-400" fill="currentColor" viewBox="0 0 20 20">
                            <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414 0z" clipRule="evenodd" />
                          </svg>
                          {pt}
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* CTA */}
                  <div className="mt-6">
                    {prod.id === "chat" && (
                      <a
                        href={CHAT_URL}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] py-3 text-[13px] font-semibold text-white transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] cursor-pointer"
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
                        className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] py-3 text-[13px] font-semibold text-white transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] cursor-pointer"
                      >
                        <span>{prod.cta}</span>
                        <span className="text-emerald-400">↓</span>
                      </a>
                    )}
                    {prod.id === "slm" && (
                      <button
                        type="button"
                        onClick={() => onNavigate("product")}
                        className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.1] bg-white/[0.04] py-3 text-[13px] font-semibold text-white transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] cursor-pointer"
                      >
                        <span>{prod.cta}</span>
                        <span className="text-emerald-400">→</span>
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ═══ 7. TESTIMONIALS ═══ */}
      <section className="relative border-y border-white/[0.06] bg-gradient-to-b from-black/40 via-[#050a07] to-black/40 py-16 sm:py-28">
        <div className="mx-auto max-w-[1200px] px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <span className="font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-emerald-400">
              {h.testiEyebrow || "Testimonials"}
            </span>
            <h2 className="mt-4 text-[clamp(2rem,4vw,3rem)] font-bold tracking-tight text-white">
              {lKey === "hi" ? "12,000+ किसानों का " : lKey === "en" ? "Trusted by 12,000+ " : "12,000+ शेतकऱ्यांचा "}
              <span className="bg-gradient-to-r from-emerald-300 to-lime-300 bg-clip-text text-transparent">
                {lKey === "hi" ? "विश्वास" : lKey === "en" ? "Farmers" : "विश्वास"}
              </span>
            </h2>
          </div>

          <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                name: lKey === "en" ? "Dnyaneshwar Patil" : "ज्ञानेश्वर पाटील",
                meta: lKey === "hi" ? "कपास किसान · जलगांव" : lKey === "en" ? "Cotton Farmer · Jalgaon" : "कापूस शेतकरी · जळगाव",
                quote: lKey === "hi" ? "गुलाबी इल्ली का शुरुआती प्रकोप कैमरे से 1 सेकंड में पहचाना। सही कीटनाशक से प्रति एकड़ ₹5,000 की बचत हुई।" : lKey === "en" ? "Identified pink bollworm infestation in under a second with my camera. Saved over ₹5,000 per acre on pesticide." : "बोंड अळीचा सुरुवातीचा प्रादुर्भाव कॅमेरा फोटोतून 1 सेकंदात ओळखला. योग्य कीटकनाशकामुळे एकरी ₹5,000 चा खर्च वाचला.",
                lift: lKey === "en" ? "₹25k Saved" : "₹25,000 बचत",
                liftColor: "emerald",
                avatar: "👨‍🌾",
                avatarBg: "from-amber-500/20 to-orange-500/20",
              },
              {
                name: lKey === "en" ? "Ganesh Shinde" : "गणेश शिंदे",
                meta: lKey === "hi" ? "प्याज व अंगूर किसान · लासलगांव" : lKey === "en" ? "Onion & Grape Farmer · Lasalgaon" : "कांदा व द्राक्ष · लासलगाव",
                quote: lKey === "hi" ? "अंगूर में पाउडरी मिल्ड्यू रोग का समय पर निदान हुआ और लासलगांव के दैनिक प्याज भाव सीधे सुबह मिल जाते हैं।" : lKey === "en" ? "Timely diagnosis of powdery mildew in grapes, plus daily Lasalgaon mandi rates straight to my phone every morning." : "द्राक्षावरील भुरी रोगाचे वेळेवर निदान झाले आणि लासलगावचे थेट कांदा बाजारभाव रोज सकाळी मोबाईलवर मिळतात.",
                lift: lKey === "en" ? "+20% Yield" : "+20% उत्पादन",
                liftColor: "lime",
                avatar: "🍇",
                avatarBg: "from-purple-500/20 to-pink-500/20",
              },
              {
                name: lKey === "en" ? "Suresh Chavan" : "सुरेश चव्हाण",
                meta: lKey === "hi" ? "सोयाबीन किसान · अकोला" : lKey === "en" ? "Soybean Farmer · Akola" : "सोयाबीन शेतकरी · अकोला",
                quote: lKey === "hi" ? "अपनी भाषा में बोलकर पूछने पर तुरंत सटीक उत्तर मिलता है। दवाओं की सही मात्रा से बेकार छिड़काव रुक गया।" : lKey === "en" ? "Asking questions by voice in my regional language gives exact dosage. Eliminated wasted spray rounds." : "मराठीत बोलून विचारले तरी लगेच अचूक उत्तर देते. औषधांचे योग्य प्रमाण समजल्यामुळे फवारणीचा वाया जाणारा खर्च टळला.",
                lift: lKey === "en" ? "100% Satisfied" : "100% समाधान",
                liftColor: "cyan",
                avatar: "🌱",
                avatarBg: "from-emerald-500/20 to-teal-500/20",
              },
            ].map((tm) => (
              <div
                key={tm.name}
                className="group relative overflow-hidden rounded-3xl border border-white/[0.06] bg-white/[0.02] p-6 transition-all hover:border-white/[0.12] hover:bg-white/[0.04]"
              >
                <div className="relative flex items-center gap-3">
                  <div className={`flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br ${tm.avatarBg} text-xl border border-white/[0.08]`}>
                    {tm.avatar}
                  </div>
                  <div>
                    <div className="text-[14px] font-bold text-white">{tm.name}</div>
                    <div className="text-[11px] text-zinc-500">{tm.meta}</div>
                  </div>
                  <div
                    className={`ml-auto rounded-full px-2.5 py-1 text-[10px] font-bold border ${
                      tm.liftColor === "emerald"
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                        : tm.liftColor === "lime"
                        ? "border-[#D6FF3A]/30 bg-[#D6FF3A]/10 text-[#D6FF3A]"
                        : "border-cyan-500/30 bg-cyan-500/10 text-cyan-400"
                    }`}
                  >
                    {tm.lift}
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-0.5">
                  {[...Array(5)].map((_, i) => (
                    <svg key={i} className="h-4 w-4 text-amber-400" fill="currentColor" viewBox="0 0 20 20">
                      <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                    </svg>
                  ))}
                </div>

                <p className="mt-4 text-[14px] leading-relaxed text-zinc-300">
                  "{tm.quote}"
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ═══ 8. QR SCAN ═══ */}
      <section className="relative py-16 sm:py-28">
        <div className="mx-auto max-w-[1100px] px-4 sm:px-6 lg:px-8">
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
                {lKey === "hi" ? "अपने मोबाइल कैमरे से " : lKey === "en" ? "Scan with your " : "तुमच्या मोबाईल कॅमेऱ्याने "}
                <span className="bg-gradient-to-r from-[#D6FF3A] to-lime-300 bg-clip-text text-transparent">
                  {lKey === "hi" ? "QR स्कैन करें" : lKey === "en" ? "Phone Camera" : "QR स्कॅन करा"}
                </span>
              </h2>

              <p className="mt-5 text-[16px] leading-relaxed text-zinc-400">
                {lKey === "hi"
                  ? "कोई भी ऐप इंस्टॉल करने की आवश्यकता नहीं। सीधे मोबाइल कैमरे से स्कैन करें या ब्राउज़र में खोलें।"
                  : lKey === "en"
                  ? "No bulky app installation required. Scan directly with your camera or launch in any modern browser."
                  : "कोणतेही ॲप इन्स्टॉल करण्याची गरज नाही. थेट मोबाईल कॅमेऱ्याने स्कॅन करा किंवा ब्राउझरमध्ये उघडा."}{" "}
                <a
                  href={CHAT_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-mono text-emerald-400 underline decoration-emerald-400/30 hover:decoration-emerald-400"
                >
                  chat.aikrushimitra.in
                </a>
              </p>

              {/* Features */}
              <div className="mt-8 space-y-3">
                {(lKey === "hi"
                  ? [
                      "शून्य ऐप डाउनलोड — सीधे ब्राउज़र में तेजी से खुलता है",
                      "कैमरे से सीधे फसल का फोटो भेजकर तुरंत उपाय",
                      "100% मुफ्त, बिना विज्ञापन और पूरी तरह सुरक्षित",
                    ]
                  : lKey === "en"
                  ? [
                      "Zero App Download — Runs instantly in your browser",
                      "Snap & send crop pictures for instant pest diagnosis",
                      "100% Free tier, ad-free, and privacy-conscious",
                    ]
                  : [
                      "शून्य ॲप डाऊनलोड — थेट ब्राउझरमध्ये सुरू होते",
                      "कॅमेऱ्यातून थेट पिकांचा फोटो पाठवून त्वरित उपाय",
                      "100% मोफत, विना जाहिरात आणि सुरक्षित",
                    ]
                ).map((feature, i) => (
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
                <div className="pointer-events-none absolute inset-0 -m-8 rounded-full border border-emerald-500/10 animate-pulse" />
                <div className="pointer-events-none absolute inset-0 -m-16 rounded-full border border-emerald-500/5" />
                <NeoAnimatedQR size={240} />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ═══ 9. FINAL CTA ═══ */}
      <section className="relative overflow-hidden border-t border-white/[0.06] bg-gradient-to-b from-[#040806] to-[#030706] py-16 sm:py-32">
        <div className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 h-[500px] w-[800px] rounded-full bg-emerald-500/[0.07] blur-[100px]" />
        <div className="pointer-events-none absolute left-1/4 top-1/3 h-[300px] w-[400px] rounded-full bg-lime-500/[0.05] blur-[80px]" />

        <div className="relative mx-auto max-w-3xl px-4 sm:px-6 text-center z-10">
          <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/[0.06] px-4 py-1.5">
            <span className="text-[14px]">🌱</span>
            <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-emerald-400">
              Get Started Free
            </span>
          </div>

          <h2 className="mt-6 text-[clamp(2rem,5vw,3.5rem)] font-bold tracking-tight text-white">
            {lKey === "hi" ? "अपनी खेती के लिए आज ही " : lKey === "en" ? "Empower your farm today with " : "तुमच्या शेतीसाठी आजच "}
            <span className="bg-gradient-to-r from-emerald-300 via-[#D6FF3A] to-lime-300 bg-clip-text text-transparent">
              {COMPANY.product}
            </span>{" "}
            {lKey === "hi" ? "जोड़ें" : lKey === "en" ? "" : "जोडा"}
          </h2>

          <p className="mt-5 text-[17px] text-zinc-400">
            {lKey === "hi"
              ? "कोई शुल्क नहीं। सीधे ब्राउज़र या WhatsApp से तुरंत उपयोग करें।"
              : lKey === "en"
              ? "100% Free. Use instantly in your browser or connect via WhatsApp."
              : "कोणतेही शुल्क नाही. थेट ब्राउझर किंवा WhatsApp वरून त्वरित वापरा."}
          </p>

          <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row relative z-20">
            <a
              href={CHAT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-full bg-gradient-to-r from-emerald-400 to-lime-300 px-10 py-4 text-[16px] font-bold text-black shadow-[0_0_50px_rgba(132,204,22,0.3)] transition-all hover:shadow-[0_0_70px_rgba(132,204,22,0.5)] hover:scale-[1.02] active:scale-[0.98] cursor-pointer"
            >
              <span className="relative z-10">
                {h.ctaChat || (lKey === "hi" ? "AI Krushi Mitra Chat शुरू करें" : lKey === "en" ? "Start AI Krushi Mitra Chat" : "AI Krushi Mitra Chat सुरू करा")}
              </span>
              <svg className="relative z-10 h-5 w-5 transition-transform group-hover:translate-x-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M17 8l4 4m0 0l-4 4m4-4H3" />
              </svg>
            </a>

            <button
              type="button"
              onClick={() => onNavigate("about")}
              className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.04] px-8 py-4 text-[15px] font-semibold text-zinc-200 backdrop-blur-md transition-all hover:border-emerald-500/40 hover:bg-emerald-500/[0.08] hover:text-white cursor-pointer"
            >
              {h.aboutCompany || (lKey === "hi" ? "कंपनी और ध्येय के बारे में जानें" : lKey === "en" ? "Learn About Company & Mission" : "कंपनी व ध्येयाबद्दल जाणून घ्या")}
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
      <style>{`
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