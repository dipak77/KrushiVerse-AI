import { useState } from "react";
import { COMPANY, CHAT_URL } from "../lib/config";
import { BLOG_POSTS, RELEASES } from "../data/content";
import type { PageId } from "../data/content";
import { PrimaryCTA, SecondaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";
import { NeoAnimatedQR } from "../components/NeoAnimatedQR";

// Clean Diagnostic Sample Data
const VISION_DEMO_CROPS = [
  {
    id: "cotton",
    name: "कापूस (Cotton)",
    organ: "Boll (96%)",
    disease: "Pink Bollworm (गुलाबी बोंड अळी)",
    severity: "14.2%",
    confidence: "98.4%",
    latency: "28ms",
    treatment: "Emamectin Benzoate 5% SG @ 4g / 10L पाणी किंवा Profenofos 50% EC @ 30ml / 15L पंप.",
    phi: "14 दिवस",
  },
  {
    id: "tomato",
    name: "टोमॅटो (Tomato)",
    organ: "Leaf (99%)",
    disease: "Early Blight (अल्टरनेरिया करपा)",
    severity: "6.8%",
    confidence: "97.8%",
    latency: "31ms",
    treatment: "Mancozeb 75% WP @ 2.5g/L किंवा Azoxystrobin + Difenoconazole @ 1ml/L.",
    phi: "7 दिवस",
  },
  {
    id: "pomegranate",
    name: "डाळिंब (Pomegranate)",
    organ: "Fruit (95%)",
    disease: "Bacterial Blight (तेल्या रोग)",
    severity: "11.5%",
    confidence: "96.5%",
    latency: "810ms (VLM)",
    treatment: "Streptocycline @ 0.5g/L + Copper Hydroxide @ 2g/L पाणी.",
    phi: "21 दिवस",
  },
  {
    id: "soybean",
    name: "सोयाबीन (Soybean)",
    organ: "Leaf (98%)",
    disease: "Yellow Mosaic (पिवळा मोझॅक)",
    severity: "22.0%",
    confidence: "99.2%",
    latency: "22ms",
    treatment: "पांढरी माशी नियंत्रणासाठी Thiamethoxam 25% WG @ 4g / 15L पंप + निंबोळी अर्क.",
    phi: "14 दिवस",
  },
];

// Clean Sample Voice Queries
const SAMPLE_VOICE_QUERIES = [
  {
    q: "कपाशीवरील बोंड अळीसाठी कोणती फवारणी करावी?",
    ans: "गुलाबी बोंड अळीसाठी इमामेक्टिन बेंझोएट 5% SG (4 ग्रॅम/10 लिटर) फवारा. फेरोमोन ट्रॅप लावा.",
  },
  {
    q: "आजचा लासलगाव कांदा बाजारभाव काय आहे?",
    ans: "लासलगाव APMC मध्ये कांदा सरासरी भाव ₹2,450 प्रति क्विंटल चालू आहे (कमाल ₹2,820).",
  },
  {
    q: "सोयाबीन पिवळा पडत आहे काय करावे?",
    ans: "पांढऱ्या माशीच्या नियंत्रणासाठी थायामेथोक्साम 25% WG (4 ग्रॅम/15 लिटर) फवारा.",
  },
  {
    q: "उद्या फवारणीसाठी हवामान अनुकूल आहे का?",
    ans: "होय! पुढील 48 तासांत पावसाची शक्यता 0% आहे. दुपारी 4:30 ते 6:30 दरम्यान अनुकूल वेळ.",
  },
];

export function Home({ onNavigate }: { onNavigate: (id: PageId, slug?: string) => void }) {
  const { t, tagline } = useI18n();
  const h: any = t.home;

  const [selectedCropIndex, setSelectedCropIndex] = useState(0);
  const [activeVoiceIndex, setActiveVoiceIndex] = useState(0);
  const [acreage, setAcreage] = useState(5);

  const selectedCrop = VISION_DEMO_CROPS[selectedCropIndex];
  const selectedVoice = SAMPLE_VOICE_QUERIES[activeVoiceIndex];

  const tickerItems = h.ticker?.items || [
    { crop: "सोयाबीन (लातूर)", price: "₹4,850", change: "+2.3%" },
    { crop: "कापूस (जळगाव)", price: "₹7,120", change: "+1.1%" },
    { crop: "कांदा (लासलगाव)", price: "₹2,450", change: "-0.8%" },
    { crop: "ऊस (कोल्हापूर)", price: "₹3,150", change: "+0.5%" },
    { crop: "डाळिंब (सोलापूर)", price: "₹8,400", change: "+3.2%" },
    { crop: "द्राक्ष (नाशिक)", price: "₹6,800", change: "+1.8%" },
  ];

  return (
    <div className="site-bg min-h-screen">
      {/* ─── 1. MINIMAL APMC MANDI TICKER ─── */}
      <div className="marquee py-2 px-4">
        <div className="marquee-track gap-8 text-[12px]">
          {[...tickerItems, ...tickerItems].map((it: any, i: number) => (
            <span key={i} className="inline-flex items-center gap-2">
              <span className="font-mono text-[10px] text-zinc-500 uppercase tracking-wider">APMC</span>
              <span className="font-medium text-zinc-300">{it.crop}</span>
              <span className="font-mono text-white font-medium">{it.price}</span>
              <span className={`font-mono text-[11px] ${it.change.startsWith("+") ? "text-emerald-400" : "text-zinc-500"}`}>
                {it.change}
              </span>
              <span className="text-zinc-800">/</span>
            </span>
          ))}
        </div>
      </div>

      {/* ─── 2. APPLE/LINEAR HERO SECTION ─── */}
      <section className="relative pt-16 pb-20 sm:pt-24 sm:pb-28">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 text-center">
          
          {/* Badge */}
          <div className="inline-flex items-center gap-2 rounded-full border border-white/[0.08] bg-zinc-900/60 px-3.5 py-1 text-[12px] font-medium text-zinc-300">
            <span className="status-dot" />
            <span>AI Krushi Mitra 2.0</span>
            <span className="text-zinc-600">·</span>
            <span className="text-zinc-400">18.12M Edge SLM</span>
          </div>

          {/* Title */}
          <h1 className="mt-8 text-4xl font-bold tracking-tight text-white sm:text-6xl sm:leading-[1.1]">
            <span className="block">{COMPANY.product}</span>
            <span className="mt-2 block title-marathi-clean text-3xl sm:text-5xl font-semibold text-zinc-200">
              {h.heroTitle || "महाराष्ट्रातील शेतकऱ्यांचे विश्वासू AI साथीदार"}
            </span>
          </h1>

          {/* Description */}
          <p className="mx-auto mt-6 max-w-2xl text-[16px] leading-relaxed text-zinc-400 sm:text-[18px]">
            {h.heroSub || "पिकांवरील रोग ओळखणे, थेट बाजारभाव, अचूक हवामान अंदाज आणि प्रमाणित फवारणी सल्ला — 100% स्थानिक मराठीत, थेट शेतावर ऑफलाइन."}
          </p>

          {/* Action CTAs */}
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <PrimaryCTA label={h.ctaChat || "Start Chatting"} />
            <SecondaryCTA label="Explore Features" href="#features" />
          </div>

          {/* Clean Metric Counters */}
          <div className="mt-16 grid grid-cols-2 gap-3 sm:grid-cols-4 max-w-3xl mx-auto">
            {[
              { value: "98.4%", label: "Vision Accuracy" },
              { value: "<50ms", label: "Edge Latency" },
              { value: "12,000+", label: "Active Farmers" },
              { value: "₹4,200", label: "Avg. Savings / Acre" },
            ].map((m) => (
              <div key={m.label} className="card-clean rounded-xl p-4 text-center">
                <div className="text-xl sm:text-2xl font-bold text-white tracking-tight">{m.value}</div>
                <div className="mt-1 text-[11px] font-medium text-zinc-500">{m.label}</div>
              </div>
            ))}
          </div>

        </div>
      </section>

      {/* ─── 3. INTERACTIVE DIAGNOSTIC PREVIEW ─── */}
      <section id="features" className="border-t border-white/[0.08] py-20 bg-zinc-950/40">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <div className="text-center">
            <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
              Real-Time Vision Diagnostics
            </h2>
            <p className="mt-2 text-sm text-zinc-400">
              Isolate plant organs, quantify lesion severity, and receive certified CIBRC prescription in milliseconds.
            </p>
          </div>

          {/* Interactive Diagnostic Card */}
          <div className="mt-10 card-clean-static rounded-2xl p-5 sm:p-6">
            {/* Crop Tabs */}
            <div className="flex gap-1.5 overflow-x-auto pb-2 no-scrollbar border-b border-white/[0.06]">
              {VISION_DEMO_CROPS.map((crop, idx) => (
                <button
                  key={crop.id}
                  onClick={() => setSelectedCropIndex(idx)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    selectedCropIndex === idx
                      ? "bg-white text-black font-semibold"
                      : "text-zinc-400 hover:text-white hover:bg-white/[0.04]"
                  }`}
                >
                  {crop.name}
                </button>
              ))}
            </div>

            {/* Diagnostic Details Grid */}
            <div className="mt-6 grid gap-4 sm:grid-cols-3">
              <div className="rounded-xl bg-zinc-900/60 p-4 border border-white/[0.06]">
                <div className="text-[11px] font-mono text-zinc-500 uppercase tracking-wider">Identified Disease</div>
                <div className="mt-1 text-[14px] font-semibold text-white">{selectedCrop.disease}</div>
                <div className="mt-2 flex items-center gap-2 text-xs text-zinc-400">
                  <span>Organ: <strong className="text-zinc-200">{selectedCrop.organ}</strong></span>
                </div>
              </div>

              <div className="rounded-xl bg-zinc-900/60 p-4 border border-white/[0.06]">
                <div className="text-[11px] font-mono text-zinc-500 uppercase tracking-wider">Diagnostic Confidence</div>
                <div className="mt-1 text-[14px] font-semibold text-emerald-400">{selectedCrop.confidence}</div>
                <div className="mt-2 text-xs text-zinc-400">
                  Severity: <strong className="text-zinc-200">{selectedCrop.severity}</strong> · {selectedCrop.latency}
                </div>
              </div>

              <div className="rounded-xl bg-zinc-900/60 p-4 border border-white/[0.06]">
                <div className="text-[11px] font-mono text-zinc-500 uppercase tracking-wider">Safety Interval</div>
                <div className="mt-1 text-[14px] font-semibold text-zinc-200">{selectedCrop.phi} (PHI)</div>
                <div className="mt-2 text-xs text-zinc-400">ICAR Certified Protocol</div>
              </div>
            </div>

            {/* Prescription Box */}
            <div className="mt-4 rounded-xl bg-zinc-900/30 border border-white/[0.06] p-4 text-left">
              <div className="text-xs font-semibold text-zinc-300">Recommended Spray Treatment:</div>
              <p className="mt-1 text-[13px] text-zinc-400 leading-relaxed">
                {selectedCrop.treatment}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* ─── 4. CLEAN VOICE & ADVISORY SECTION ─── */}
      <section className="border-t border-white/[0.08] py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <div className="grid gap-8 sm:grid-cols-2 items-center">
            <div>
              <div className="badge-emerald">Native Marathi Voice Support</div>
              <h2 className="mt-4 text-2xl sm:text-3xl font-bold text-white tracking-tight">
                Speak directly in your local dialect
              </h2>
              <p className="mt-3 text-sm text-zinc-400 leading-relaxed">
                Whether you speak Khandeshi, Marathwada, Western Maharashtra, or Vidarbha Marathi, AI Krushi Mitra interprets your voice queries instantly with zero lag.
              </p>
            </div>

            <div className="card-clean-static rounded-2xl p-5">
              <div className="space-y-2">
                {SAMPLE_VOICE_QUERIES.map((vq, idx) => (
                  <button
                    key={idx}
                    onClick={() => setActiveVoiceIndex(idx)}
                    className={`w-full text-left rounded-xl p-3 text-xs transition border ${
                      activeVoiceIndex === idx
                        ? "bg-zinc-800/80 border-white/20 text-white font-medium"
                        : "bg-transparent border-transparent text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                    }`}
                  >
                    "{vq.q}"
                  </button>
                ))}
              </div>

              <div className="mt-4 rounded-xl bg-zinc-900/80 border border-white/[0.06] p-3.5 text-xs text-zinc-300 leading-relaxed">
                <span className="font-semibold text-emerald-400">AI Response: </span>
                {selectedVoice.ans}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── 5. CLEAN ROI SAVINGS CALCULATOR ─── */}
      <section className="border-t border-white/[0.08] py-20 bg-zinc-950/40">
        <div className="mx-auto max-w-3xl px-4 sm:px-6 text-center">
          <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
            Calculate your estimated savings
          </h2>
          <p className="mt-2 text-sm text-zinc-400">
            Timely diagnostic advice eliminates unnecessary, expensive chemical sprays.
          </p>

          <div className="mt-8 card-clean-static rounded-2xl p-6 text-left">
            <div className="flex items-center justify-between">
              <label className="text-sm font-medium text-zinc-300">Farm Acreage (एकर):</label>
              <span className="font-mono text-base font-semibold text-white bg-zinc-900 border border-white/10 px-3 py-1 rounded-lg">
                {acreage} Acres
              </span>
            </div>

            <input
              type="range"
              min="1"
              max="50"
              value={acreage}
              onChange={(e) => setAcreage(Number(e.target.value))}
              className="mt-5 w-full accent-white h-2 rounded-lg bg-zinc-800 cursor-pointer"
            />

            <div className="mt-6 grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-zinc-900/60 border border-white/[0.06] p-4 text-center">
                <div className="text-[11px] text-zinc-500 uppercase tracking-wider">Estimated Spray Savings</div>
                <div className="text-2xl font-bold text-emerald-400 mt-1">
                  ₹{(acreage * 4200).toLocaleString("en-IN")}
                </div>
                <div className="text-[10px] text-zinc-500 mt-0.5">per crop season</div>
              </div>

              <div className="rounded-xl bg-zinc-900/60 border border-white/[0.06] p-4 text-center">
                <div className="text-[11px] text-zinc-500 uppercase tracking-wider">Yield Protection</div>
                <div className="text-2xl font-bold text-white mt-1">
                  +18% - 25%
                </div>
                <div className="text-[10px] text-zinc-500 mt-0.5">reduced pest damage</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── 6. STRUCTURED BENTO ARCHITECTURE ─── */}
      <section className="border-t border-white/[0.08] py-20">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          <div className="text-center">
            <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
              Engineered for Maharashtra's Farms
            </h2>
            <p className="mt-2 text-sm text-zinc-400">
              Built on verified agricultural datasets, localized SLM architecture, and certified ICAR research.
            </p>
          </div>

          <div className="mt-10 grid gap-3 sm:grid-cols-2">
            {[
              {
                title: "Vision AI V2 Engine",
                desc: "Specialist multi-organ localizer and ConvNeXt architecture for fine-grained leaf, boll, and fruit disease classification.",
              },
              {
                title: "18.12M Edge SLM",
                desc: "Ultra-compact Small Language Model capable of running directly on Android smartphones with sub-50ms latency.",
              },
              {
                title: "Certified IPM Knowledge",
                desc: "100% verified CIBRC and ICAR chemical formulations with exact Pre-Harvest Intervals to prevent crop damage.",
              },
              {
                title: "Real-Time APMC Mandi Feeds",
                desc: "Live commodity price tracking across all major agricultural market committees in Maharashtra.",
              },
            ].map((col) => (
              <div key={col.title} className="card-clean rounded-xl p-5">
                <h3 className="text-sm font-semibold text-white">{col.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">{col.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── 7. MINIMAL MOBILE QR & LAUNCH CARD ─── */}
      <section className="border-t border-white/[0.08] py-20 bg-zinc-950/40">
        <div className="mx-auto max-w-3xl px-4 sm:px-6 text-center">
          <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
            Launch on your mobile device
          </h2>
          <p className="mt-2 text-sm text-zinc-400">
            No installation required. Simply scan with your phone camera or visit <a href={CHAT_URL} className="text-zinc-200 underline">chat.aikrushimitra.in</a>.
          </p>

          <div className="mt-8 flex justify-center">
            <NeoAnimatedQR size={180} />
          </div>
        </div>
      </section>

      {/* ─── 8. BOTTOM HERO CTA ─── */}
      <section className="border-t border-white/[0.08] py-20 text-center">
        <div className="mx-auto max-w-2xl px-4 sm:px-6">
          <h2 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Start using AI Krushi Mitra today
          </h2>
          <p className="mt-3 text-sm text-zinc-400">
            Free to use. Built specifically for farmers across Maharashtra.
          </p>
          <div className="mt-6 flex justify-center">
            <PrimaryCTA label="Start Chatting" />
          </div>
          <p className="mt-8 font-mono text-[11px] text-zinc-600">
            {COMPANY.founder}, {COMPANY.founderRole} · {COMPANY.address}
          </p>
        </div>
      </section>
    </div>
  );
}
