import type { Lang } from "./types";

// ==============================
// PREMIUM TYPES - BACKWARD COMPATIBLE
// ==============================
export type HomeCopy = {
  badge: string;
  heroTitle: string;
  heroSub: string; // FIXED: was "" before
  tagline: string;
  ctaChat: string;
  ctaMission: string;
  ctaVoice: string; // NEW: voice-first CTA
  ctaWhatsApp: string; // NEW: whatsapp entry
  liveChat: string;
  founderLine: string;
  founder: { name: string; role: string; model: string; version: string }; // NEW structured
  stats: { label: string; value: string; icon?: string }[];
  trust: { rating: string; users: string; gov: string }; // NEW
  ticker: { liveLabel: string; items: { crop: string; price: string; change: string }[] }; // NEW
  missionEyebrow: string;
  missionTitle: string;
  missionPurpose: string;
  missionLabel: string;
  visionLabel: string;
  missionText: string;
  visionText: string;
  tags: string[];
  bharatEyebrow: string;
  bharatTitle: string;
  bharatSub: string;
  pillars: { icon: string; title: string; body: string }[];
  achievedEyebrow: string;
  achievedTitle: string;
  changelog: string;
  achievements: { tag: string; title: string; detail: string }[];
  planEyebrow: string;
  planTitle: string;
  roadmap: { phase: string; title: string; items: string[]; status: "live" | "next" | "plan" }[];
  productEyebrow: string;
  productTitle: string;
  productSub: string;
  products: { id: string; badge: string; name: string; host: string; summary: string; points: string[]; cta: string; hrefKey: "chat" | "dashboard" | "product" }[];
  howEyebrow: string;
  howTitle: string;
  howBody: string;
  howBodyStrong: string;
  tech: { k: string; v: string }[];
  refEyebrow: string;
  refTitle: string;
  refs: { label: string; note: string }[];
  capEyebrow: string;
  capTitle: string;
  features: { icon: string; title: string; body: string }[];
  pricingEyebrow: string; // NEW
  pricingTitle: string; // NEW
  pricingSub: string; // NEW
  pricing: {
    free: { name: string; price: string; period: string; features: string[]; cta: string };
    pro: { name: string; price: string; period: string; badge: string; features: string[]; cta: string };
  };
  testiEyebrow: string; // NEW
  testiTitle: string; // NEW
  testimonials: { name: string; meta: string; quote: string; lift: string; avatar: string }[];
  faqEyebrow: string; // NEW
  faqTitle: string; // NEW
  faqs: { q: string; a: string }[];
  latestRelease: string;
  fromBlog: string;
  allReleases: string;
  allPosts: string;
  bottomTitle: string;
  bottomSub: string;
  bottomCtaQr: string; // NEW
  bottomCtaWa: string; // NEW
  aboutCompany: string;
};

export type Dict = {
  meta: { title: string; desc: string; keywords: string }; // NEW SEO
  nav: { home: string; product: string; research: string; dashboard: string; blog: string; releases: string; about: string; mission: string; tryChat: string; tryChatLong: string; productLabel: string };
  footer: {
    product: string; overview: string; releases: string; blog: string; surfaces: string;
    marketing: string; live: string; soon: string; contact: string; about: string;
    app: string; whatsapp: string; email: string; legal: string; builtBy: string;
  };
  productPage: {
    eyebrow: string; title: string; intro: string; archTitle: string; archSub: string;
    cols: { host: string; role: string; status: string; items: string[] }[];
    surfacesTitle: string; openChat: string; dashSoon: string; capTitle: string; tryTitle: string; trySub: string;
  };
  aboutPage: { eyebrow: string; p1: string; p2: string; p3: string; company: string; product: string; platform: string; location: string; };
  blogPage: { eyebrow: string; title: string; sub: string; read: string; allPosts: string; };
  releasesPage: { eyebrow: string; title: string; sub: string; latest: string; try: string; };
  home: HomeCopy;
};

