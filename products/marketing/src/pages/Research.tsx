import { useState } from "react";
import { CHAT_URL } from "../lib/config";
import { useI18n } from "../i18n/context";
import { cn } from "../lib/cn";

type StackCategory = "all" | "frontend" | "gateway" | "ai" | "cloud";

const SYSTEM_APPS = [
  {
    name: "Marketing Website",
    path: "products/marketing",
    host: "aikrushimitra.in",
    runtime: "React 18.3 · TypeScript · Vite 5 · Tailwind 3.4",
    role: "Public landing, trilingual i18n (MR/HI/EN), interactive Vision V2 demo, Blog, Releases, Research & Docs.",
    tone: "emerald",
    badge: "Firebase Hosting (www)",
  },
  {
    name: "AI Chat & Diagnosis Portal",
    path: "products/chat/web",
    host: "chat.aikrushimitra.in",
    runtime: "React 18 · TanStack Virtual · DOMPurify · Firebase SDK 13",
    role: "Authenticated & guest farmer chat, photo diagnosis, live weather charts, voice mode, multi-theme Milk-White + Forest-Green UI.",
    tone: "sky",
    badge: "Firebase Hosting (chat)",
  },
  {
    name: "Node.js Security & API Gateway",
    path: "products/chat",
    host: "krushi-api-node (asia-south1)",
    runtime: "Node 20+ · Express 4.21 · Helmet 7 · Firebase Admin 12 · LRU Cache",
    role: "App Check & JWT auth, rate limiting, prompt-injection guards, live Agmarknet/data.gov.in APMC pricing, Pure-Node PNG scanner, Langfuse tracing.",
    tone: "amber",
    badge: "Google Cloud Run",
  },
  {
    name: "Cloud Inference & Agent Runtime",
    path: "serve/infer + products/farmer",
    host: "Internal FastAPI Services",
    runtime: "Python 3.12 · FastAPI 0.110 · PyTorch 2.2 CPU · LangGraph 1.2",
    role: "18.12M Edge SLM (kv-agri-18m), Hybrid Vision V2 (MobileNetV3 + OpenCV + VLM Escalator), Hybrid RAG (BM25 + GraphRAG), live feeds.",
    tone: "violet",
    badge: "FastAPI + LangGraph",
  },
];

const TECH_STACK: Array<{
  category: Exclude<StackCategory, "all">;
  name: string;
  version: string;
  layer: string;
  purpose: string;
}> = [
  { category: "frontend", name: "React + TypeScript", version: "18.3.1 / 5.6.3", layer: "UI Layer", purpose: "Strict typed SPA components across Marketing & Chat" },
  { category: "frontend", name: "Vite + Tailwind CSS", version: "5.4.11 / 3.4.15", layer: "Build & Styling", purpose: "Fast hashed production bundles + CSS variable theming" },
  { category: "frontend", name: "TanStack Virtual + DOMPurify", version: "3.14.10 / 3.4.16", layer: "Chat Performance & XSS", purpose: "Virtualized long chat feeds and sanitized HTML cards" },
  { category: "gateway", name: "Express + Helmet + CORS", version: "4.21 / 7.1 / 2.8.5", layer: "API Gateway", purpose: "Hardened HTTP routing, CSP/HSTS headers, origin allowlisting" },
  { category: "gateway", name: "Firebase Admin + Rate Limit", version: "12.6.0 / 7.4.1", layer: "Auth & Abuse Guard", purpose: "ID token verification, App Check, hybrid quota enforcement" },
  { category: "gateway", name: "Agmarknet Live + LRU Cache", version: "Node 20+ / 10.4.3", layer: "APMC & Caching", purpose: "CAPTCHA-free live APMC mandi rates + SHA-256 keyed cache" },
  { category: "ai", name: "PyTorch CPU + Torchvision", version: "2.2.0+cpu / 0.17.0", layer: "SLM & Vision CNN", purpose: "kv-agri-18m 18.12M SLM & MobileNetV3 specialist backbone" },
  { category: "ai", name: "LangGraph + LangChain + BM25", version: "1.2.x / 1.4+ / 0.2.2", layer: "Multi-Agent & RAG", purpose: "Stateful agentic workflows + hybrid lexical/graph retrieval" },
  { category: "ai", name: "OpenCV Headless + Pillow", version: "4.9.0.80 / 10.4.0", layer: "Computer Vision", purpose: "Lesion segmentation, spectral analysis, Grad-CAM++ overlays" },
  { category: "cloud", name: "FastAPI + Uvicorn + Pydantic", version: "0.110.2 / 0.29 / 2.7+", layer: "Python Serving", purpose: "High-throughput ASGI inference with strict schema validation" },
  { category: "cloud", name: "Langfuse SDK (Node & Python)", version: "3.36.0 / 4.15.2", layer: "Observability", purpose: "PII-scrubbed LLM & agent tracing across gateway and runtime" },
  { category: "cloud", name: "Vitest + Node Test + Pytest", version: "4.1.11 / Node 22 / CI", layer: "Quality Gates", purpose: "50 Vitest + 164 Node + 4 live API + Python CI suites" },
];

