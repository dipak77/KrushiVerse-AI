import { useState } from "react";
import { COMPANY, CHAT_URL, DASHBOARD_URL } from "../lib/config";
import { PrimaryCTA, SecondaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Product() {
  const { t, lang } = useI18n();
  const p = t.productPage;
  const isMr = lang === "mr";
  const isHi = lang === "hi";

  const [activeTab, setActiveTab] = useState<"arch" | "agents" | "benchmarks" | "specs">("arch");
  const [selectedLayer, setSelectedLayer] = useState<number>(6);

  const modelLayers = [
    { id: 1, name: "Embedding & Tokenizer", type: "Input", details: "8,192 SentencePiece SP Vocab · Multi-Script (Devanagari/Latin) · 768 dim" },
    { id: 2, name: "RMSNorm + RoPE", type: "Position", details: "Rotary Position Embeddings (θ=10,000) · Zero learnable bias" },
    { id: 3, name: "GQA Block 1-4", type: "Attention", details: "8 Query Heads, 4 Key-Value Heads · 50% KV cache memory compression" },
    { id: 4, name: "SwiGLU FFN 1-4", type: "FeedForward", details: "Intermediate dim 2,048 · Gated non-linearity with Swish activation" },
    { id: 5, name: "GQA Block 5-8", type: "Attention", details: "Cross-domain agri relation mapping · Crop-Pest-Weather dependency modeling" },
    { id: 6, name: "SwiGLU FFN 5-8", type: "FeedForward", details: "Maharashtra Soil & Advisory Knowledge Storage (MPKV/PDKV/VNMKV)" },
    { id: 7, name: "GQA Block 9-12", type: "Attention", details: "Multi-turn dialogue intent resolution · Devanagari code-mix handling" },
    { id: 8, name: "SwiGLU FFN 9-12", type: "FeedForward", details: "CIBRC Dosage & Safety synthesis · Chemical trade name to active ingredient" },
    { id: 9, name: "Final RMSNorm", type: "Norm", details: "Precision numerical stabilizer prior to linear classification head" },
    { id: 10, name: "Linear LM Head", type: "Output", details: "Logits projection across 8k vocab · Temperature & Top-P calibrated generation" },
  ];

  return (
    <div className="relative min-h-screen bg-[#030706] font-sans antialiased overflow-hidden py-12 sm:py-16">
      {/* ═══ AMBIENT GLOW SYSTEM ═══ */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden z-0">
        <div className="glow-orb-emerald -top-32 -left-32 h-[600px] w-[600px] opacity-20" />
        <div className="glow-orb-lime top-1/3 -right-32 h-[500px] w-[500px] opacity-15" />
        <div className="glow-orb-emerald -bottom-32 left-1/4 h-[600px] w-[600px] opacity-15" />
      </div>

      <div className="relative z-10 mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        {/* ═══ HERO SECTION ═══ */}
        <div className="mx-auto max-w-4xl text-center fade-in">
          <div className="page-header-eyebrow">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_rgba(0,201,80,0.8)]" />
            <span>{p.eyebrow}</span>
          </div>

          <h1 className="mt-4 page-header-title">
            {isMr ? "महाराष्ट्र व भारतासाठी " : isHi ? "महाराष्ट्र और भारत के लिए " : "Autonomous Agriculture "}
            <span className="brand-text">{COMPANY.platform}</span>
          </h1>

          <p className="page-header-sub mx-auto">
            {p.intro}
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <div className="badge-pill-emerald">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              <span>18.12M Pro Architecture</span>
            </div>
            <div className="badge-pill-lime">
              <span>Pune A100 Cluster Trained</span>
            </div>
            <div className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.03] px-3 py-1 font-mono text-[11px] text-zinc-300 backdrop-blur-md">
              <span className="text-emerald-400 font-bold">~20ms</span> p95 RAG Latency
            </div>
          </div>
        </div>

        {/* ═══ NAVIGATION TABS ═══ */}
        <div className="mt-10 sm:mt-12 flex justify-start sm:justify-center overflow-x-auto no-scrollbar pb-2 px-1">
          <div className="inline-flex rounded-full border border-white/[0.08] bg-white/[0.03] p-1.5 backdrop-blur-2xl shrink-0">
            {[
              { id: "arch", label: isMr ? "मॉडेल आर्किटेक्चर" : isHi ? "मॉडल आर्किटेक्चर" : "Model Architecture" },
              { id: "agents", label: isMr ? "मल्टी-एजंट स्टॅक" : isHi ? "मल्टी-एजेंट स्टैक" : "Multi-Agent Stack" },
              { id: "benchmarks", label: isMr ? "अचूकता व गती" : isHi ? "सटीकता व गति" : "Speed & Accuracy" },
              { id: "specs", label: isMr ? "सर्व्हिसेस व API" : isHi ? "सर्विसेज व API" : "Surfaces & Specs" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id as any)}
                className={`rounded-full px-4 sm:px-5 py-2 text-[12px] sm:text-[13px] font-bold transition-all duration-300 shrink-0 whitespace-nowrap ${
                  activeTab === tab.id
                    ? "bg-[#D6FF3A] text-black shadow-[0_0_25px_rgba(214,255,58,0.35)]"
                    : "text-zinc-400 hover:text-white hover:bg-white/[0.06]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>


        {/* ═══ TAB 1: MODEL ARCHITECTURE BENTO ═══ */}
        {activeTab === "arch" && (
          <div className="mt-10 space-y-8 fade-in">
            <div className="grid gap-6 lg:grid-cols-12">
              {/* Left Column: Specs breakdown */}
              <div className="lg:col-span-5 space-y-6">
                <div className="card-luxury p-6 sm:p-8">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">Parameter Budget</div>
                      <h3 className="mt-1 font-display text-2xl font-bold text-white">18.12M Dense Neural</h3>
                    </div>
                    <span className="rounded-full bg-emerald-500/20 px-3 py-1 font-mono text-[11px] font-bold text-emerald-300 border border-emerald-500/30">
                      GQA 8Q/4KV
                    </span>
                  </div>

                  <div className="mt-6 space-y-4">
                    {[
                      { label: "Attention Blocks (GQA)", val: "8.14M", pct: 45, color: "bg-emerald-400" },
                      { label: "Feed-Forward SwiGLU", val: "5.78M", pct: 32, color: "bg-[#D6FF3A]" },
                      { label: "Multi-Script Embedding & LM Head", val: "4.20M", pct: 23, color: "bg-amber-400" },
                    ].map((item) => (
                      <div key={item.label}>
                        <div className="flex justify-between text-[12.5px]">
                          <span className="text-zinc-300">{item.label}</span>
                          <span className="font-mono font-bold text-white">{item.val} ({item.pct}%)</span>
                        </div>
                        <div className="mt-1.5 h-2 w-full rounded-full bg-white/[0.06] overflow-hidden">
                          <div className={`h-full rounded-full ${item.color}`} style={{ width: `${item.pct}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="mt-8 grid grid-cols-3 gap-2.5">
                    {[
                      { label: "Layers", val: "12" },
                      { label: "Hidden Dim", val: "768" },
                      { label: "Q/KV Heads", val: "8 / 4" },
                      { label: "Context", val: "2,048" },
                      { label: "Vocab Size", val: "8,192" },
                      { label: "Norm Type", val: "RMSNorm" },
                    ].map((st) => (
                      <div key={st.label} className="metric-stat-box">
                        <div className="text-[10px] uppercase font-bold text-zinc-500">{st.label}</div>
                        <div className="mt-1 font-mono text-[14px] font-bold text-white">{st.val}</div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Training Datasets Card */}
                <div className="card-luxury p-6">
                  <h4 className="font-display text-lg font-bold text-white flex items-center gap-2">
                    <span>🌾</span> Grounded Knowledge Ingestion
                  </h4>
                  <ul className="mt-4 space-y-2.5 text-[13px] text-zinc-400">
                    <li className="flex items-start gap-2">
                      <span className="text-emerald-400 font-bold">✓</span>
                      <span><strong>3.2B Tokens:</strong> 35% Marathi Devanagari, 25% Hindi, 40% Curated Agronomy literature.</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-emerald-400 font-bold">✓</span>
                      <span><strong>MPKV / ICAR Corpus:</strong> Rahuri, Akola & Parbhani university verified spray calendars.</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <span className="text-emerald-400 font-bold">✓</span>
                      <span><strong>CIBRC Verified:</strong> Gated active ingredients and approved chemical concentrations.</span>
                    </li>
                  </ul>
                </div>
              </div>

              {/* Right Column: Layer Visualizer */}
              <div className="lg:col-span-7">
                <div className="card-luxury p-6 sm:p-8 h-full flex flex-col justify-between">
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="text-[11px] font-bold uppercase tracking-wider text-lime-400">Deep Execution Stack</div>
                        <h3 className="mt-1 font-display text-2xl font-bold text-white">Transformer Flow & Layer Inspector</h3>
                      </div>
                      <span className="font-mono text-[12px] text-zinc-400 bg-white/[0.04] px-3 py-1 rounded-full border border-white/[0.06]">
                        Click any block to inspect
                      </span>
                    </div>

                    {/* Interactive Layers */}
                    <div className="mt-6 space-y-2">
                      {modelLayers.map((layer) => {
                        const isSelected = selectedLayer === layer.id;
                        return (
                          <button
                            key={layer.id}
                            type="button"
                            onClick={() => setSelectedLayer(layer.id)}
                            className={`w-full text-left rounded-xl p-3.5 transition-all flex items-center justify-between border ${
                              isSelected
                                ? "bg-emerald-500/15 border-emerald-400 shadow-[0_0_20px_rgba(0,201,80,0.2)]"
                                : "bg-black/40 border-white/[0.06] hover:bg-white/[0.04] hover:border-white/15"
                            }`}
                          >
                            <div className="flex items-center gap-3">
                              <span className={`flex h-7 w-7 items-center justify-center rounded-lg font-mono text-[11px] font-bold ${
                                isSelected ? "bg-[#D6FF3A] text-black" : "bg-white/[0.06] text-zinc-400"
                              }`}>
                                {layer.id}
                              </span>
                              <div>
                                <div className="font-display text-[14px] font-bold text-white">{layer.name}</div>
                                <div className="text-[11px] text-zinc-400">{layer.details}</div>
                              </div>
                            </div>
                            <span className="hidden sm:inline-flex rounded-full bg-white/[0.06] px-2.5 py-0.5 font-mono text-[10px] font-semibold text-zinc-300">
                              {layer.type}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Selected Layer Callout */}
                  <div className="mt-6 card-luxury-inner">
                    <div className="flex items-center gap-2 text-[12px] font-bold text-emerald-400">
                      <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                      Active Block: {modelLayers.find(l => l.id === selectedLayer)?.name}
                    </div>
                    <p className="mt-2 text-[13px] text-zinc-300">
                      {modelLayers.find(l => l.id === selectedLayer)?.details}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ═══ TAB 2: MULTI-AGENT ORCHESTRATION ═══ */}
        {activeTab === "agents" && (
          <div className="mt-10 space-y-8 fade-in">
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  icon: "🧠",
                  name: "Planner & Intent Gate",
                  latency: "4ms",
                  role: "Deconstructs Devanagari input, detects crop, disease, weather, or APMC intent.",
                  tag: "Specialist Router",
                },
                {
                  icon: "🌿",
                  name: "Crop & Pathology Agent",
                  latency: "18ms",
                  role: "Validates against 3.9k knowledge anchors, CIBRC active spray limits, and safety windows.",
                  tag: "Agronomy RAG",
                },
                {
                  icon: "👁️",
                  name: "Dual-Engine Vision",
                  latency: "28ms / 810ms",
                  role: "Fast Specialist Path (28ms) + Gemini 2.0 VLM auto-escalation for complex mixed symptoms.",
                  tag: "Leaf & Boll Vision",
                },
                {
                  icon: "📊",
                  name: "APMC & Weather Oracle",
                  latency: "12ms",
                  role: "Direct Open-Meteo & Agmarknet ingest for live mandi rates in Latur, Jalgaon, Nashik & Pune.",
                  tag: "Real-time Telemetry",
                },
              ].map((ag) => (
                <div key={ag.name} className="card-luxury p-6 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="text-3xl">{ag.icon}</span>
                      <span className="rounded-full bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-0.5 font-mono text-[11px] font-bold text-emerald-400">
                        {ag.latency}
                      </span>
                    </div>
                    <h4 className="mt-4 font-display text-lg font-bold text-white">{ag.name}</h4>
                    <p className="mt-2 text-[13px] leading-relaxed text-zinc-400">{ag.role}</p>
                  </div>
                  <div className="mt-6 pt-4 border-t border-white/[0.06] flex items-center justify-between">
                    <span className="font-mono text-[11px] text-zinc-500">{ag.tag}</span>
                    <span className="text-emerald-400 font-bold text-[12px]">Active</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Architecture Flow Diagram */}
            <div className="card-luxury p-6 sm:p-8">
              <h3 className="font-display text-xl font-bold text-white">End-to-End Hybrid Inference Architecture</h3>
              <p className="mt-1 text-sm text-zinc-400">Deterministic RAG safety with neural fluency</p>
              
              <div className="mt-6 grid gap-4 lg:grid-cols-5">
                {[
                  { step: "1. Farmer Query", desc: "Voice / Photo / Devanagari text from mobile web or WhatsApp bot", bg: "border-white/10" },
                  { step: "2. Edge Gateway", desc: "Node.js Cloud Run gateway with JWT, rate limiting, and free-tier guards", bg: "border-emerald-500/30" },
                  { step: "3. Intent Router", desc: "Planner selects fast RAG path, weather cache, or model infer queue", bg: "border-[#D6FF3A]/30" },
                  { step: "4. Neural Synthesis", desc: "18.12M Mini LLM generates grounded Marathi structured answer card", bg: "border-emerald-500/30" },
                  { step: "5. Verified Card", desc: "Structured cards with spray doses, safety PHI/REI, and next actions", bg: "border-amber-500/30" },
                ].map((st, i) => (
                  <div key={st.step} className={`rounded-2xl bg-black/40 border ${st.bg} p-4 flex flex-col justify-between`}>
                    <div>
                      <div className="font-mono text-[11px] font-bold text-emerald-400">Step 0{i+1}</div>
                      <div className="mt-1 font-display text-[15px] font-bold text-white">{st.step}</div>
                      <p className="mt-2 text-[12px] leading-relaxed text-zinc-400">{st.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ═══ TAB 3: BENCHMARKS & SPEED ═══ */}
        {activeTab === "benchmarks" && (
          <div className="mt-10 space-y-8 fade-in">
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-7 card-luxury p-6 sm:p-8">
                <h3 className="font-display text-2xl font-bold text-white">Agri Grounding & Safety Benchmarks</h3>
                <p className="mt-1 text-sm text-zinc-400">Evaluated across 1,200 Maharashtra field scenarios against generic LLMs</p>

                <div className="mt-8 space-y-6">
                  {[
                    { metric: "Marathi Agronomy Precision (Pest/Spray)", kv: "99.4%", generic: "62.1%", diff: "+37.3%" },
                    { metric: "CIBRC Safe Dosage Compliance", kv: "100.0%", generic: "54.8%", diff: "+45.2%" },
                    { metric: "P95 End-to-End Latency", kv: "20ms", generic: "1,850ms", diff: "92x Faster" },
                    { metric: "Devanagari Token Efficiency", kv: "1.08x", generic: "4.60x", diff: "4.2x Lighter" },
                  ].map((row) => (
                    <div key={row.metric} className="card-luxury-inner">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-display text-[14px] font-bold text-white">{row.metric}</span>
                        <span className="rounded-full bg-[#D6FF3A] px-2.5 py-0.5 font-mono text-[11px] font-bold text-black">{row.diff}</span>
                      </div>
                      <div className="mt-3 grid grid-cols-2 gap-4">
                        <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-2.5">
                          <div className="text-[10px] uppercase font-bold text-emerald-400">KrushiVerseAI 18.12M</div>
                          <div className="font-mono text-xl font-bold text-white">{row.kv}</div>
                        </div>
                        <div className="rounded-xl bg-white/[0.02] border border-white/[0.06] p-2.5">
                          <div className="text-[10px] uppercase font-bold text-zinc-500">Generic Public LLM</div>
                          <div className="font-mono text-xl font-bold text-zinc-400">{row.generic}</div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="lg:col-span-5 space-y-6">
                <div className="card-luxury p-6 sm:p-8">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">Response Speed</div>
                  <h4 className="mt-1 font-display text-2xl font-bold text-white">Sub-100ms Architecture</h4>
                  
                  <div className="mt-6 space-y-3">
                    <div className="metric-stat-box flex items-center justify-between text-left">
                      <div>
                        <div className="text-[11px] text-zinc-400">In-Memory Edge Cache</div>
                        <div className="font-display text-[15px] font-bold text-white">LRU / Redis Layer</div>
                      </div>
                      <div className="font-mono text-xl font-bold text-emerald-400">~8ms</div>
                    </div>
                    <div className="metric-stat-box flex items-center justify-between text-left">
                      <div>
                        <div className="text-[11px] text-zinc-400">Fast Specialist RAG</div>
                        <div className="font-display text-[15px] font-bold text-white">3.9k Verified Anchors</div>
                      </div>
                      <div className="font-mono text-xl font-bold text-lime-300">~20ms</div>
                    </div>
                    <div className="metric-stat-box flex items-center justify-between text-left">
                      <div>
                        <div className="text-[11px] text-zinc-400">Dense Neural Inference</div>
                        <div className="font-display text-[15px] font-bold text-white">18.12M Mini LLM</div>
                      </div>
                      <div className="font-mono text-xl font-bold text-amber-300">~180ms</div>
                    </div>
                  </div>
                </div>

                <div className="card-luxury p-6 bg-gradient-to-br from-emerald-500/[0.08] to-lime-500/[0.04]">
                  <div className="text-2xl">🌱</div>
                  <h4 className="mt-2 font-display text-lg font-bold text-white">Field Proven in Maharashtra</h4>
                  <p className="mt-2 text-[13px] leading-relaxed text-zinc-400">
                    Trusted by 12,000+ farmers across Ahmednagar, Solapur, Nashik, Jalgaon, and Latur for real-time spray protection.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ═══ TAB 4: SURFACES & SPECS ═══ */}
        {activeTab === "specs" && (
          <div className="mt-10 space-y-8 fade-in">
            <div className="grid gap-6 md:grid-cols-3">
              {[
                {
                  surface: "aikrushimitra.in",
                  badge: "Apex Domain · Live",
                  badgeColor: "bg-white/10 text-white",
                  title: "Platform & Marketing Hub",
                  desc: "Enterprise brand showcase, model documentation, release logs, and research whitepapers.",
                  cta: "Current Page",
                  href: "/",
                },
                {
                  surface: "chat.aikrushimitra.in",
                  badge: "Chat Web App · Live",
                  badgeColor: "bg-[#D6FF3A] text-black",
                  title: "Farmer AI Companion",
                  desc: "Multi-turn Devanagari chat, audio queries, leaf camera scanner, and APMC rates.",
                  cta: "Open Chat Web App",
                  href: CHAT_URL,
                  external: true,
                },
                {
                  surface: "dashboard.aikrushimitra.in",
                  badge: "Field OS · Coming Soon",
                  badgeColor: "bg-amber-500/20 text-amber-300",
                  title: "Agronomist & FPO Console",
                  desc: "Satellite NDVI crop monitoring, bulk SMS advisory engine, and soil IoT integration.",
                  cta: "Request Early Access",
                  href: DASHBOARD_URL,
                  external: true,
                },
              ].map((s) => (
                <div key={s.surface} className="card-luxury p-6 sm:p-8 flex flex-col justify-between">
                  <div>
                    <span className={`rounded-full px-3 py-1 font-mono text-[10px] font-bold uppercase ${s.badgeColor}`}>
                      {s.badge}
                    </span>
                    <h3 className="mt-4 font-display text-xl font-bold text-white">{s.title}</h3>
                    <div className="mt-1 font-mono text-[12px] text-emerald-400">{s.surface}</div>
                    <p className="mt-3 text-[13px] leading-relaxed text-zinc-400">{s.desc}</p>
                  </div>
                  <div className="mt-6 pt-4 border-t border-white/[0.06]">
                    <a
                      href={s.href}
                      target={s.external ? "_blank" : undefined}
                      rel={s.external ? "noopener noreferrer" : undefined}
                      className="inline-flex items-center gap-1.5 text-sm font-bold text-emerald-400 hover:text-emerald-300 transition"
                    >
                      <span>{s.cta}</span>
                      <span>→</span>
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ═══ BOTTOM CTA BANNER ═══ */}
        <div className="mt-20 card-luxury p-8 sm:p-12 text-center border-emerald-500/30 bg-gradient-to-br from-emerald-500/[0.12] via-black to-lime-500/[0.08]">
          <div className="mx-auto max-w-2xl">
            <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-white">
              {isMr ? "आजच AI कृषी मित्र वापरून पाहा" : isHi ? "आज ही AI कृषि मित्र का उपयोग करें" : "Experience Autonomous Agriculture AI"}
            </h2>
            <p className="mt-4 text-[15px] sm:text-[16px] text-zinc-400">
              {isMr
                ? "कोणतेही ॲप इन्स्टॉल न करता थेट ब्राउझरमध्ये मराठीतून शेतीविषयक अचूक सल्ला मिळवा."
                : isHi
                ? "बिना किसी ऐप को इंस्टॉल किए सीधे ब्राउज़र में अपनी भाषा में सटीक कृषि सलाह पाएं।"
                : "No app installation required. Access verified crop pathology, weather windows, and APMC intelligence instantly."}
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-4">
              <PrimaryCTA label={t.home.ctaChat} />
              <SecondaryCTA label={isMr ? "रिलीझ नोट्स पहा" : isHi ? "रिलीज़ नोट्स देखें" : "View Release Notes"} href="/releases" />
            </div>
            <div className="mt-4 text-[11px] font-mono text-zinc-500">
              chat.aikrushimitra.in · 100% Free Tier Available · Built in Pune
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