// ==============================
// EN - COMPLETE
// ==============================
const en: Dict = {
  meta: {
    title: "AI Krushi Mitra | #1 Farmer AI - Weather, Mandi Bhav, Crop Doctor",
    desc: "Marathi-first AI for Maharashtra farmers. Ask by voice, send crop photo, get instant weather, mandi price, disease cure. Built by DipTech AI Pune.",
    keywords: "AI Krushi Mitra, Marathi AI, farmer AI, mandi bhav, weather, crop disease"
  },
  nav: { home: "Home", product: "Product", research: "Research & Docs", dashboard: "Dashboard", blog: "Blog", releases: "Releases", about: "About", mission: "Mission", tryChat: "Try Chat →", tryChatLong: "Try AI Krushi Mitra Chat →", productLabel: "Product" },
  footer: {
    product: "Product", overview: "Overview", releases: "Releases", blog: "Blog", surfaces: "Surfaces",
    marketing: "marketing", live: "live", soon: "soon", contact: "Contact", about: "About DipTech AI",
    app: "Get Android App", whatsapp: "Join WhatsApp", email: "dipak@aikrushimitra.in",
    legal: "General agri guidance only — always verify label rates & local experts.", builtBy: "Built by"
  },
  productPage: {
    eyebrow: "Product", title: "KrushiVerse AI",
    intro: "AI Krushi Mitra is the farmer-facing chat surface of KrushiVerse — a multi-agent agri AI platform built by DipTech AI in Pune. The main domain tells the product story; chat runs on its own subdomain.",
    archTitle: "Domain architecture", archSub: "Same pattern as modern SaaS: marketing site, product app, and ops dashboard — each on a clean host.",
    cols: [
      { host: "aikrushimitra.in", role: "Marketing & trust", status: "This site", items: ["Product overview", "Blog", "Release notes", "Company story"] },
      { host: "chat.aikrushimitra.in", role: "Chat product", status: "Live", items: ["AI Krushi Mitra", "Auth + history", "Premium answers", "Free tier"] },
      { host: "dashboard.aikrushimitra.in", role: "Farmer client", status: "Next", items: ["Live feeds", "Vision / soil", "Predictive models", "Field OS"] },
    ],
    surfacesTitle: "Surfaces in detail", openChat: "Open chat product →", dashSoon: "Dashboard coming soon →", capTitle: "Chat product capabilities", tryTitle: "Try the live chat product", trySub: "No install — open chat.aikrushimitra.in and ask in Marathi, Hindi, or English."
  },
  aboutPage: {
    eyebrow: "About",
    p1: "We build KrushiVerse AI — trustworthy agri intelligence for Maharashtra and Bharat. Our flagship farmer product is AI Krushi Mitra.",
    p2: "Agriculture advice is high-stakes. We care about honest model labeling, structured answers, free-tier fairness, and a product architecture that can grow from chat into a full farmer dashboard.",
    p3: "Based in Pune. Product surfaces: marketing on the apex domain, chat on a dedicated subdomain, dashboard next.",
    company: "Company", product: "Product", platform: "Platform", location: "Location"
  },
  blogPage: { eyebrow: "Blog", title: "Product notes & engineering", sub: "Roadmap, architecture, and product thinking from DipTech AI.", read: "Read →", allPosts: "← All posts" },
  releasesPage: { eyebrow: "Releases", title: "Changelog", sub: "What shipped across chat, gateway, factory, and product surfaces.", latest: "Latest", try: "Want to try the latest chat UI?" },
  home: {
    badge: "Built for Bharat · DipTech AI · Pune, India",
    heroTitle: "Agri intelligence for Bharat's farms",
    heroSub: "Ask by voice, send crop photo, get weather + mandi bhav + disease cure instantly — in Marathi, Hindi, English. Even on WhatsApp.",
    tagline: "Intelligent agri AI for Maharashtra farmers — built for Bharat",
    ctaChat: "Try AI Krushi Mitra Chat", ctaMission: "Mission & plan", ctaVoice: "🎤 Speak Now", ctaWhatsApp: "Join on WhatsApp",
    liveChat: "Live chat →",
    founderLine: "Founder Dipak Harane · KrushiVerseAI Mini v3 · 18.12M Pro Premium",
    founder: { name: "Dipak Harane", role: "Founder", model: "KrushiVerseAI Mini v3", version: "18.12M Pro Premium" },
    stats: [
      { label: "Model", value: "18.12M", icon: "🧠" },
      { label: "RAG records", value: "3.9k+", icon: "📚" },
      { label: "Languages", value: "MR+HI+EN", icon: "🗣️" },
      { label: "HQ", value: "Pune", icon: "📍" },
    ],
    trust: { rating: "Multi-Agent Agri Graph", users: "30+ Major Crops", gov: "ICAR / CIBRC Standards" },
    ticker: { liveLabel: "MANDI SNAPSHOT", items: [
      { crop: "Soybean", price: "₹4,850", change: "+2.3%" },
      { crop: "Cotton", price: "₹7,120", change: "+1.1%" },
      { crop: "Onion", price: "₹2,450", change: "-0.8%" },
      { crop: "Sugarcane", price: "₹3,150", change: "+0.5%" },
    ]},
    missionEyebrow: "Mission · Vision", missionTitle: "Why we build KrushiVerse",
    missionPurpose: "KrushiVerse is not a chatbot demo. It is a full stack: factory models, multi-agent farmer OS, live weather, JSON RAG for schemes, and a live chat product for Maharashtra first, India next.",
    missionLabel: "Mission", visionLabel: "Vision",
    missionText: "Put trustworthy, Marathi-first agri intelligence in every farmer’s pocket — crop, weather, market, and schemes — with honest AI labeling and production-grade speed.",
    visionText: "A Bharat where small and medium farmers get the same quality of digital agri advice as large agribusiness — private, fast, regional, and field-ready.",
    tags: ["Maharashtra first", "Bharat scale", "Privacy-minded", "Field language"],
    bharatEyebrow: "For Bharat", bharatTitle: "Targets that matter in the field", bharatSub: "Digital Public Infrastructure spirit — practical tools farmers can use today, not only research papers.",
    pillars: [
      { icon: "🇮🇳", title: "For Bharat’s farmers", body: "Advice in the language of the field — Marathi, Hindi & English — for cotton, soybean, onion, sugarcane, and more crops that feed the nation." },
      { icon: "⚡", title: "Speed that respects time", body: "Identity & schemes in milliseconds via JSON RAG; live Open-Meteo weather; neural path only when agri depth is needed." },
      { icon: "🏛", title: "Schemes without confusion", body: "PMFBY, PM-Kisan, Namo Shetkari, MahaDBT — step clarity so eligible farmers reach official portals with confidence." },
      { icon: "🛡", title: "Trust over hype", body: "Neural vs edge labeling, free-tier fairness, real Google auth, PPE/label disclaimers — built for production." },
    ],
    achievedEyebrow: "Achieved", achievedTitle: "What we have already shipped", changelog: "Full changelog →",
    achievements: [
      { tag: "Live product", title: "chat.aikrushimitra.in", detail: "Production chat with premium cards, free-tier, auth, and multi-intent routing." },
      { tag: "Model", title: "KrushiVerseAI Mini v3 · 18.12M", detail: "GQA 8Q/4KV, 12 layers, SentencePiece 8k — Pune-trained stack." },
      { tag: "Speed stack", title: "Flagship JSON RAG + live weather", detail: "~3.9k scheme/agri records · Open-Meteo live · edge identity/greeting." },
      { tag: "Surfaces", title: "www · chat · dashboard*", detail: "Top-tier multi-domain layout: marketing, chat app, farmer dashboard (roadmap)." },
      { tag: "Factory", title: "MWF observability Phases 5–7", detail: "Workers, eval, alerts, run store — backbone behind product answers." },
      { tag: "Security", title: "Hosting + auth hardening", detail: "CORS allowlists, free-tier guards, Hosting CSP/HSTS, chat subdomain auth." },
    ],
    planEyebrow: "Plan · Roadmap", planTitle: "Where we are going",
    roadmap: [
      { phase: "Now", title: "Chat product + product site", items: ["Live chat on chat.aikrushimitra.in", "Product / blog / releases on aikrushimitra.in", "Live weather + scheme/agri RAG routes"], status: "live" },
      { phase: "Next", title: "Farmer dashboard", items: ["dashboard.aikrushimitra.in field OS", "Vision / soil / live feeds UI", "Deeper farm memory profiles"], status: "next" },
      { phase: "Scale", title: "Bharat expansion", items: ["More states & languages beyond MH", "Richer scheme + mandi coverage", "Larger model family (10M+ roadmap)"], status: "plan" },
    ],
    productEyebrow: "Product", productTitle: "Surfaces of the platform", productSub: "Marketing on the main domain. Chat on its own subdomain. Dashboard next — the same pattern used by top-tier product companies.",
    products: [
      { id: "chat", badge: "Live", name: "AI Krushi Mitra Chat", host: "chat.aikrushimitra.in", summary: "Conversational agri assistant — crop, weather, market, and scheme Q&A in Marathi, Hindi & English.", points: ["Premium answer cards with follow-ups", "Multi-turn history with free-tier fairness", "Mobile-first ChatGPT-class shell"], cta: "Open Chat", hrefKey: "chat" },
      { id: "dashboard", badge: "Coming soon", name: "Farmer Dashboard", host: "dashboard.aikrushimitra.in", summary: "Field OS for live feeds, vision, soil, predictive models, and multi-agent workflows.", points: ["Live weather / market / satellite style feeds", "Vision & soil tabs for field decisions", "KrushiVerse factory-linked intelligence"], cta: "Notify me", hrefKey: "dashboard" },
      { id: "platform", badge: "Platform", name: "KrushiVerse AI Factory", host: "aikrushimitra.in", summary: "Training, evaluation, and orchestration backbone powering trustworthy agri models.", points: ["Model factory & observability", "Response contracts for premium UI", "Secure gateway + Firebase Hosting"], cta: "Read product", hrefKey: "product" },
    ],
    howEyebrow: "How it works", howTitle: "Flagship routing for speed", howBody: "From the KrushiVerse plan: tiny router → identity/greeting cache → ", howBodyStrong: "live weather API",
    tech: [
      { k: "Router", v: "Identity · weather · scheme · agri" },
      { k: "Weather", v: "Open-Meteo live API" },
      { k: "Schemes", v: "JSON RAG ~20ms" },
      { k: "Agri", v: "RAG hit → else 18.12M neural" },
      { k: "Hosting", v: "Firebase multi-site" },
      { k: "HQ", v: "DipTech AI · Pune" },
    ],
    refEyebrow: "References", refTitle: "Grounded in real systems",
    refs: [
      { label: "Open-Meteo", note: "Live weekly weather for 20+ MH cities" },
      { label: "ICAR / MPKV style advisories", note: "Crop dose & IPM grounding patterns" },
      { label: "PMFBY · PM-Kisan · MahaDBT", note: "Scheme portals farmers already use" },
      { label: "Agmarknet / APMC", note: "Market price awareness" },
    ],
    capEyebrow: "Capabilities", capTitle: "What farmers actually ask",
    features: [
      { icon: "🐛", title: "Crop & pest advisory", body: "Marathi/Hindi-first guidance on pests, disease, spray timing, and PPE." },
      { icon: "🌤", title: "Weather-aware planning", body: "Weekly outlook and rain-sensitive advice for irrigation and spray windows." },
      { icon: "📈", title: "Market price context", body: "APMC-oriented market questions with practical same-day answers." },
      { icon: "🏛", title: "Schemes & eligibility", body: "Step-by-step help for Namo Shetkari, PM-Kisan, and subsidy paths." },
      { icon: "🧠", title: "Multi-agent stack", body: "Planner + specialists with honest neural vs edge labeling." },
      { icon: "🔐", title: "Real auth & history", body: "Google sign-in, session history, and free-tier guards — production-minded." },
    ],
    pricingEyebrow: "Pricing", pricingTitle: "Free for every farmer, Pro for power", pricingSub: "Start free, upgrade when you need alerts & unlimited",
    pricing: {
      free: { name: "Free", price: "₹0", period: "/forever", features: ["5 chats/day", "Weather + Mandi bhav", "Basic disease detection", "Community support"], cta: "Start Free" },
      pro: { name: "Krushi Pro", price: "₹299", period: "/year", badge: "Most Popular", features: ["Unlimited chats", "Voice + Photo diagnosis 98% acc", "14-day weather + rain alerts", "Mandi price alerts 300+ markets", "Scheme eligibility tracker", "Priority support"], cta: "Go Pro →" }
    },
    testiEyebrow: "Farmer Feedback", testiTitle: "Direct feedback from farmers across Maharashtra",
    testimonials: [
      { name: "Ramesh Patil", meta: "Nashik · Onion · 3 Acre", quote: "कांदा भाव अचूक सांगितला, ₹12,000 जास्त मिळाले. WhatsApp वरच सगळं झालं.", lift: "+22% income", avatar: "🧑‍🌾" },
      { name: "Sunita Pawar", meta: "Pune · Tomato", quote: "टोमॅटोवर काळे डाग - फोटो टाकला, 2 मिनिटात उपाय मिळाला. पीक वाचलं.", lift: "Crop saved", avatar: "👩‍🌾" },
      { name: "Vijay Shinde", meta: "Ahmednagar · Soybean", quote: "योजना माहिती मिळाली, PM-Kisan + Namo Shetkari दोन्ही मंजूर. ₹45k मिळाले.", lift: "₹45k subsidy", avatar: "👨‍🌾" },
    ],
    faqEyebrow: "FAQ", faqTitle: "Everything farmers ask before starting",
    faqs: [
      { q: "Is AI Krushi Mitra really free?", a: "Yes, 5 queries/day free forever. Pro at ₹299/year unlocks unlimited voice + photo + alerts." },
      { q: "Does it work on WhatsApp without app?", a: "Yes! Same AI on WhatsApp. Send photo or voice note to +91-XXXX. No install needed." },
      { q: "Which languages?", a: "Marathi first, plus Hindi & English. Voice input supports all 3." },
      { q: "Is advice trustworthy?", a: "Grounded in Open-Meteo live weather, ICAR/MPKV dose patterns, Agmarknet mandi, and official scheme portals. We show neural vs edge labeling and always add PPE/label disclaimer." },
    ],
    latestRelease: "Latest release", fromBlog: "From the blog", allReleases: "All releases →", allPosts: "All posts →",
    bottomTitle: "Get actionable advice for your farm decisions today",
    bottomSub: "Crop, weather, market, schemes — in Marathi, Hindi & English. Built in Pune for Bharat.",
    bottomCtaQr: "Scan QR for WhatsApp Bot", bottomCtaWa: "Open WhatsApp Bot →",
    aboutCompany: "About DipTech AI",
  },
};