const PIPELINE_STAGES = [
  {
    step: "01",
    title: "Image & Query Gatekeeper",
    detail: "Base64 magic-byte check, decompression bomb guard (>50MP blocked), SHA-256 image_hash, and Pure-Node PNG greenness/lesion pre-scan.",
    tone: "emerald",
  },
  {
    step: "02",
    title: "Multi-Branch Vision V2",
    detail: "DeepCNNBranch (MobileNetV3), spectral/handcrafted features, lesion segmentation, organ detection, and Test-Time Augmentation (TTA).",
    tone: "sky",
  },
  {
    step: "03",
    title: "Calibrated Confidence Router",
    detail: "Predictions ≥ 0.85 resolve on the ~20ms Specialist Fast Path; ambiguous scans escalate to Gemini VLM or return honest needs_more_photos.",
    tone: "amber",
  },
  {
    step: "04",
    title: "ICAR-CIBRC Grounded Output",
    detail: "Structured Marathi/Hindi/English diagnosis with verified IPM dosages, PHI/REI safety intervals, Grad-CAM++ overlays, and Langfuse trace.",
    tone: "violet",
  },
];

const TONE_MAP: Record<string, { border: string; bg: string; pill: string; text: string }> = {
  emerald: {
    border: "border-emerald-200/80",
    bg: "bg-emerald-50/70",
    pill: "bg-emerald-100 text-emerald-800 border-emerald-200",
    text: "text-emerald-700",
  },
  sky: {
    border: "border-sky-200/80",
    bg: "bg-sky-50/70",
    pill: "bg-sky-100 text-sky-800 border-sky-200",
    text: "text-sky-700",
  },
  amber: {
    border: "border-amber-200/80",
    bg: "bg-amber-50/70",
    pill: "bg-amber-100 text-amber-800 border-amber-200",
    text: "text-amber-700",
  },
  violet: {
    border: "border-violet-200/80",
    bg: "bg-violet-50/70",
    pill: "bg-violet-100 text-violet-800 border-violet-200",
    text: "text-violet-700",
  },
};

