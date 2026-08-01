import { motion } from "framer-motion";
import { useKrushi } from "@/lib/krushi/store";
import { KRUSHI_IDENTITY } from "@/lib/krushi/system-prompt";
import { DOMAINS } from "@/lib/krushi/domains";
import { WORKER_AGENTS } from "@/lib/krushi/factory-data";
import { SectionHeading } from "@/components/section-heading";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  ArrowRight,
  Cpu,
  Database,
  ShieldCheck,
  Sparkles,
  CloudSun,
  MessagesSquare,
  Factory,
  ClipboardCheck,
  Layers,
  GitBranch,
  Globe,
} from "lucide-react";

const MODULES = [
  {
    id: "factory",
    icon: Factory,
    title: "Module 1 · Worker Factory",
    desc:
      "Autonomous orchestration engine. MasterPlannerAgent spawns 7 expert workers — DataScout → DataQualityManager → DataRefinery → TokenizerTrainer → Pretrainer → ReleaseDeployer → SelfLearningPlanner.",
    tag: "Self-learning",
    accent: "#3b82f6",
  },
  {
    id: "eval",
    icon: ClipboardCheck,
    title: "Module 2 · QA Evaluation",
    desc:
      "Bulk-evaluation suite with 4 scoring agents: DomainExpert, Reasoning, Identity, Hallucination. Generates gap reports + auto self-learning plans for loop closure.",
    tag: "Gap reports",
    accent: "#f59e0b",
  },
  {
    id: "chat",
    icon: MessagesSquare,
    title: "Module 3 · Client Chat",
    desc:
      "ChatGPT-style agri-first assistant. OpenAI-compatible streaming inference, weather + Google-search grounding, EN/Hindi/Marathi. Branded as KrushiVerseAI V1.",
    tag: "Streaming",
    accent: "#10b981",
  },
];

const SPECS = [
  { label: "Parameters", value: KRUSHI_IDENTITY.params, icon: Cpu },
  { label: "Architecture", value: "Llama decoder", icon: Layers },
  { label: "Layers / Heads", value: `${KRUSHI_IDENTITY.config.n_layers} / ${KRUSHI_IDENTITY.config.n_heads}`, icon: GitBranch },
  { label: "d_model", value: `${KRUSHI_IDENTITY.config.d_model}`, icon: Database },
  { label: "Vocab (BPE)", value: "32k", icon: ShieldCheck },
  { label: "Context", value: `${KRUSHI_IDENTITY.config.context}`, icon: Sparkles },
];

interface OverviewSectionProps {
  onNavigateToChat?: () => void;
}