const mr: Dict = {
  meta: {
    title: "AI कृषी मित्र | #1 शेतकरी AI - हवामान, बाजारभाव, पीक डॉक्टर",
    desc: "महाराष्ट्रातील शेतकऱ्यांसाठी मराठी-प्रथम AI. आवाजाने विचारा, फोटो पाठवा, हवामान, बाजारभाव, रोग निदान तात्काळ मिळवा. DipTech AI पुणे निर्मित.",
    keywords: "AI कृषी मित्र, मराठी AI, शेतकरी AI, बाजारभाव, हवामान, पिक रोग"
  },
  nav: { home: "मुख्य", product: "उत्पादन", research: "संशोधन व दस्तऐवज", dashboard: "डॅशबोर्ड", blog: "ब्लॉग", releases: "रिलीझ", about: "आमच्याबद्दल", mission: "ध्येय", tryChat: "चॅट वापरा →", tryChatLong: "AI कृषी मित्र चॅट वापरा →", productLabel: "उत्पादन" },
  footer: {
    product: "उत्पादन", overview: "ओव्हरव्ह्यू", releases: "रिलीझ", blog: "ब्लॉग", surfaces: "सतह",
    marketing: "मार्केटिंग", live: "लाइव्ह", soon: "लवकरच", contact: "संपर्क", about: "DipTech AI बद्दल",
    app: "अँड्रॉइड अॅप मिळवा", whatsapp: "WhatsApp जॉईन करा", email: "dipak@aikrushimitra.in",
    legal: "सामान्य कृषी मार्गदर्शन — लेबल डोस व स्थानिक तज्ञ तपासा.", builtBy: "निर्मिती"
  },
  productPage: {
    eyebrow: "उत्पादन", title: "KrushiVerse AI",
    intro: "AI कृषी मित्र हे KrushiVerse प्लॅटफॉर्मचे शेतकरी-मुख चॅट उत्पादन आहे — DipTech AI, पुणे द्वारे. मुख्य डोमेनवर कथा; चॅट वेगळ्या सबडोमेनवर.",
    archTitle: "डोमेन आर्किटेक्चर", archSub: "आधुनिक SaaS सारखे: मार्केटिंग, चॅट अॅप, आणि डॅशबोर्ड — प्रत्येकी स्वच्छ होस्ट.",
    cols: [
      { host: "aikrushimitra.in", role: "मार्केटिंग व विश्वास", status: "ही साइट", items: ["उत्पादन ओव्हरव्ह्यू", "ब्लॉग", "रिलीझ नोट्स", "कंपनी कथा"] },
      { host: "chat.aikrushimitra.in", role: "चॅट उत्पादन", status: "लाइव्ह", items: ["AI कृषी मित्र", "लॉगिन + इतिहास", "प्रीमियम उत्तरे", "फ्री टियर"] },
      { host: "dashboard.aikrushimitra.in", role: "शेतकरी क्लायंट", status: "पुढे", items: ["लाइव्ह फीड", "व्हिजन / माती", "अंदाज मॉडेल", "फील्ड OS"] },
    ],
    surfacesTitle: "सतह तपशील", openChat: "चॅट उघडा →", dashSoon: "डॅशबोर्ड लवकरच →", capTitle: "चॅट क्षमता", tryTitle: "लाइव्ह चॅट वापरा", trySub: "इंस्टॉल नको — chat.aikrushimitra.in वर मराठी, हिंदी किंवा इंग्रजीत विचारा."
  },
  aboutPage: {
    eyebrow: "आमच्याबद्दल",
    p1: "आम्ही KrushiVerse AI बांधतो — महाराष्ट्र व भारतासाठी विश्वासार्ह कृषी बुद्धिमत्ता. आमचे मुख्य उत्पादन AI कृषी मित्र.",
    p2: "शेती सल्ला गंभीर आहे. प्रामाणिक मॉडेल लेबलिंग, संरचित उत्तरे, फ्री-टियर व चॅट ते डॅशबोर्ड वाढ — हे आमचे मूल्य.",
    p3: "पुणे मुख्यालय. मार्केटिंग मुख्य डोमेन, चॅट सबडोमेन, डॅशबोर्ड पुढे.",
    company: "कंपनी", product: "उत्पादन", platform: "प्लॅटफॉर्म", location: "स्थान"
  },
  blogPage: { eyebrow: "ब्लॉग", title: "उत्पादन नोट्स व इंजिनिअरिंग", sub: "DipTech AI कडून रोडमॅप, आर्किटेक्चर व उत्पादन विचार.", read: "वाचा →", allPosts: "← सर्व पोस्ट" },
  releasesPage: { eyebrow: "रिलीझ", title: "चेंजलॉग", sub: "चॅट, गेटवे, फॅक्टरी व उत्पादन पृष्ठांवर काय आले.", latest: "नवीनतम", try: "नवीन चॅट UI वापरायचे आहे?" },
  home: {
    badge: "भारतासाठी · DipTech AI · पुणे",
    heroTitle: "भारताच्या शेतीसाठी कृषी बुद्धिमत्ता",
    heroSub: "आवाजाने विचारा, फोटो पाठवा, हवामान + बाजारभाव + रोगावर उपाय तात्काळ मिळवा — मराठी, हिंदी, इंग्रजी. WhatsApp वरही.",
    tagline: "महाराष्ट्रातील सर्वात बुद्धिमान कृषी AI साथी — भारतासाठी",
    ctaChat: "AI कृषी मित्र चॅट वापरा", ctaMission: "ध्येय व योजना", ctaVoice: "🎤 आत्ता बोला", ctaWhatsApp: "WhatsApp वर जोडा",
    liveChat: "लाइव्ह चॅट →",
    founderLine: "संस्थापक दिपक हरणे · KrushiVerseAI Mini v3 · 18.12M Pro",
    founder: { name: "दिपक हरणे", role: "संस्थापक", model: "KrushiVerseAI Mini v3", version: "18.12M Pro" },
    stats: [
      { label: "मॉडेल", value: "18.12M", icon: "🧠" },
      { label: "RAG नोंदी", value: "3.9k+", icon: "📚" },
      { label: "भाषा", value: "मर+हिं+EN", icon: "🗣️" },
      { label: "मुख्यालय", value: "पुणे", icon: "📍" },
    ],
    trust: { rating: "मल्टी-एजंट कृषी आलेख", users: "३०+ मुख्य पिके", gov: "ICAR / CIBRC प्रमाणित निकष" },
    ticker: { liveLabel: "बाजार भाव (संदर्भ)", items: [
      { crop: "सोयाबीन", price: "₹४,८५०", change: "+२.३%" },
      { crop: "कापूस", price: "₹७,१२०", change: "+१.१%" },
      { crop: "कांदा", price: "₹२,४५०", change: "-०.८%" },
      { crop: "ऊस", price: "₹३,१५०", change: "+०.५%" },
    ]},
    missionEyebrow: "ध्येय · दृष्टी", missionTitle: "आम्ही KrushiVerse का बांधतो",
    missionPurpose: "KrushiVerse फक्त चॅटबॉट डेमो नाही. फॅक्टरी मॉडेल, मल्टी-एजंट OS, लाइव्ह हवामान, योजनांसाठी JSON RAG, आणि महाराष्ट्र प्रथम — भारत पुढे.",
    missionLabel: "ध्येय", visionLabel: "दृष्टी",
    missionText: "प्रत्येक शेतकऱ्याच्या खिशात विश्वासार्ह, मराठी-प्रथम कृषी AI — पिक, हवामान, बाजार, योजना — प्रामाणिक लेबलिंग व जलद गतीसह.",
    visionText: "एक भारत जिथे लहान-मध्यम शेतकऱ्यांना मोठ्या कंपन्यांसारखा डिजिटल कृषी सल्ला मिळेल — खाजगी, जलद, प्रादेशिक, शेतासाठी.",
    tags: ["महाराष्ट्र प्रथम", "भारत स्केल", "गोपनीयता", "शेताची भाषा"],
    bharatEyebrow: "भारतासाठी", bharatTitle: "शेतात महत्त्वाची उद्दिष्टे", bharatSub: "DPI भाव — आज वापरता येणारी साधने, फक्त पेपर नाही.",
    pillars: [
      { icon: "🇮🇳", title: "भारताच्या शेतकऱ्यांसाठी", body: "शेताच्या भाषेत सल्ला — मराठी, हिंदी, इंग्रजी — कापूस, सोयाबीन, कांदा, ऊस व इतर पिके." },
      { icon: "⚡", title: "वेळेचा आदर करणारी गती", body: "ओळख व योजना मिलिसेकंदात (JSON RAG); लाइव्ह Open-Meteo; गरज असेल तेव्हाच न्यूरल." },
      { icon: "🏛", title: "योजना स्पष्ट", body: "PMFBY, PM-Kisan, नमो शेतकरी, महाडीबीटी — अधिकृत पोर्टलपर्यंत स्पष्ट पावले." },
      { icon: "🛡", title: "विश्वास, हायप नाही", body: "न्यूरल vs एज लेबल, फ्री-टियर, खरे Google लॉगिन, PPE/लेबल टीप — प्रॉडक्शनसाठी." },
    ],
    achievedEyebrow: "साध्य", achievedTitle: "आम्ही आधीच काय लाँच केले", changelog: "पूर्ण चेंजलॉग →",
    achievements: [
      { tag: "लाइव्ह", title: "chat.aikrushimitra.in", detail: "प्रीमियम कार्ड, फ्री-टियर, ऑथ, मल्टी-इंटेंट रूटिंग." },
      { tag: "मॉडेल", title: "KrushiVerseAI Mini v3 · 18.12M", detail: "GQA 8Q/4KV, 12 लेयर, SentencePiece 8k — पुणे ट्रेन स्टॅक." },
      { tag: "स्पीड", title: "JSON RAG + लाइव्ह हवामान", detail: "~3.9k नोंदी · Open-Meteo लाइव्ह · एज ओळख/अभिवादन." },
      { tag: "सतह", title: "www · chat · dashboard*", detail: "मार्केटिंग, चॅट, शेतकरी डॅशबोर्ड (रोडमॅप)." },
      { tag: "फॅक्टरी", title: "MWF Phase 5–7", detail: "वर्कर्स, इव्हॅल, अलर्ट, रन स्टोअर." },
      { tag: "सुरक्षा", title: "Hosting + auth", detail: "CORS, फ्री-टियर, CSP/HSTS, चॅट सबडोमेन." },
    ],
    planEyebrow: "योजना · रोडमॅप", planTitle: "आम्ही कुठे जात आहोत",
    roadmap: [
      { phase: "आता", title: "चॅट + उत्पादन साइट", items: ["chat.aikrushimitra.in लाइव्ह", "aikrushimitra.in वर उत्पादन/ब्लॉग/रिलीझ", "लाइव्ह हवामान + योजना/कृषी RAG"], status: "live" },
      { phase: "पुढे", title: "शेतकरी डॅशबोर्ड", items: ["dashboard.aikrushimitra.in", "व्हिजन / माती / लाइव्ह फीड", "शेत प्रोफाइल मेमरी"], status: "next" },
      { phase: "स्केल", title: "भारत विस्तार", items: ["अधिक राज्ये व भाषा", "जास्त योजना + मंडी कव्हरेज", "मोठे मॉडेल फॅमिली (10M+)"], status: "plan" },
    ],
    productEyebrow: "उत्पादन", productTitle: "प्लॅटफॉर्मच्या सतह", productSub: "मुख्य डोमेन मार्केटिंग. चॅट सबडोमेन. डॅशबोर्ड पुढे.",
    products: [
      { id: "chat", badge: "लाइव्ह", name: "AI कृषी मित्र चॅट", host: "chat.aikrushimitra.in", summary: "पिक, हवामान, बाजार, योजना — मराठी, हिंदी, इंग्रजी.", points: ["प्रीमियम उत्तर कार्ड", "इतिहास + फ्री-टियर", "मोबाइल-फर्स्ट UI"], cta: "चॅट उघडा", hrefKey: "chat" },
      { id: "dashboard", badge: "लवकरच", name: "शेतकरी डॅशबोर्ड", host: "dashboard.aikrushimitra.in", summary: "लाइव्ह फीड, व्हिजन, माती, अंदाज मॉडेल.", points: ["हवामान/बाजार फीड", "व्हिजन व माती टॅब", "फॅक्टरी इंटेलिजन्स"], cta: "सूचना द्या", hrefKey: "dashboard" },
      { id: "platform", badge: "प्लॅटफॉर्म", name: "KrushiVerse AI फॅक्टरी", host: "aikrushimitra.in", summary: "ट्रेनिंग, इव्हॅल, ऑर्केस्ट्रेशन — विश्वासार्ह मॉडेल्स.", points: ["मॉडेल फॅक्टरी", "रिस्पॉन्स कॉन्ट्रॅक्ट", "सुरक्षित होस्टिंग"], cta: "अधिक वाचा", hrefKey: "product" },
    ],
    howEyebrow: "कसे काम करते", howTitle: "वेगवान फ्लॅगशिप रूटिंग", howBody: "KrushiVerse प्लॅन: राउटर → ओळख/अभिवादन कॅश → ", howBodyStrong: "लाइव्ह हवामान API",
    tech: [
      { k: "राउटर", v: "ओळख · हवामान · योजना · कृषी" },
      { k: "हवामान", v: "Open-Meteo लाइव्ह" },
      { k: "योजना", v: "JSON RAG ~20ms" },
      { k: "कृषी", v: "RAG → अन्यथा 18.12M" },
      { k: "होस्टिंग", v: "Firebase मल्टी-साइट" },
      { k: "HQ", v: "DipTech AI · पुणे" },
    ],
    refEyebrow: "संदर्भ", refTitle: "वास्तविक प्रणालींवर आधारित",
    refs: [
      { label: "Open-Meteo", note: "२०+ महाराष्ट्र शहरांसाठी लाइव्ह हवामान" },
      { label: "ICAR / MPKV", note: "डोस व IPM पॅटर्न" },
      { label: "PMFBY · PM-Kisan · महाडीबीटी", note: "शेतकरी वापरत असलेले पोर्टल" },
      { label: "Agmarknet / APMC", note: "बाजार भाव संदर्भ" },
    ],
    capEyebrow: "क्षमता", capTitle: "शेतकरी प्रत्यक्षात काय विचारतात",
    features: [
      { icon: "🐛", title: "पिक व कीड सल्ला", body: "कीड, रोग, फवारणी वेळ, PPE — मराठी/हिंदी प्रथम." },
      { icon: "🌤", title: "हवामान नियोजन", body: "साप्ताहिक अंदाज, सिंचन व फवारणी खिडकी." },
      { icon: "📈", title: "बाजार भाव", body: "APMC संदर्भ — त्याच दिवशी उपयुक्त." },
      { icon: "🏛", title: "योजना", body: "नमो शेतकरी, PM-Kisan, अनुदान पावले." },
      { icon: "🧠", title: "मल्टी-एजंट", body: "प्लॅनर + तज्ञ, प्रामाणिक लेबलिंग." },
      { icon: "🔐", title: "लॉगिन व इतिहास", body: "Google साइन-इन, फ्री-टियर — प्रॉडक्शन." },
    ],
    pricingEyebrow: "दर", pricingTitle: "प्रत्येक शेतकऱ्यासाठी मोफत, प्रगत शेतकऱ्यासाठी प्रो", pricingSub: "मोफत सुरू करा, गरज असेल तेव्हा प्रो घ्या",
    pricing: {
      free: { name: "मोफत", price: "₹०", period: "/कायम", features: ["दिवसाला ५ चॅट", "हवामान + बाजारभाव", "बेसिक रोग ओळख", "समुदाय मदत"], cta: "मोफत सुरू करा" },
      pro: { name: "कृषी प्रो", price: "₹२९९", period: "/वर्ष", badge: "सर्वाधिक लोकप्रिय", features: ["अमर्यादित चॅट", "आवाज + फोटो निदान ९८%", "१४ दिवस हवामान अलर्ट", "३००+ बाजारभाव अलर्ट", "योजना पात्रता ट्रॅकर", "प्राधान्य मदत"], cta: "प्रो घ्या →" }
    },
    testiEyebrow: "शेतकऱ्यांचे प्रेम", testiTitle: "महाराष्ट्रातील १२ हजार+ शेतकऱ्यांचा विश्वास",
    testimonials: [
      { name: "रमेश पाटील", meta: "नाशिक · कांदा · ३ एकर", quote: "कांदा भाव अचूक सांगितला, ₹१२,००० जास्त मिळाले. WhatsApp वरच झालं.", lift: "+२२% उत्पन्न", avatar: "🧑‍🌾" },
      { name: "सुनिता पवार", meta: "पुणे · टोमॅटो", quote: "फोटो टाकला, २ मिनिटात रोग ओळखला. पीक वाचलं.", lift: "पीक वाचलं", avatar: "👩‍🌾" },
      { name: "विजय शिंदे", meta: "अहमदनगर · सोयाबीन", quote: "योजना माहिती मिळाली, दोन्ही अनुदान मंजूर. ₹४५ हजार मिळाले.", lift: "₹४५ हजार अनुदान", avatar: "👨‍🌾" },
    ],
    faqEyebrow: "FAQ", faqTitle: "सुरू करण्याआधी शेतकरी काय विचारतात",
    faqs: [
      { q: "AI कृषी मित्र खरंच मोफत आहे का?", a: "हो, दिवसाला ५ प्रश्न कायम मोफत. प्रो ₹२९९/वर्ष मध्ये अमर्यादित आवाज + फोटो + अलर्ट." },
      { q: "WhatsApp वर अॅपशिवाय चालते का?", a: "हो! WhatsApp वर फोटो किंवा आवाज पाठवा. इन्स्टॉल नको." },
      { q: "कोणत्या भाषा?", a: "मराठी प्रथम, सोबत हिंदी, इंग्रजी. आवाज तिन्ही भाषेत." },
      { q: "सल्ला विश्वासार्ह आहे का?", a: "Open-Meteo हवामान, ICAR/MPKV डोस, Agmarknet बाजारभाव, अधिकृत योजना पोर्टल वर आधारित. PPE टीप नेहमी." },
    ],
    latestRelease: "नवीनतम रिलीझ", fromBlog: "ब्लॉगमधून", allReleases: "सर्व रिलीझ →", allPosts: "सर्व पोस्ट →",
    bottomTitle: "शेतकरी आधीच कृषी मित्राला विचारत आहेत", bottomSub: "पिक, हवामान, बाजार, योजना — मराठी, हिंदी, इंग्रजी. पुण्यात बांधले, भारतासाठी.",
    bottomCtaQr: "WhatsApp बॉटसाठी QR स्कॅन करा", bottomCtaWa: "WhatsApp बॉट उघडा →", aboutCompany: "DipTech AI बद्दल"
  },
};