export function Research() {
  const { lang } = useI18n();
  const [activeDiagram, setActiveDiagram] = useState<"system" | "vision">("system");
  const [zoomSrc, setZoomSrc] = useState<string | null>(null);
  const [stackFilter, setStackFilter] = useState<StackCategory>("all");

  const isMr = lang === "mr";
  const isHi = lang === "hi";

  const filteredStack = stackFilter === "all"
    ? TECH_STACK
    : TECH_STACK.filter((item) => item.category === stackFilter);

  return (
    <div className="bg-[#FAFBF8] text-[#0F1714]">
      {/* ═══ 1. DEEP BOTANICAL FOREST HERO ═══ */}
      <section className="relative overflow-hidden bg-gradient-to-br from-[#062113] via-[#0B3B21] to-[#11512E] text-white py-14 sm:py-20">
        <div className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="absolute -top-24 -left-24 h-96 w-96 rounded-full bg-[#4ADE80]/15 blur-[100px]" />
          <div className="absolute bottom-0 right-0 h-80 w-80 rounded-full bg-[#A3E635]/10 blur-[110px]" />
        </div>

        <div className="relative mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#4ADE80]/30 bg-white/[0.08] px-3.5 py-1.5 font-mono text-[11px] font-bold uppercase tracking-wider text-[#4ADE80] backdrop-blur-md">
            <span className="h-2 w-2 rounded-full bg-[#4ADE80] animate-pulse" />
            {isMr ? "संशोधन व सिस्टम आर्किटेक्चर" : isHi ? "रिसर्च एवं सिस्टम आर्किटेक्चर" : "Research & System Architecture"}
          </div>

          <h1 className="mt-4 max-w-4xl font-display text-[clamp(2rem,4.5vw,3.5rem)] font-extrabold leading-[1.08] tracking-tight text-white">
            {isMr
              ? "KrushiVerse-AI: संपूर्ण तांत्रिक व आर्किटेक्चर दस्तऐवज"
              : isHi
              ? "KrushiVerse-AI: संपूर्ण तकनीकी एवं आर्किटेक्चर दस्तावेज़"
              : "KrushiVerse-AI: End-to-End Engineering & AI Architecture"}
          </h1>

          <p className="mt-4 max-w-2xl text-[15px] sm:text-[17px] leading-relaxed text-emerald-50/85">
            {isMr
              ? "Firebase Hosting, Cloud Run सुरक्षा गेटवे, Python FastAPI मल्टी-एजंट ऑर्केस्ट्रेशन, 18.12M Edge SLM आणि Hybrid Vision V2 यांचे संपूर्ण तांत्रिक विश्लेषण."
              : isHi
              ? "Firebase Hosting, Cloud Run सुरक्षा गेटवे, Python FastAPI मल्टी-एजेंट ऑर्केस्ट्रेशन, 18.12M Edge SLM और Hybrid Vision V2 का संपूर्ण तकनीकी विवरण।"
              : "Complete architect-level blueprint covering our 4-tier cloud & edge runtime, 18.12M vernacular SLM, Hybrid Vision V2 diagnostic pipeline, security boundaries, and CI/CD quality gates."}
          </p>

          {/* Architectural KPI Strip */}
          <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: "Production Tiers", value: "4 Layers", sub: "Client · Gateway · AI · Data" },
              { label: "Edge Vernacular SLM", value: "18.12M", sub: "12 Layers · GQA 8Q/4KV" },
              { label: "Vision Specialist Path", value: "~20ms", sub: "MobileNetV3 + OpenCV + VLM" },
              { label: "Automated Test Gates", value: "218+ Tests", sub: "164 Node · 4 Live · 50 Vitest" },
            ].map((stat) => (
              <div key={stat.label} className="rounded-2xl border border-white/15 bg-white/[0.07] p-4 backdrop-blur-md">
                <div className="font-mono text-[10px] uppercase tracking-wider text-emerald-200/75">{stat.label}</div>
                <div className="mt-1 font-display text-2xl font-extrabold text-[#4ADE80]">{stat.value}</div>
                <div className="mt-0.5 text-[11px] text-emerald-100/75">{stat.sub}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ═══ 2. VISUAL ARCHITECTURE DIAGRAM EXPLORER ═══ */}
      <section className="mx-auto max-w-[1280px] px-4 py-12 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <span className="font-mono text-[11px] font-bold uppercase tracking-widest text-[#0B6B45]">
              Visual System Blueprints
            </span>
            <h2 className="mt-1 font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F1714]">
              Interactive Architecture Diagrams
            </h2>
          </div>

          <div className="inline-flex rounded-full border border-[#DCE2D5] bg-white p-1 shadow-sm">
            <button
              type="button"
              onClick={() => setActiveDiagram("system")}
              className={cn(
                "rounded-full px-4 py-1.5 text-[12.5px] font-bold transition-all",
                activeDiagram === "system"
                  ? "bg-gradient-to-r from-[#062113] via-[#0B3B21] to-[#0B6B45] text-white shadow-sm"
                  : "text-[#415149] hover:text-[#0F1714]"
              )}
            >
              4-Tier System Topology
            </button>
            <button
              type="button"
              onClick={() => setActiveDiagram("vision")}
              className={cn(
                "rounded-full px-4 py-1.5 text-[12.5px] font-bold transition-all",
                activeDiagram === "vision"
                  ? "bg-gradient-to-r from-[#062113] via-[#0B3B21] to-[#0B6B45] text-white shadow-sm"
                  : "text-[#415149] hover:text-[#0F1714]"
              )}
            >
              Hybrid Vision V2 Pipeline
            </button>
          </div>
        </div>

        <div className="mt-6 overflow-hidden rounded-3xl border border-[#DCE2D5] bg-white p-3 sm:p-5 shadow-[0_18px_46px_-16px_rgba(15,23,20,0.09)]">
          <div className="flex items-center justify-between border-b border-[#E5EAE0] pb-3 mb-4">
            <div>
              <div className="text-[14px] font-bold text-[#0F1714]">
                {activeDiagram === "system"
                  ? "KrushiVerse-AI — Full-Stack Production System Architecture"
                  : "Hybrid Vision V2 & Multi-Agent Diagnostic Pipeline"}
              </div>
              <div className="text-[12px] text-[#4E5E56]">
                {activeDiagram === "system"
                  ? "Firebase Hosting → Cloud Run Security Gateway (krushi-api-node) → FastAPI & LangGraph Runtime → GCS & Live Feeds"
                  : "Image Validation & Pure-Node Pre-Scan → Multi-Branch Vision V2 → Calibrated Confidence Router → ICAR-CIBRC Grounding"}
              </div>
            </div>
            <button
              type="button"
              onClick={() => setZoomSrc(activeDiagram === "system" ? "/assets/arch-system.jpg" : "/assets/arch-vision.jpg")}
              className="rounded-xl border border-[#DCE2D5] bg-[#FAFBF8] px-3 py-1.5 text-[12px] font-semibold text-[#0B6B45] hover:border-[#0B6B45]/50 hover:bg-[#ECFDF5] transition"
            >
              Expand Fullscreen ↗
            </button>
          </div>

          <button
            type="button"
            onClick={() => setZoomSrc(activeDiagram === "system" ? "/assets/arch-system.jpg" : "/assets/arch-vision.jpg")}
            className="block w-full overflow-hidden rounded-2xl border border-[#E5EAE0] bg-[#FAFBF8] cursor-zoom-in"
          >
            <img
              src={activeDiagram === "system" ? "/assets/arch-system.jpg" : "/assets/arch-vision.jpg"}
              alt={activeDiagram === "system" ? "Full-Stack Production Architecture Diagram" : "Hybrid Vision V2 Pipeline Diagram"}
              className="w-full h-auto object-contain transition-transform duration-300 hover:scale-[1.01]"
            />
          </button>
        </div>
      </section>

      {/* ═══ 3. APPLICATIONS & SUBSYSTEMS INVENTORY ═══ */}
      <section className="mx-auto max-w-[1280px] px-4 py-8 sm:px-6 lg:px-8">
        <span className="font-mono text-[11px] font-bold uppercase tracking-widest text-[#0B6B45]">
          Service Boundaries
        </span>
        <h2 className="mt-1 font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F1714]">
          Applications & Core Subsystems
        </h2>

        <div className="mt-6 grid gap-5 md:grid-cols-2">
          {SYSTEM_APPS.map((app) => {
            const t = TONE_MAP[app.tone] || TONE_MAP.emerald;
            return (
              <div
                key={app.name}
                className="rounded-3xl border border-[#E2E7DC] bg-white p-6 shadow-[0_10px_28px_-14px_rgba(15,23,20,0.07)] transition-all hover:border-[#0B6B45]/35"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className={cn("inline-flex rounded-full border px-2.5 py-0.5 font-mono text-[10.5px] font-bold", t.pill)}>
                    {app.badge}
                  </span>
                  <span className="font-mono text-[11px] text-[#4E5E56]">{app.path}</span>
                </div>
                <h3 className="mt-3 font-display text-xl font-extrabold text-[#0F1714]">{app.name}</h3>
                <div className={cn("mt-1 font-mono text-[12px] font-semibold", t.text)}>{app.host}</div>
                <p className="mt-3 text-[13.5px] leading-relaxed text-[#415149]">{app.role}</p>
                <div className={cn("mt-4 rounded-xl border px-3 py-2 font-mono text-[11px] text-[#0F1714]", t.border, t.bg)}>
                  {app.runtime}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* ═══ 4. HYBRID VISION V2 STAGE FLOW ═══ */}
      <section className="mx-auto max-w-[1280px] px-4 py-10 sm:px-6 lg:px-8">
        <span className="font-mono text-[11px] font-bold uppercase tracking-widest text-[#0B6B45]">
          Diagnostic Pipeline
        </span>
        <h2 className="mt-1 font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F1714]">
          4-Stage Hybrid Crop Vision V2 Execution
        </h2>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {PIPELINE_STAGES.map((stage) => {
            const t = TONE_MAP[stage.tone] || TONE_MAP.emerald;
            return (
              <div key={stage.step} className="rounded-3xl border border-[#E2E7DC] bg-white p-5 shadow-sm">
                <div className={cn("inline-flex h-9 w-9 items-center justify-center rounded-xl border font-mono text-[13px] font-extrabold", t.pill)}>
                  {stage.step}
                </div>
                <h3 className="mt-3 font-display text-[16px] font-extrabold text-[#0F1714]">{stage.title}</h3>
                <p className="mt-2 text-[13px] leading-relaxed text-[#415149]">{stage.detail}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* ═══ 5. VERIFIED TECHNOLOGY STACK MATRIX ═══ */}
      <section className="mx-auto max-w-[1280px] px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <span className="font-mono text-[11px] font-bold uppercase tracking-widest text-[#0B6B45]">
              Verified Dependencies
            </span>
            <h2 className="mt-1 font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F1714]">
              Frameworks, Libraries & Runtime Stack
            </h2>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {(
              [
                { id: "all", label: "All" },
                { id: "frontend", label: "Frontend" },
                { id: "gateway", label: "Node Gateway" },
                { id: "ai", label: "AI & Vision" },
                { id: "cloud", label: "Serving & CI" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setStackFilter(tab.id)}
                className={cn(
                  "rounded-full px-3.5 py-1.5 text-[12px] font-bold transition-all border",
                  stackFilter === tab.id
                    ? "border-[#0B6B45] bg-[#0B6B45] text-white"
                    : "border-[#DCE2D5] bg-white text-[#415149] hover:border-[#0B6B45]/40"
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-6 overflow-hidden rounded-3xl border border-[#DCE2D5] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E5EAE0] bg-[#F5F8F2] font-mono text-[11px] uppercase tracking-wider text-[#415149]">
                  <th className="px-5 py-3.5">Library / Framework</th>
                  <th className="px-5 py-3.5">Version</th>
                  <th className="px-5 py-3.5">Layer</th>
                  <th className="px-5 py-3.5">Architectural Role</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2E9] text-[13.5px]">
                {filteredStack.map((row) => (
                  <tr key={row.name} className="hover:bg-[#FAFBF8] transition-colors">
                    <td className="px-5 py-3.5 font-bold text-[#0F1714]">{row.name}</td>
                    <td className="px-5 py-3.5 font-mono text-[12px] text-[#0B6B45] font-semibold">{row.version}</td>
                    <td className="px-5 py-3.5">
                      <span className="rounded-full border border-[#DCE2D5] bg-[#FAFBF8] px-2.5 py-0.5 text-[11px] font-semibold text-[#415149]">
                        {row.layer}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-[#415149]">{row.purpose}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* ═══ 6. BOTTOM CTA BANNER ═══ */}
      <section className="mx-auto max-w-[1280px] px-4 pb-16 pt-6 sm:px-6 lg:px-8">
        <div className="flex flex-col items-start justify-between gap-6 rounded-3xl bg-gradient-to-r from-[#062113] via-[#0B3B21] to-[#11512E] p-8 text-white shadow-xl sm:flex-row sm:items-center">
          <div>
            <div className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#4ADE80]">
              Live Production Deployment
            </div>
            <h3 className="mt-1 font-display text-2xl font-extrabold">
              Experience the AI Krushi Mitra Architecture Live
            </h3>
            <p className="mt-1.5 text-[13.5px] text-emerald-100/80">
              Test Vision V2 leaf diagnosis, live APMC mandi prices, and trilingual advisory directly on chat.aikrushimitra.in.
            </p>
          </div>
          <a
            href={CHAT_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="shrink-0 rounded-full bg-gradient-to-r from-[#A3E635] via-[#4ADE80] to-[#22C55E] px-6 py-3 text-[13.5px] font-bold !text-[#041D0F] shadow-lg hover:brightness-105 transition"
          >
            Open Live Chat Portal →
          </a>
        </div>
      </section>

      {/* Fullscreen Lightbox for Diagrams */}
      {zoomSrc && (
        <div
          className="fixed inset-0 z-[90] flex items-center justify-center bg-[#04150B]/85 p-4 backdrop-blur-md"
          onClick={() => setZoomSrc(null)}
        >
          <div className="relative max-w-6xl w-full rounded-3xl bg-white p-3 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              onClick={() => setZoomSrc(null)}
              className="absolute right-4 top-4 z-10 flex h-9 w-9 items-center justify-center rounded-full bg-[#062113] text-white font-bold hover:bg-[#0B6B45]"
            >
              ✕
            </button>
            <img src={zoomSrc} alt="Architecture Diagram Fullscreen" className="w-full max-h-[85vh] object-contain rounded-2xl" />
          </div>
        </div>
      )}
    </div>
  );
}