export function OverviewSection({ onNavigateToChat }: OverviewSectionProps) {
  const setSection = useKrushi((s) => s.setSection);

  const handleAction = (targetId: string) => {
    if (targetId === "chat") {
      setSection("chat");
      if (onNavigateToChat) {
        onNavigateToChat();
      }
    } else {
      // Rest keep info only - no navigation action for other modules
      setSection(targetId as any);
    }
  };

  return (
    <div className="kv-hero-radial">
      {/* HERO */}
      <section className="mx-auto max-w-7xl px-2 sm:px-4 pt-6 sm:pt-10 pb-10">
        <div className="grid lg:grid-cols-[1.15fr_0.85fr] gap-8 items-center">
          <div>
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="inline-flex items-center gap-2 rounded-full border border-[#8fd96c]/30 bg-[#8fd96c]/10 px-3.5 py-1 text-xs font-medium text-[#8fd96c]"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-[#8fd96c] kv-pulse" />
              Autonomous self-learning LLM factory · v1
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.05 }}
              className="mt-5 text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight leading-[1.05] text-[#eaf5e7]"
            >
              Krushi<span className="text-[#8fd96c] bg-gradient-to-r from-[#8fd96c] to-[#f4c04b] bg-clip-text text-transparent">Verse</span>AI
              <span className="block text-xl sm:text-2xl mt-2 text-[#96b19b] font-normal">
                {KRUSHI_IDENTITY.tagline}
              </span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 }}
              className="mt-5 max-w-xl text-xs sm:text-sm text-[#96b19b] leading-relaxed"
            >
              A {KRUSHI_IDENTITY.params}-parameter Llama-style decoder-only Transformer trained from
              scratch, wrapped in an autonomous factory that collects, refines, trains, deploys,
              evaluates and self-improves — across 5 knowledge domains in 3 languages.
            </motion.p>

            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.15 }}
              className="mt-7 flex flex-wrap gap-3"
            >
              <Button size="lg" className="gap-2 cursor-pointer" onClick={() => handleAction("chat")}>
                <MessagesSquare className="h-4 w-4" /> Try KrushiVerseAI V1
                <ArrowRight className="h-4 w-4" />
              </Button>
              <Button size="lg" variant="outline" className="gap-2 cursor-default opacity-85" onClick={() => handleAction("factory")}>
                <Factory className="h-4 w-4" /> Tour the Factory
              </Button>
              <Button size="lg" variant="ghost" className="gap-2 cursor-default opacity-75" onClick={() => handleAction("eval")}>
                <ClipboardCheck className="h-4 w-4" /> QA Evaluation
              </Button>
            </motion.div>

            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.25 }}
              className="mt-8 grid grid-cols-2 sm:grid-cols-3 gap-2.5 max-w-xl"
            >
              {SPECS.map((s) => (
                <div
                  key={s.label}
                  className="rounded-lg border border-[rgba(154,205,162,0.2)] bg-[#10241a]/60 px-3 py-2.5"
                >
                  <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#96b19b]">
                    <s.icon className="h-3 w-3 text-[#8fd96c]" /> {s.label}
                  </div>
                  <div className="mt-0.5 text-sm font-semibold font-mono text-[#eaf5e7]">{s.value}</div>
                </div>
              ))}
            </motion.div>
          </div>

          {/* RIGHT: pipeline visual */}
          <motion.div
            initial={{ opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.1 }}
          >
            <Card className="relative overflow-hidden border-[rgba(154,205,162,0.3)]">
              <CardContent className="relative p-5">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <div className="h-2 w-2 rounded-full bg-[#8fd96c] kv-pulse" />
                    <span className="text-xs font-mono text-[#96b19b]">
                      MasterPlannerAgent · orchestrating
                    </span>
                  </div>
                  <Badge variant="secondary" className="text-[10px]">iter 7</Badge>
                </div>

                <div className="space-y-2">
                  {WORKER_AGENTS.map((a, i) => (
                    <motion.div
                      key={a.id}
                      initial={{ opacity: 0, x: 16 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: 0.2 + i * 0.06 }}
                      className="group flex items-center gap-3 rounded-lg border border-[rgba(154,205,162,0.15)] bg-[#06100a]/60 px-3 py-2"
                    >
                      <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#8fd96c]/15 text-[11px] font-mono font-semibold text-[#8fd96c]">
                        {a.index}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-medium text-[#eaf5e7] truncate">{a.name}</div>
                        <div className="text-[10px] text-[#96b19b] truncate">{a.role}</div>
                      </div>
                      <div className="h-1.5 w-12 overflow-hidden rounded-full bg-[#163022]">
                        <motion.div
                          className="h-full bg-[#8fd96c]"
                          initial={{ width: 0 }}
                          animate={{ width: `${72 + i * 3}%` }}
                          transition={{ delay: 0.4 + i * 0.08, duration: 0.6 }}
                        />
                      </div>
                    </motion.div>
                  ))}
                </div>

                <div className="mt-4 flex items-center justify-between rounded-lg bg-[#8fd96c]/10 px-3 py-2 text-[11px]">
                  <span className="text-[#96b19b]">Self-learning loop</span>
                  <span className="font-mono text-[#8fd96c]">eval → gap → plan → retrain</span>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        </div>
      </section>

      {/* MODULES */}
      <section className="mx-auto max-w-7xl px-2 sm:px-4 py-8">
        <SectionHeading
          eyebrow="3 microservices + 1 orchestrator core"
          title="A factory that builds, evaluates and improves its own model"
          description="Each module is a clean microservice with its own API and UI. Together they form a closed self-learning loop."
        />
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {MODULES.map((m, i) => (
            <motion.div
              key={m.id}
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.08 }}
              onClick={() => handleAction(m.id)}
              className={`group text-left rounded-xl transition-all ${m.id === "chat" ? "cursor-pointer hover:border-[#8fd96c]/50" : "cursor-default"}`}
            >
              <Card className={`h-full overflow-hidden transition-all ${m.id === "chat" ? "hover:border-[#8fd96c]/50 hover:shadow-[0_0_20px_rgba(143,217,108,0.2)]" : ""}`}>
                <CardContent className="p-5">
                  <div className="flex items-center justify-between">
                    <div
                      className="flex h-10 w-10 items-center justify-center rounded-lg"
                      style={{ background: `${m.accent}25`, color: m.accent }}
                    >
                      <m.icon className="h-5 w-5" />
                    </div>
                    {m.id === "chat" ? (
                      <ArrowRight className="h-4 w-4 text-[#8fd96c] transition-transform group-hover:translate-x-1" />
                    ) : (
                      <span className="text-[10px] font-mono text-[#96b19b] bg-white/5 px-2 py-0.5 rounded">Info module</span>
                    )}
                  </div>
                  <div className="mt-4 flex items-center gap-2">
                    <h3 className="text-sm font-semibold text-[#eaf5e7]">{m.title}</h3>
                  </div>
                  <p className="mt-2 text-xs text-[#96b19b] leading-relaxed">{m.desc}</p>
                  <div className="mt-3">
                    <Badge variant={m.id === "chat" ? "default" : "secondary"} className="text-[10px]">{m.tag}</Badge>
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </div>
      </section>

      {/* DOMAINS */}
      <section className="mx-auto max-w-7xl px-2 sm:px-4 py-8">
        <SectionHeading
          eyebrow="Knowledge domains"
          title="5 domains, strict corpus weights"
          description="Truth-sourced data with weighted mixing. Agriculture core dominates; general intelligence keeps the model globally capable."
        />
        <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-5">
          {DOMAINS.map((d, i) => (
            <motion.div
              key={d.id}
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.06 }}
            >
              <Card className="h-full">
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ background: d.color }}
                    />
                    <span className="text-[10px] font-mono text-[#96b19b]">{d.weight}%</span>
                  </div>
                  <div className="mt-2 text-sm font-semibold text-[#eaf5e7]">{d.name}</div>
                  <div className="text-[11px] text-[#96b19b] font-devnagari">{d.native}</div>
                  <p className="mt-2 text-[11px] text-[#96b19b] leading-relaxed line-clamp-3">
                    {d.description}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1">
                    {d.sources.slice(0, 3).map((s) => (
                      <span
                        key={s}
                        className="rounded border border-[rgba(154,205,162,0.2)] bg-[#06100a]/40 px-1.5 py-0.5 text-[9px] text-[#96b19b]"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </div>
      </section>

      {/* CTA strip */}
      <section className="mx-auto max-w-7xl px-2 sm:px-4 py-8">
        <Card className="overflow-hidden border-[rgba(154,205,162,0.3)]">
          <CardContent className="relative p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div className="relative">
              <div className="flex items-center gap-2 text-[#8fd96c]">
                <CloudSun className="h-5 w-5" />
                <Globe className="h-5 w-5" />
              </div>
              <h3 className="mt-2 text-lg font-semibold text-[#eaf5e7]">Weather-grounded & search-grounded advisory</h3>
              <p className="mt-1 text-xs text-[#96b19b] max-w-lg">
                The model calls <code className="rounded bg-black/40 px-1.5 py-0.5 text-[10px] text-[#8fd96c] font-mono">weather_tool</code> and{" "}
                <code className="rounded bg-black/40 px-1.5 py-0.5 text-[10px] text-[#8fd96c] font-mono">google_search_grounding()</code> for live
                facts, then grounds its answer — no hallucinated schemes, prices, or dosages.
              </p>
            </div>
            <Button variant="secondary" className="relative gap-2 cursor-default opacity-85" onClick={() => handleAction("weather")}>
              <CloudSun className="h-4 w-4 text-[#8fd96c]" /> Get weather advisory
            </Button>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
