export type PageId = "home" | "product" | "research" | "blog" | "releases" | "about";

export const NAV = [
  { id: "home" as const, label: "Home", path: "/" },
  { id: "product" as const, label: "Product", path: "/product" },
  { id: "research" as const, label: "Research & Docs", path: "/research" },
  { id: "blog" as const, label: "Blog", path: "/blog" },
  { id: "releases" as const, label: "Releases", path: "/releases" },
  { id: "about" as const, label: "About", path: "/about" },
];

export const FEATURES = [
  {
    icon: "🐛",
    title: "Crop & pest advisory",
    body: "Marathi-first guidance on pests, disease, spray timing, and PPE — grounded for Maharashtra crops.",
  },
  {
    icon: "🌤",
    title: "Weather-aware planning",
    body: "Weekly outlook and rain-sensitive advice so farmers plan irrigation and spray windows better.",
  },
  {
    icon: "📈",
    title: "Market price context",
    body: "APMC-oriented market questions with clear, practical answers farmers can act on the same day.",
  },
  {
    icon: "🏛",
    title: "Schemes & eligibility",
    body: "Step-by-step help for schemes like नमो शेतकरी, PM-Kisan, and subsidy paths — less paperwork guesswork.",
  },
  {
    icon: "🧠",
    title: "Multi-agent stack",
    body: "Planner + specialist agents (crop, weather, market, schemes) with honest neural vs edge labeling.",
  },
  {
    icon: "🔐",
    title: "Real auth & history",
    body: "Google sign-in, session history, and free-tier guards — production-minded, not a demo toy.",
  },
];

export const PRODUCTS = [
  {
    id: "chat",
    badge: "Live",
    name: "AI Krushi Mitra Chat",
    host: "chat.aikrushimitra.in",
    summary:
      "Conversational agri assistant for farmers and extension workers — crop, weather, market, and scheme Q&A in Marathi & English.",
    points: [
      "Premium answer cards with follow-up suggestions",
      "Multi-turn history with free-tier fairness",
      "Mobile-first ChatGPT-class shell",
    ],
    cta: "Open Chat",
    hrefKey: "chat" as const,
  },
  {
    id: "dashboard",
    badge: "Coming soon",
    name: "Farmer Dashboard",
    host: "dashboard.aikrushimitra.in",
    summary:
      "Field OS for live feeds, vision, soil, predictive models, and multi-agent farm workflows.",
    points: [
      "Live weather / market / satellite style feeds",
      "Vision & soil tabs for field decisions",
      "KrushiVerse factory-linked intelligence",
    ],
    cta: "Notify me",
    hrefKey: "dashboard" as const,
  },
  {
    id: "platform",
    badge: "Platform",
    name: "KrushiVerse AI Factory",
    host: "aikrushimitra.in",
    summary:
      "Training, evaluation, and orchestration backbone powering trustworthy agri models and product surfaces.",
    points: [
      "Model factory & observability",
      "Response contracts for premium UI",
      "Secure gateway + Firebase Hosting path",
    ],
    cta: "Read product",
    hrefKey: "product" as const,
  },
];

export const BLOG_POSTS = [
  {
    slug: "introducing-ai-krushi-mitra",
    date: "2026-07-15",
    tag: "Product",
    title: "Introducing AI Krushi Mitra",
    excerpt:
      "Why Maharashtra needs a Marathi-first agri AI companion — and how DipTech AI is building it as a real product stack, not a chatbot toy.",
    body: `AI Krushi Mitra is the farmer-facing chat product of the KrushiVerse platform.

We designed it for real field questions: cotton bollworm spray dose, weekly rain outlook, APMC rates, and scheme application steps — in language farmers actually use.

**What makes it different**
- Honest labeling of neural vs fast-path answers
- Premium structured answer cards (title, sections, references)
- Free-tier fairness and Google authentication
- A path from chat → full farmer dashboard later

Try the live product on chat.aikrushimitra.in.`,
  },
  {
    slug: "multi-agent-agri-stack",
    date: "2026-07-22",
    tag: "Engineering",
    title: "Inside the multi-agent agri stack",
    excerpt:
      "Planner, crop, weather, market, and scheme specialists — how KrushiVerse routes a farmer question to the right expertise.",
    body: `A single LLM prompt is not enough for trustworthy farm advice.

KrushiVerse uses a planner that classifies intent, then specialist agents contribute structured context. The gateway returns a response contract the chat UI can render as premium cards.

**Principles**
1. Prefer verified / structured data when available
2. Never pretend an edge path is a full neural answer
3. Keep mobile UI calm: recommendations only under the latest answer

This architecture is what lets the product feel both fast and serious.`,
  },
  {
    slug: "product-surfaces-roadmap",
    date: "2026-08-01",
    tag: "Roadmap",
    title: "Product surfaces: www · chat · dashboard",
    excerpt:
      "How we split the brand like top-tier companies: marketing on the apex domain, chat on its own subdomain, dashboard next.",
    body: `Top product companies separate marketing from the product app.

**Our map**
- **aikrushimitra.in** — product story, blog, releases, trust
- **chat.aikrushimitra.in** — AI Krushi Mitra chat (live)
- **dashboard.aikrushimitra.in** — farmer client (next)

This keeps the chat experience focused while the main site builds credibility with releases, blog, and deep product detail.`,
  },
];

