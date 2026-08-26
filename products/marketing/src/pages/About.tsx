import { COMPANY, CHAT_URL } from "../lib/config";
import { PrimaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function About() {
  const { t, lang } = useI18n();
  const a = t.aboutPage;
  const isMr = lang === "mr";
  const isHi = lang === "hi";

  return (
    <div className="relative min-h-screen bg-[#030706] font-sans antialiased overflow-hidden py-12 sm:py-16">
      {/* ═══ AMBIENT GLOW SYSTEM ═══ */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden z-0">
        <div className="glow-orb-emerald -top-24 left-1/4 h-[600px] w-[600px] opacity-20" />
        <div className="glow-orb-lime top-1/2 -right-32 h-[500px] w-[500px] opacity-15" />
      </div>

      <div className="relative z-10 mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        {/* ═══ HERO SECTION ═══ */}
        <div className="mx-auto max-w-4xl text-center fade-in">
          <div className="page-header-eyebrow">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_rgba(0,201,80,0.8)]" />
            <span>{a.eyebrow}</span>
          </div>

          <h1 className="mt-4 page-header-title">
            {isMr ? "भारताच्या कृषी क्रांतीसाठी " : isHi ? "भारत की कृषि क्रांति के लिए " : "Pioneering Agri AI from Pune for "}
            <span className="brand-text">{COMPANY.name}</span>
          </h1>

          <p className="page-header-sub mx-auto">
            {a.p1} {isMr ? "आमचा थेट चॅट प्लॅटफॉर्म " : isHi ? "हमारा लाइव चैट प्लेटफॉर्म " : "Our live intelligence platform "}
            <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="text-emerald-400 font-bold hover:underline">
              chat.aikrushimitra.in
            </a>{" "}
            {isMr ? "वर कार्यरत आहे." : isHi ? "पर सक्रिय है।" : "is now live across Maharashtra."}
          </p>
        </div>

        {/* ═══ FOUNDER & MISSION BENTO ═══ */}
        <div className="mt-14 grid gap-8 lg:grid-cols-12">
          {/* Founder Profile Card */}
          <div className="lg:col-span-5 space-y-6">
            <div className="card-luxury p-8 bg-gradient-to-br from-emerald-500/[0.12] via-black to-lime-500/[0.06] border-emerald-500/25">
              <div className="flex items-center gap-4">
                <div className="h-20 w-20 rounded-2xl bg-gradient-to-br from-emerald-400 to-[#D6FF3A] p-0.5 shadow-[0_0_25px_rgba(0,201,80,0.3)]">
                  <div className="h-full w-full rounded-[14px] bg-[#07100b] flex items-center justify-center text-3xl">
                    🌾
                  </div>
                </div>
                <div>
                  <div className="badge-pill-lime text-[10px]">Founder & CEO</div>
                  <h3 className="mt-1 font-display text-2xl font-bold text-white">{COMPANY.founder}</h3>
                  <p className="text-[13px] text-emerald-400 font-medium">{COMPANY.founderRole} · {COMPANY.city}</p>
                </div>
              </div>

              <p className="mt-5 text-[14px] leading-relaxed text-zinc-300">
                {isMr
                  ? "महाराष्ट्रातील १२,०००+ शेतकऱ्यांसाठी स्वायत्त आणि उच्च दर्जाचे AI मॉडेल तयार करण्याचा आमचा ध्यास आहे. पुणे येथील रिसर्च लॅबमधून भारतीय भाषांमध्ये प्रथम दर्जाचे कृषी मॉडेल विकसित केले आहे."
                  : isHi
                  ? "महाराष्ट्र के 12,000+ किसानों के लिए स्वायत्त और उच्च स्तरीय AI मॉडल विकसित करना हमारा लक्ष्य है। पुणे रिसर्च लैब से भारतीय भाषाओं में शीर्ष कृषि मॉडल तैयार किया गया है।"
                  : "Dedicated to building sovereign, field-grounded artificial intelligence for 12,000+ Indian farmers. Engineering indigenous small language models with multi-agent safety from Pune."}
              </p>

              <div className="mt-6 pt-5 border-t border-white/[0.08] flex flex-wrap items-center justify-between gap-3">
                <span className="rounded-full bg-white/[0.06] px-3 py-1 font-mono text-[11px] text-zinc-300 border border-white/[0.08]">
                  DipTech AI Pune
                </span>
                <span className="badge-pill-emerald text-[11px]">
                  18.12M Model Architect
                </span>
              </div>
            </div>

            {/* Quick Metrics Grid */}
            <div className="grid grid-cols-2 gap-3">
              {[
                { k: a.company, v: COMPANY.name },
                { k: a.product, v: COMPANY.product },
                { k: a.platform, v: COMPANY.platform },
                { k: a.location, v: COMPANY.city },
              ].map((row) => (
                <div key={row.k} className="metric-stat-box text-left">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-zinc-500">{row.k}</div>
                  <div className="mt-1 font-display text-sm font-bold text-white truncate">{row.v}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Vision & Narrative */}
          <div className="lg:col-span-7 space-y-6">
            <div className="card-luxury p-8">
              <h3 className="font-display text-2xl font-bold text-white flex items-center gap-2">
                <span>🎯</span> {isMr ? "आमचे उद्दिष्ट व धोरण" : isHi ? "हमारा दृष्टिकोण व नीति" : "Our Vision for Bharat"}
              </h3>
              <div className="mt-4 space-y-4 text-[15px] leading-relaxed text-zinc-400">
                <p>{a.p2}</p>
                <p>{a.p3}</p>
              </div>

              {/* 4 Core Pillars */}
              <div className="mt-8 grid gap-3 sm:grid-cols-2">
                {[
                  {
                    icon: "🇮🇳",
                    title: isMr ? "मराठी व प्रादेशिक भाषा" : isHi ? "मातृभाषा व क्षेत्रीय संवाद" : "Regional Language First",
                    body: isMr ? "शेतातील बोलीभाषेत अचूक संवाद, केवळ इंग्रजीचे भाषांतर नव्हे." : isHi ? "खेत की बोली में सटीक संवाद, केवल अनुवाद नहीं।" : "True field dialect understanding, not generic machine translation.",
                  },
                  {
                    icon: "⚡",
                    title: isMr ? "अतिवेगवान RAG (~20ms)" : isHi ? "अति-त्वरित RAG (~20ms)" : "Sub-20ms Field Latency",
                    body: isMr ? "२G/३G नेटवर्कवरही क्षणार्धात अचूक फवारणी सल्ला." : isHi ? "धीमे नेटवर्क पर भी तुरंत सटीक कीटनाशक सलाह।" : "Optimized for rural edge networks with lightweight payload.",
                  },
                  {
                    icon: "🛡",
                    title: isMr ? "शास्त्रीय अचूकता (CIBRC)" : isHi ? "वैज्ञानिक प्रमाणिकता (CIBRC)" : "CIBRC Gated Safety",
                    body: isMr ? "राहुरी व अकोला विद्यापीठाच्या शिफारशींनुसार प्रमाणित." : isHi ? "कृषि विश्वविद्यालयों द्वारा प्रमाणित सुरक्षित दवाएं।" : "Strict adherence to approved chemicals and university calendars.",
                  },
                  {
                    icon: "🔐",
                    title: isMr ? "शेतकरी डेटा गोपनीयता" : isHi ? "किसान डेटा गोपनीयता" : "Farmer Data Sovereignty",
                    body: isMr ? "शेतकऱ्यांचा डेटा १००% सुरक्षित आणि गोपनीय." : isHi ? "किसान डेटा पूरी तरह सुरक्षित व निजी।" : "Zero data monetization; privacy protected end-to-end.",
                  },
                ].map((v) => (
                  <div key={v.title} className="card-luxury-inner">
                    <div className="text-2xl">{v.icon}</div>
                    <div className="mt-2 font-display text-[15px] font-bold text-white">{v.title}</div>
                    <div className="mt-1 text-[12px] leading-relaxed text-zinc-400">{v.body}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* ═══ TIMELINE & MILESTONES ═══ */}
        <div className="mt-16 card-luxury p-8 sm:p-12">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">Chronological Evolution</div>
              <h3 className="mt-1 font-display text-2xl sm:text-3xl font-extrabold text-white">
                {isMr ? "प्रगतीचा प्रवास · २०२४ ते २०२६" : isHi ? "प्रगति की यात्रा · 2024 से 2026" : "Engineering Milestones"}
              </h3>
            </div>
            <span className="badge-pill-lime">
              {isMr ? "सतत कार्यरत" : isHi ? "निरंतर प्रगति" : "Continuous Deployment"}
            </span>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                period: "2024 Q1",
                title: isMr ? "पुण्यात DipTech AI ची स्थापना" : isHi ? "पुणे में DipTech AI की स्थापना" : "Founded DipTech AI in Pune",
                desc: isMr ? "भारतीय शेतीसाठी स्वदेशी AI मॉडेल विकसित करण्याचा संकल्प." : isHi ? "भारतीय कृषि के लिए स्वदेशी AI मॉडल का संकल्प।" : "Initiated indigenous agricultural AI research in Pune.",
                status: "Completed",
              },
              {
                period: "2024 Q3",
                title: isMr ? "KrushiVerseAI Mini v1 (6M)" : isHi ? "KrushiVerseAI Mini v1 (6M)" : "KrushiVerseAI Mini v1 (6M)",
                desc: isMr ? "महाराष्ट्रातील पिकांसाठी पहिले मराठी डीप-लर्निंग मॉडेल." : isHi ? "महाराष्ट्र की फसलों के लिए पहला मराठी मॉडल।" : "First Marathi-first agricultural deep learning model.",
                status: "Completed",
              },
              {
                period: "2025 Q1",
                title: isMr ? "Mini v3 (18.12M) + Chat Live" : isHi ? "Mini v3 (18.12M) + Chat Live" : "Mini v3 (18.12M) + Live Chat",
                desc: isMr ? "१२,०००+ शेतकरी वापरकर्ते व ३,९००+ सत्य ज्ञान स्रोत समाविष्ट." : isHi ? "12,000+ किसान और 3,900+ सत्यापित स्रोत शामिल।" : "Deployed to chat.aikrushimitra.in serving 12k+ farmers.",
                status: "Live in Production",
              },
              {
                period: "2026 Q2",
                title: isMr ? "Farmer Dashboard & Field OS" : isHi ? "Farmer Dashboard & Field OS" : "Farmer Dashboard & Field OS",
                desc: isMr ? "सॅटेलाइट NDVI व रिअल-टाइम वेदर सेन्सर्सचे एकत्रीकरण." : isHi ? "सैटेलाइट NDVI व लाइव वेदर सेंसर्स का एकीकरण।" : "NDVI satellite analytics & cooperative IoT rollout.",
                status: "In Progress",
              },
            ].map((m, i) => (
              <div key={m.period} className="card-luxury-inner relative flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[12px] font-bold text-emerald-400">{m.period}</span>
                    <span className="rounded-full bg-white/[0.06] px-2 py-0.5 font-mono text-[9px] text-zinc-400">
                      Step 0{i+1}
                    </span>
                  </div>
                  <h4 className="mt-3 font-display text-base font-bold text-white">{m.title}</h4>
                  <p className="mt-2 text-[12.5px] leading-relaxed text-zinc-400">{m.desc}</p>
                </div>
                <div className="mt-4 pt-3 border-t border-white/[0.06] flex items-center gap-1.5 text-[11px] font-semibold text-emerald-300">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  <span>{m.status}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* ═══ CONTACT & COLLABORATION ═══ */}
        <div className="mt-16 mx-auto max-w-2xl text-center">
          <div className="card-luxury p-8 sm:p-10 border-emerald-500/30 bg-gradient-to-br from-emerald-500/[0.08] to-lime-500/[0.04]">
            <h3 className="font-display text-2xl font-bold text-white">
              {isMr ? "आमच्याशी संपर्क साधा" : isHi ? "हमसे संपर्क करें" : "Collaborate with DipTech AI"}
            </h3>
            <p className="mt-3 text-sm text-zinc-400">
              {isMr
                ? "शेतकरी उत्पादक कंपन्या (FPO), कृषी शास्त्रज्ञ आणि संशोधकांचे सहकार्य स्वागतार्ह आहे."
                : isHi
                ? "किसान उत्पादक संगठन (FPO), कृषि वैज्ञानिक और शोधकर्ताओं का स्वागत है।"
                : "Open for collaborations with FPOs, agricultural universities, and researchers."}
            </p>
            <div className="mt-6 flex flex-col items-center gap-3">
              <PrimaryCTA label={t.home.ctaChat} />
              <a
                href={`mailto:${COMPANY.email}`}
                className="font-mono text-sm font-semibold text-emerald-400 hover:text-emerald-300 transition underline underline-offset-4"
              >
                {COMPANY.email}
              </a>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