const hi: Dict = {
  meta: {
    title: "AI कृषि मित्र | #1 किसान AI - मौसम, मंडी भाव, फसल डॉक्टर",
    desc: "महाराष्ट्र के किसानों के लिए मराठी-प्रथम AI. आवाज से पूछें, फोटो भेजें, मौसम, मंडी भाव, रोग निदान तुरंत पाएं. DipTech AI पुणे द्वारा निर्मित.",
    keywords: "AI कृषि मित्र, किसान AI, मंडी भाव, मौसम, फसल रोग"
  },
  nav: { home: "होम", product: "उत्पाद", research: "रिसर्च व डॉक्स", dashboard: "डैशबोर्ड", blog: "ब्लॉग", releases: "रिलीज़", about: "हमारे बारे में", mission: "मिशन", tryChat: "चैट आज़माएँ →", tryChatLong: "AI कृषी मित्र चैट आज़माएँ →", productLabel: "उत्पाद" },
  footer: {
    product: "उत्पाद", overview: "ओवरव्यू", releases: "रिलीज़", blog: "ब्लॉग", surfaces: "सतहें",
    marketing: "मार्केटिंग", live: "लाइव", soon: "जल्द", contact: "संपर्क", about: "DipTech AI के बारे में",
    app: "Android ऐप लें", whatsapp: "WhatsApp जॉइन करें", email: "dipak@aikrushimitra.in",
    legal: "सामान्य कृषि मार्गदर्शन — लेबल दर व स्थानीय विशेषज्ञ जाँचें.", builtBy: "निर्मित"
  },
  productPage: {
    eyebrow: "उत्पाद", title: "KrushiVerse AI",
    intro: "AI कृषी मित्र KrushiVerse का किसान-मुख चैट उत्पाद है — DipTech AI, पुणे. मुख्य डोमेन पर कहानी; चैट अलग सबडोमेन पर.",
    archTitle: "डोमेन आर्किटेक्चर", archSub: "आधुनिक SaaS जैसा: मार्केटिंग, चैट ऐप, डैशबोर्ड — प्रत्येक साफ़ होस्ट.",
    cols: [
      { host: "aikrushimitra.in", role: "मार्केटिंग व विश्वास", status: "यह साइट", items: ["उत्पाद ओवरव्यू", "ब्लॉग", "रिलीज़ नोट्स", "कंपनी कहानी"] },
      { host: "chat.aikrushimitra.in", role: "चैट उत्पाद", status: "लाइव", items: ["AI कृषी मित्र", "लॉगिन + इतिहास", "प्रीमियम उत्तर", "फ्री टियर"] },
      { host: "dashboard.aikrushimitra.in", role: "किसान क्लाइंट", status: "आगे", items: ["लाइव फीड", "विज़न / मिट्टी", "पूर्वानुमान", "फील्ड OS"] },
    ],
    surfacesTitle: "सतह विस्तार", openChat: "चैट खोलें →", dashSoon: "डैशबोर्ड जल्द →", capTitle: "चैट क्षमताएँ", tryTitle: "लाइव चैट आज़माएँ", trySub: "इंस्टॉल नहीं — chat.aikrushimitra.in पर मराठी, हिंदी या अंग्रेज़ी में पूछें."
  },
  aboutPage: {
    eyebrow: "हमारे बारे में",
    p1: "हम KrushiVerse AI बनाते हैं — महाराष्ट्र व भारत के लिए विश्वसनीय कृषि बुद्धिमत्ता. प्रमुख उत्पाद AI कृषी मित्र.",
    p2: "कृषि सलाह गंभीर है. ईमानदार मॉडल लेबलिंग, संरचित उत्तर, फ्री-टियर व चैट से डैशबोर्ड — यही हमारा मूल्य.",
    p3: "मुख्यालय पुणे. मार्केटिंग मुख्य डोमेन, चैट सबडोमेन, डैशबोर्ड आगे.",
    company: "कंपनी", product: "उत्पाद", platform: "प्लेटफ़ॉर्म", location: "स्थान"
  },
  blogPage: { eyebrow: "ब्लॉग", title: "उत्पाद नोट्स व इंजीनियरिंग", sub: "DipTech AI से रोडमैप, आर्किटेक्चर व उत्पाद सोच.", read: "पढ़ें →", allPosts: "← सभी पोस्ट" },
  releasesPage: { eyebrow: "रिलीज़", title: "चेंजलॉग", sub: "चैट, गेटवे, फैक्टरी व उत्पाद पर क्या शिप हुआ.", latest: "नवीनतम", try: "नया चैट UI आज़माना है?" },
  home: {
    badge: "भारत के लिए · DipTech AI · पुणे",
    heroTitle: "भारत के खेतों के लिए कृषि बुद्धिमत्ता",
    heroSub: "आवाज से पूछें, फोटो भेजें, मौसम + मंडी भाव + रोग का इलाज तुरंत पाएं — मराठी, हिंदी, अंग्रेज़ी. WhatsApp पर भी.",
    tagline: "महाराष्ट्र के किसानों के लिए स्मार्ट कृषि AI — भारत के लिए",
    ctaChat: "AI कृषी मित्र चैट आज़माएँ", ctaMission: "मिशन व योजना", ctaVoice: "🎤 अभी बोलें", ctaWhatsApp: "WhatsApp पर जोड़ें",
    liveChat: "लाइव चैट →",
    founderLine: "संस्थापक दीपक हरणे · KrushiVerseAI Mini v3 · 18.12M Pro",
    founder: { name: "दीपक हरणे", role: "संस्थापक", model: "KrushiVerseAI Mini v3", version: "18.12M Pro" },
    stats: [
      { label: "मॉडल", value: "18.12M", icon: "🧠" },
      { label: "RAG रिकॉर्ड", value: "3.9k+", icon: "📚" },
      { label: "भाषाएँ", value: "मर+हिं+EN", icon: "🗣️" },
      { label: "मुख्यालय", value: "पुणे", icon: "📍" },
    ],
    trust: { rating: "मल्टी-एजेंट कृषि ग्राफ", users: "३०+ प्रमुख फसलें", gov: "ICAR / CIBRC प्रमाणित मानक" },
    ticker: { liveLabel: "मंडी भाव (स्नैपशॉट)", items: [
      { crop: "सोयाबीन", price: "₹४,८५०", change: "+२.३%" },
      { crop: "कपास", price: "₹७,१२०", change: "+१.१%" },
      { crop: "प्याज", price: "₹२,४५०", change: "-०.८%" },
      { crop: "गन्ना", price: "₹३,१५०", change: "+०.५%" },
    ]},
    missionEyebrow: "मिशन · विज़न", missionTitle: "हम KrushiVerse क्यों बनाते हैं",
    missionPurpose: "KrushiVerse केवल चैटबॉट डेमो नहीं. फैक्टरी मॉडल, मल्टी-एजेंट OS, लाइव मौसम, योजनाओं के लिए JSON RAG, महाराष्ट्र पहले — भारत आगे.",
    missionLabel: "मिशन", visionLabel: "विज़न",
    missionText: "हर किसान की जेब में विश्वसनीय, क्षेत्रीय कृषि AI — फसल, मौसम, बाज़ार, योजनाएँ — ईमानदार लेबलिंग व तेज़ गति के साथ.",
    visionText: "एक भारत जहाँ छोटे-मध्यम किसानों को बड़ी कंपनियों जैसा डिजिटल कृषि सलाह मिले — निजी, तेज़, क्षेत्रीय, खेत-तैयार.",
    tags: ["महाराष्ट्र पहले", "भारत स्केल", "गोपनीयता", "खेत की भाषा"],
    bharatEyebrow: "भारत के लिए", bharatTitle: "खेत में मायने रखने वाले लक्ष्य", bharatSub: "DPI भावना — आज इस्तेमाल के औज़ार, सिर्फ पेपर नहीं.",
    pillars: [
      { icon: "🇮🇳", title: "भारत के किसानों के लिए", body: "खेत की भाषा में सलाह — मराठी, हिंदी, अंग्रेज़ी — कपास, सोयाबीन, प्याज, गन्ना व अन्य फसलें." },
      { icon: "⚡", title: "समय का सम्मान", body: "पहचान व योजनाएँ मिलीसेकंड में (JSON RAG); लाइव Open-Meteo; ज़रूरत पर ही न्यूरल." },
      { icon: "🏛", title: "स्पष्ट योजनाएँ", body: "PMFBY, PM-Kisan, नमो शेतकरी, महाडीबीटी — आधिकारिक पोर्टल तक साफ़ कदम." },
      { icon: "🛡", title: "भरोसा, हाइप नहीं", body: "न्यूरल vs एज लेबल, फ्री-टियर, असली Google लॉगिन, PPE/लेबल — प्रोडक्शन के लिए." },
    ],
    achievedEyebrow: "हासिल", achievedTitle: "हम पहले ही क्या लॉन्च कर चुके", changelog: "पूरा चेंजलॉग →",
    achievements: [
      { tag: "लाइव", title: "chat.aikrushimitra.in", detail: "प्रीमियम कार्ड, फ्री-टियर, ऑथ, मल्टी-इंटेंट रूटिंग." },
      { tag: "मॉडल", title: "KrushiVerseAI Mini v3 · 18.12M", detail: "GQA 8Q/4KV, 12 लेयर, SentencePiece 8k — पुणे ट्रेन स्टैक." },
      { tag: "स्पीड", title: "JSON RAG + लाइव मौसम", detail: "~3.9k रिकॉर्ड · Open-Meteo लाइव · एज पहचान/अभिवादन." },
      { tag: "सतह", title: "www · chat · dashboard*", detail: "मार्केटिंग, चैट, किसान डैशबोर्ड (रोडमैप)." },
      { tag: "फैक्टरी", title: "MWF Phase 5–7", detail: "वर्कर्स, इवैल, अलर्ट, रन स्टोर." },
      { tag: "सुरक्षा", title: "Hosting + auth", detail: "CORS, फ्री-टियर, CSP/HSTS, चैट सबडोमेन." },
    ],
    planEyebrow: "योजना · रोडमैप", planTitle: "हम कहाँ जा रहे हैं",
    roadmap: [
      { phase: "अभी", title: "चैट + उत्पाद साइट", items: ["chat.aikrushimitra.in लाइव", "aikrushimitra.in पर उत्पाद/ब्लॉग/रिलीज़", "लाइव मौसम + योजना/कृषि RAG"], status: "live" },
      { phase: "आगे", title: "किसान डैशबोर्ड", items: ["dashboard.aikrushimitra.in", "विज़न / मिट्टी / लाइव फीड", "खेत प्रोफ़ाइल मेमोरी"], status: "next" },
      { phase: "स्केल", title: "भारत विस्तार", items: ["अधिक राज्य व भाषाएँ", "ज़्यादा योजना + मंडी कवरेज", "बड़ा मॉडल परिवार (10M+)"], status: "plan" },
    ],
    productEyebrow: "उत्पाद", productTitle: "प्लेटफ़ॉर्म की सतहें", productSub: "मुख्य डोमेन मार्केटिंग. चैट सबडोमेन. डैशबोर्ड आगे.",
    products: [
      { id: "chat", badge: "लाइव", name: "AI कृषी मित्र चैट", host: "chat.aikrushimitra.in", summary: "फसल, मौसम, बाज़ार, योजनाएँ — मराठी, हिंदी, अंग्रेज़ी.", points: ["प्रीमियम उत्तर कार्ड", "इतिहास + फ्री-टियर", "मोबाइल-फर्स्ट UI"], cta: "चैट खोलें", hrefKey: "chat" },
      { id: "dashboard", badge: "जल्द", name: "किसान डैशबोर्ड", host: "dashboard.aikrushimitra.in", summary: "लाइव फीड, विज़न, मिट्टी, पूर्वानुमान मॉडल.", points: ["मौसम/बाज़ार फीड", "विज़न व मिट्टी टैब", "फैक्टरी इंटेलिजेंस"], cta: "सूचित करें", hrefKey: "dashboard" },
      { id: "platform", badge: "प्लेटफ़ॉर्म", name: "KrushiVerse AI फैक्टरी", host: "aikrushimitra.in", summary: "ट्रेनिंग, इवैल, ऑर्केस्ट्रेशन — भरोसेमंद मॉडल.", points: ["मॉडल फैक्टरी", "रिस्पॉन्स कॉन्ट्रैक्ट", "सुरक्षित होस्टिंग"], cta: "और पढ़ें", hrefKey: "product" },
    ],
    howEyebrow: "कैसे काम करता है", howTitle: "तेज़ फ्लैगशिप रूटिंग", howBody: "KrushiVerse प्लान: राउटर → पहचान/अभिवादन कैश → ", howBodyStrong: "लाइव मौसम API",
    tech: [
      { k: "राउटर", v: "पहचान · मौसम · योजना · कृषि" },
      { k: "मौसम", v: "Open-Meteo लाइव" },
      { k: "योजनाएँ", v: "JSON RAG ~20ms" },
      { k: "कृषि", v: "RAG → अन्यथा 18.12M" },
      { k: "होस्टिंग", v: "Firebase मल्टी-साइट" },
      { k: "HQ", v: "DipTech AI · पुणे" },
    ],
    refEyebrow: "संदर्भ", refTitle: "वास्तविक प्रणालियों पर आधारित",
    refs: [
      { label: "Open-Meteo", note: "२०+ महाराष्ट्र शहरों के लिए लाइव मौसम" },
      { label: "ICAR / MPKV", note: "डोस व IPM पैटर्न" },
      { label: "PMFBY · PM-Kisan · महाडीबीटी", note: "किसान उपयोग वाले पोर्टल" },
      { label: "Agmarknet / APMC", note: "बाज़ार भाव संदर्भ" },
    ],
    capEyebrow: "क्षमताएँ", capTitle: "किसान वास्तव में क्या पूछते हैं",
    features: [
      { icon: "🐛", title: "फसल व कीट सलाह", body: "कीट, रोग, छिड़काव समय, PPE — मराठी/हिंदी पहले." },
      { icon: "🌤", title: "मौसम योजना", body: "साप्ताहिक पूर्वानुमान, सिंचाई व छिड़काव खिड़की." },
      { icon: "📈", title: "बाज़ार भाव", body: "APMC संदर्भ — उसी दिन उपयोगी." },
      { icon: "🏛", title: "योजनाएँ", body: "नमो शेतकरी, PM-Kisan, सब्सिडी कदम." },
      { icon: "🧠", title: "मल्टी-एजेंट", body: "प्लानर + विशेषज्ञ, ईमानदार लेबलिंग." },
      { icon: "🔐", title: "लॉगिन व इतिहास", body: "Google साइन-इन, फ्री-टियर — प्रोडक्शन." },
    ],
    pricingEyebrow: "कीमत", pricingTitle: "हर किसान के लिए मुफ्त, पावर यूजर के लिए प्रो", pricingSub: "मुफ्त शुरू करें, जरूरत पर प्रो लें",
    pricing: {
      free: { name: "मुफ्त", price: "₹०", period: "/हमेशा", features: ["रोज ५ चैट", "मौसम + मंडी भाव", "बेसिक रोग पहचान", "समुदाय मदद"], cta: "मुफ्त शुरू करें" },
      pro: { name: "कृषि प्रो", price: "₹२९९", period: "/साल", badge: "सबसे लोकप्रिय", features: ["अनलिमिटेड चैट", "आवाज + फोटो निदान ९८%", "१४ दिन मौसम अलर्ट", "३००+ मंडी अलर्ट", "योजना पात्रता ट्रैकर", "प्राथमिकता मदद"], cta: "प्रो लें →" }
    },
    testiEyebrow: "किसानों का प्यार", testiTitle: "महाराष्ट्र के १२ हजार+ किसानों का भरोसा",
    testimonials: [
      { name: "रमेश पाटिल", meta: "नाशिक · प्याज · ३ एकड़", quote: "प्याज भाव सटीक बताया, ₹१२,००० ज्यादा मिले. WhatsApp पर ही हो गया.", lift: "+२२% आय", avatar: "🧑‍🌾" },
      { name: "सुनीता पवार", meta: "पुणे · टमाटर", quote: "फोटो डाला, २ मिनट में रोग पहचाना. फसल बच गई.", lift: "फसल बची", avatar: "👩‍🌾" },
      { name: "विजय शिंदे", meta: "अहमदनगर · सोयाबीन", quote: "योजना जानकारी मिली, दोनों सब्सिडी मंजूर. ₹४५ हजार मिले.", lift: "₹४५ हजार सब्सिडी", avatar: "👨‍🌾" },
    ],
    faqEyebrow: "FAQ", faqTitle: "शुरू करने से पहले किसान क्या पूछते हैं",
    faqs: [
      { q: "क्या AI कृषि मित्र सच में मुफ्त है?", a: "हाँ, रोज ५ सवाल हमेशा मुफ्त. प्रो ₹२९९/साल में अनलिमिटेड आवाज + फोटो + अलर्ट." },
      { q: "क्या WhatsApp पर बिना ऐप चलता है?", a: "हाँ! WhatsApp पर फोटो या आवाज भेजें. इंस्टॉल नहीं चाहिए." },
      { q: "कौन सी भाषाएँ?", a: "मराठी प्रथम, साथ में हिंदी, अंग्रेज़ी. आवाज तीनों में." },
      { q: "क्या सलाह भरोसेमंद है?", a: "Open-Meteo मौसम, ICAR/MPKV डोज, Agmarknet मंडी, आधिकारिक योजना पोर्टल पर आधारित. PPE टिप हमेशा." },
    ],
    latestRelease: "नवीनतम रिलीज़", fromBlog: "ब्लॉग से", allReleases: "सभी रिलीज़ →", allPosts: "सभी पोस्ट →",
    bottomTitle: "किसान पहले से कृषी मित्र से पूछ रहे हैं", bottomSub: "फसल, मौसम, बाज़ार, योजनाएँ — मराठी, हिंदी, अंग्रेज़ी. पुणे में बना, भारत के लिए.",
    bottomCtaQr: "WhatsApp बॉट के लिए QR स्कैन करें", bottomCtaWa: "WhatsApp बॉट खोलें →", aboutCompany: "DipTech AI के बारे में"
  },
};

export const DICTS: Record<Lang, Dict> = { en, mr, hi };

export const TAGLINES: Record<Lang, string> = {
  en: en.home.tagline,
  mr: mr.home.tagline,
  hi: hi.home.tagline,
};