export const RELEASES = [
  {
    version: "3.4.0",
    date: "2026-12-17",
    title: "Autonomous Worker Flywheel, Working Memory & Grounded kv-agri-18m@3.4.0",
    highlights: [
      "Persistent SQLite Working Memory & Vision-Memory cross-turn crop fusion",
      "Vectorized MiniLMPro KV decode (~1.48s avg latency) + 93.3% bulk30 / 86.1% GAP-72",
      "1,060 grounded ICAR/SAU KB docs with 2.2M Bi-Encoder (87.46% R@1) + CrossReranker (77.38%)",
      "Phase 3-4 self-learning stack: LoRA adapters, v4 MoE config, Gap Enricher, ORPO, SSE /stream & Voice Bridge",
    ],
  },
  {
    version: "3.3.0",
    date: "2026-12-17",
    title: "Cross-lingual Flash capability & deterministic agri tools",
    highlights: [
      "Fixed MR/HI/EN script & language routing for multilingual farmer queries",
      "Expanded deterministic acre/dosage calculators and spray concentration tools",
      "Enriched Hindi Wheat Rust, Onion Zinc, Mustard Sulfur, Seed Treatment & PHI guidance",
    ],
  },
  {
    version: "3.2.0",
    date: "2026-12-17",
    title: "RTX 2050 4GB SOTA retriever + single-evidence faithfulness",
    highlights: [
      "Clean gold_v3 + sft_v34 corpus training with pointer-continuation decoding",
      "Single-evidence faithfulness check with automatic verification retry",
      "FP16 (36.07MB), INT8 (25.65MB), and INT4 (12.92MB) quantized model bundles",
    ],
  },
  {
    version: "3.1.0",
    date: "2026-12-16",
    title: "Verified tokenizer lineage & 10/10 safety gate",
    highlights: [
      "Rebuilt 8,192-vocab SentencePiece unigram tokenizer aligned end-to-end with SFT",
      "Zero-leak holdout split enforcement and 10/10 adversarial safety probe certification",
    ],
  },
  {
    version: "3.0.0",
    date: "2026-08-01",
    title: "Product site + chat subdomain architecture",
    highlights: [
      "Main domain becomes product overview, blog, and releases",
      "Chat product moves toward chat.aikrushimitra.in",
      "Premium chat UI: follow-ups under latest answer only",
      "Rotating composer placeholders (MR/EN) and mobile polish",
    ],
  },
  {
    version: "2.1.0",
    date: "2026-07-28",
    title: "Chat P3 — free tier, farmer proxy, Vite shell",
    highlights: [
      "Firestore free-tier accounting",
      "Farmer multi-agent proxy path",
      "Grok-style Vite/React chat UI",
      "Settings, user menu, session context menus",
    ],
  },
  {
    version: "2.0.0",
    date: "2026-07-20",
    title: "Chat P0–P2 production honesty",
    highlights: [
      "Real Firebase auth (no fake Google login)",
      "Secret boot guards and rate limits",
      "Multi-turn history → infer",
      "Market price + scheme routing improvements",
    ],
  },
  {
    version: "1.5.0",
    date: "2026-07-10",
    title: "KrushiVerse factory observability",
    highlights: [
      "Phase 7 Wave E alerts & run store hooks",
      "Premium response contract for UI cards",
      "Gateway CORS and security headers hardening",
    ],
  },
];

export const STATS = [
  { label: "Model", value: "kv-agri-18m@3.4.0" },
  { label: "KB & RAG", value: "1,060+ verified" },
  { label: "Languages", value: "MR+HI+EN" },
  { label: "HQ", value: "Pune" },
];

/** Mission · Vision · Bharat purpose */
export const MISSION = {
  mission:
    "Put trustworthy, Marathi-first agri intelligence in every farmer’s pocket — crop, weather, market, and schemes — with honest AI labeling and production-grade speed.",
  vision:
    "A Bharat where small and medium farmers get the same quality of digital agri advice as large agribusiness — private, fast, regional, and field-ready.",
  purpose:
    "KrushiVerse is not a chatbot demo. It is a full stack: factory models, multi-agent farmer OS, live weather, JSON RAG for schemes, and a live chat product for Maharashtra first, India next.",
};

export const BHARAT_PILLARS = [
  {
    icon: "🇮🇳",
    title: "For Bharat’s farmers",
    body: "Advice in language of the field — Marathi + English — for cotton, soybean, onion, sugarcane, and more crops that feed the nation.",
  },
  {
    icon: "⚡",
    title: "Speed that respects time",
    body: "Identity & schemes in milliseconds via JSON RAG; live Open-Meteo weather; neural path only when agri depth is needed — avg path aiming ~80ms vs multi-second toys.",
  },
  {
    icon: "🏛",
    title: "Schemes without middlemen confusion",
    body: "PMFBY, PM-Kisan, नमो शेतकरी, MahaDBT — step clarity so eligible farmers reach official portals with confidence.",
  },
  {
    icon: "🛡",
    title: "Trust over hype",
    body: "Neural vs edge labeling, free-tier fairness, real Google auth, PPE/label disclaimers — built for production, not pitch decks.",
  },
];

export const ACHIEVEMENTS = [
  {
    tag: "Live product",
    title: "chat.aikrushimitra.in",
    detail: "Production chat with premium cards, free-tier, auth, and multi-intent routing.",
  },
  {
    tag: "Model",
    title: "KrushiVerseAI Mini v3 · 18.12M",
    detail: "GQA 8Q/4KV, 12 layers, SentencePiece 8k, FlashAttention2 path — Pune-trained stack.",
  },
  {
    tag: "Speed stack",
    title: "Flagship JSON RAG + live weather",
    detail: "~3.9k scheme/agri records · Open-Meteo live (no fake weather) · edge identity/greeting.",
  },
  {
    tag: "Surfaces",
    title: "www · chat · dashboard*",
    detail: "Top-tier multi-domain layout: marketing, chat app, farmer dashboard (roadmap).",
  },
  {
    tag: "Factory",
    title: "MWF observability Phases 5–7",
    detail: "Workers, eval, alerts, run store — the backbone behind product answers.",
  },
  {
    tag: "Security",
    title: "Hosting + auth hardening",
    detail: "CORS allowlists, free-tier guards, Hosting CSP/HSTS, authorized domains for chat subdomain.",
  },
];

export const ROADMAP = [
  {
    phase: "Now",
    title: "Chat product + product site",
    items: [
      "Live chat on chat.aikrushimitra.in",
      "Product / blog / releases on aikrushimitra.in",
      "Live weather + scheme/agri RAG routes",
    ],
    status: "live" as const,
  },
  {
    phase: "Next",
    title: "Farmer dashboard",
    items: [
      "dashboard.aikrushimitra.in field OS",
      "Vision / soil / live feeds UI",
      "Deeper farm memory profiles",
    ],
    status: "next" as const,
  },
  {
    phase: "Scale",
    title: "Bharat expansion",
    items: [
      "More states & languages beyond MH",
      "Richer scheme + mandi coverage",
      "Larger model family (10M+ roadmap)",
    ],
    status: "plan" as const,
  },
];

export const TECH_STACK_HOME = [
  { k: "Router", v: "Identity · weather · scheme · agri" },
  { k: "Weather", v: "Open-Meteo live API" },
  { k: "Schemes", v: "JSON RAG ~20ms" },
  { k: "Agri", v: "RAG hit → else 18.12M neural" },
  { k: "Hosting", v: "Firebase multi-site" },
  { k: "HQ", v: "DipTech AI · Pune" },
];

export const REFERENCES = [
  {
    label: "Open-Meteo",
    note: "Live weekly weather for 20+ MH cities",
  },
  {
    label: "ICAR / MPKV style advisories",
    note: "Crop dose & IPM grounding patterns",
  },
  {
    label: "PMFBY · PM-Kisan · MahaDBT",
    note: "Scheme portals farmers already use",
  },
  {
    label: "Agmarknet / APMC",
    note: "Market price awareness (guidance + live path)",
  },
];

export const MANDI_TICKER_ITEMS = [
  { crop: { mr: "सोयाबीन", hi: "सोयाबीन", en: "Soybean" }, location: { mr: "लातूर", hi: "लातूर", en: "Latur" }, price: "₹4,850", change: "+2.3%", trend: "up" },
  { crop: { mr: "कापूस", hi: "कपास", en: "Cotton" }, location: { mr: "जळगाव", hi: "जलगांव", en: "Jalgaon" }, price: "₹7,120", change: "+1.1%", trend: "up" },
  { crop: { mr: "कांदा", hi: "प्याज", en: "Onion" }, location: { mr: "लासलगाव", hi: "लासलगांव", en: "Lasalgaon" }, price: "₹2,450", change: "-0.8%", trend: "down" },
  { crop: { mr: "ऊस", hi: "गन्ना", en: "Sugarcane" }, location: { mr: "कोल्हापूर", hi: "कोल्हापुर", en: "Kolhapur" }, price: "₹3,150", change: "+0.5%", trend: "up" },
  { crop: { mr: "डाळिंब", hi: "अनार", en: "Pomegranate" }, location: { mr: "सोलापूर", hi: "सोलापुर", en: "Solapur" }, price: "₹8,400", change: "+3.2%", trend: "up" },
  { crop: { mr: "द्राक्ष", hi: "अंगूर", en: "Grapes" }, location: { mr: "नाशिक", hi: "नासिक", en: "Nashik" }, price: "₹6,800", change: "+1.8%", trend: "up" },
  { crop: { mr: "गहू", hi: "गेहूं", en: "Wheat" }, location: { mr: "अकोला", hi: "अकोला", en: "Akola" }, price: "₹2,680", change: "+0.9%", trend: "up" },
  { crop: { mr: "तूर", hi: "अरहर", en: "Tur" }, location: { mr: "अमरावती", hi: "अमरावती", en: "Amravati" }, price: "₹10,250", change: "+1.4%", trend: "up" },
];

