import { COMPANY, CHAT_URL, DASHBOARD_URL } from "../lib/config";
import { PrimaryCTA, SecondaryCTA } from "../components/CTA";
import { useI18n } from "../i18n/context";

export function Product() {
  const { t } = useI18n();
  const p = t.productPage;
  const h = t.home as any;
  const features = t.home.features;
  const products = t.home.products;

  return (
    <div className="fade-in mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      {/* HERO */}
      <div className="max-w-3xl">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{p.eyebrow}</p>
        <h1 className="mt-2 font-display text-4xl font-semibold tracking-tight text-white sm:text-5xl">
          <span className="brand-text">{COMPANY.platform}</span>
        </h1>
        <p className="mt-4 text-[16px] leading-relaxed text-zinc-400">{p.intro}</p>
        <div className="mt-6 inline-flex items-center gap-2 rounded-full glass-lime px-4 py-2 text-[12px] font-semibold">
          <span className="live-dot h-2 w-2 rounded-full bg-emerald-400" />
          <span className="text-emerald-300">KrushiVerseAI Mini v3 · 18.12M Pro Premium · Live</span>
        </div>
      </div>

      {/* MODEL SPECS BENTO */}
      <div className="mt-12 overflow-hidden rounded-[2rem] border border-white/[0.08] bg-gradient-to-br from-emerald-500/[0.08] via-transparent to-lime-500/[0.05] p-1">
        <div className="rounded-[1.8rem] bg-black/60 p-6 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <h2 className="font-display text-2xl font-semibold text-white">Model Architecture · 18.12M</h2>
            <span className="rounded-full bg-[#D6FF3A] px-3 py-1 text-[11px] font-bold text-black">Pune-trained · GQA</span>
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-5 space-y-4">
              <div className="glass rounded-2xl p-5">
                <div className="text-[11px] uppercase tracking-wider text-zinc-500">Parameter Breakdown</div>
                <div className="mt-4 space-y-3">
                  {[
                    { label: "Embedding + LM Head", value: "4.2M", pct: "23%", color: "bg-emerald-400" },
                    { label: "Attention (GQA 8Q/4KV)", value: "8.1M", pct: "45%", color: "bg-lime-300" },
                    { label: "FFN SwiGLU", value: "5.8M", pct: "32%", color: "bg-amber-400" },
                  ].map((row) => (
                    <div key={row.label}>
                      <div className="flex justify-between text-[12px]"><span className="text-zinc-400">{row.label}</span><span className="font-mono text-white">{row.value} · {row.pct}</span></div>
                      <div className="mt-1 h-1.5 w-full rounded-full bg-white/[0.06]"><div className={`h-full rounded-full ${row.color}`} style={{ width: row.pct }} /></div>
                    </div>
                  ))}
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { k: "Layers", v: "12" },
                  { k: "Hidden", v: "768" },
                  { k: "Heads", v: "8Q/4KV" },
                  { k: "Vocab", v: "8k SP" },
                  { k: "Context", v: "2048" },
                  { k: "Norm", v: "RMSNorm" },
                ].map((it) => (
                  <div key={it.k} className="rounded-xl bg-white/[0.03] border border-white/[0.05] p-3 text-center">
                    <div className="text-[10px] uppercase text-zinc-500">{it.k}</div>
                    <div className="mt-1 font-mono text-[13px] font-semibold text-white">{it.v}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="lg:col-span-7">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="glass rounded-2xl p-5">
                  <div className="text-[11px] font-bold uppercase text-emerald-400">Training</div>
                  <ul className="mt-2 space-y-1 text-[12.5px] text-zinc-400">
                    <li>· 3.2B tokens (Marathi 35% + Hindi 25% + Agri 40%)</li>
                    <li>· MPKV/ICAR advisories grounded</li>
                    <li>· Pune cluster · 8x A100 · 14 days</li>
                    <li>· RoPE θ=10k, SwiGLU, GQA</li>
                  </ul>
                </div>
                <div className="glass rounded-2xl p-5">
                  <div className="text-[11px] font-bold uppercase text-lime-300">Inference</div>
                  <ul className="mt-2 space-y-1 text-[12.5px] text-zinc-400">
                    <li>· JSON RAG: ~20ms p95</li>
                    <li>· Edge cache: ~8ms</li>
                    <li>· Neural: ~180ms p95</li>
                    <li>· Live weather: Open-Meteo</li>
                  </ul>
                </div>
              </div>

              <div className="mt-3 rounded-2xl bg-black/40 border border-white/[0.06] p-4 font-mono text-[11px]">
                <div className="text-zinc-500"># Architecture visual - 12 layers</div>
                <div className="mt-2 flex items-center gap-1">
                  {Array.from({ length: 12 }).map((_, i) => (
                    <div key={i} className="flex-1">
                      <div className={`h-8 rounded ${i % 2 === 0 ? "bg-emerald-500/30" : "bg-lime-500/30"} border border-white/10 flex items-center justify-center text-[8px] text-white`}>L{i+1}</div>
                      <div className="mt-1 h-0.5 bg-white/10" />
                    </div>
                  ))}
                </div>
                <div className="mt-3 text-zinc-600">Input → Embed[8k] → 12×[GQA-Attn + SwiGLU-FFN + RMSNorm] → LM Head → Logits</div>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2">
                <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-3">
                  <div className="text-[11px] text-emerald-400">Speed</div>
                  <div className="mt-1 text-[13px] font-semibold text-white">⚡ 20ms RAG</div>
                </div>
                <div className="rounded-xl bg-lime-500/10 border border-lime-500/20 p-3">
                  <div className="text-[11px] text-lime-300">Accuracy</div>
                  <div className="mt-1 text-[13px] font-semibold text-white">98% disease</div>
                </div>
                <div className="rounded-xl bg-amber-500/10 border border-amber-500/20 p-3">
                  <div className="text-[11px] text-amber-300">Coverage</div>
                  <div className="mt-1 text-[13px] font-semibold text-white">300+ APMC</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* DOMAIN ARCH */}
      <div className="mt-12 rounded-3xl border border-white/[0.08] bg-white/[0.02] p-6 sm:p-8">
        <h2 className="font-display text-xl font-semibold text-white">{p.archTitle}</h2>
        <p className="mt-2 max-w-2xl text-[13px] text-zinc-500">{p.archSub}</p>
        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          {p.cols.map((col) => (
            <div key={col.host} className="group relative rounded-2xl border border-white/[0.08] bg-black/30 p-5 transition hover:border-emerald-500/30">
              <div className="font-mono text-[11px] text-emerald-400/90">{col.host}</div>
              <div className="mt-1 text-sm font-semibold text-white">{col.role}</div>
              <div className={`mt-2 inline-flex rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${col.status === "Live" || col.status === "लाइव्ह" ? "bg-[#D6FF3A] text-black" : col.status === "Next" || col.status === "पुढे" ? "bg-amber-500/20 text-amber-300" : "bg-white/10 text-zinc-400"}`}>{col.status}</div>
              <ul className="mt-4 space-y-1.5 text-[12.5px] text-zinc-400">{col.items.map((i) => <li key={i}>· {i}</li>)}</ul>
            </div>
          ))}
        </div>
      </div>

      {/* SURFACES */}
      <div className="mt-14 space-y-6">
        <h2 className="font-display text-2xl font-semibold text-white">{p.surfacesTitle}</h2>
        {products.map((prod: any) => (
          <article key={prod.id} className="group overflow-hidden rounded-3xl border border-white/[0.07] bg-white/[0.025] p-0">
            <div className="grid lg:grid-cols-12">
              <div className="p-6 sm:p-8 lg:col-span-7">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-display text-xl font-semibold text-white">{prod.name}</h3>
                  <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${prod.badge === "Live" || prod.badge === "लाइव्ह" ? "bg-[#D6FF3A] text-black" : "bg-white/10 text-zinc-400"}`}>{prod.badge}</span>
                </div>
                <p className="mt-1 font-mono text-[11px] text-zinc-600">{prod.host}</p>
                <p className="mt-3 max-w-2xl text-[14px] leading-relaxed text-zinc-400">{prod.summary}</p>
                <ul className="mt-4 grid gap-2 sm:grid-cols-2">
                  {prod.points.map((pt: string) => (
                    <li key={pt} className="rounded-xl border border-white/[0.05] bg-black/20 px-3 py-2.5 text-[12.5px] text-zinc-300">✓ {pt}</li>
                  ))}
                </ul>
                <div className="mt-5">
                  {prod.id === "chat" && <a href={CHAT_URL} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-emerald-400 hover:text-emerald-300">{p.openChat}</a>}
                  {prod.id === "dashboard" && <a href={DASHBOARD_URL} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-zinc-400">{p.dashSoon}</a>}
                </div>
              </div>
              <div className="relative bg-gradient-to-br from-emerald-500/[0.08] to-lime-500/[0.05] p-6 lg:col-span-5 flex items-center">
                <div className="w-full rounded-2xl bg-black/60 border border-white/[0.06] p-4 h-[160px] flex items-center justify-center text-[11px] text-zinc-600">
                  {prod.id === "chat" ? "💬 Chat UI Preview · Premium Cards · Voice Input" : prod.id === "dashboard" ? "📊 Dashboard Preview · Field OS · Vision/Soil" : "🏭 Factory Preview · Training Metrics · Observability"}
                </div>
              </div>
            </div>
          </article>
        ))}
      </div>

      {/* CAPABILITIES */}
      <div className="mt-14">
        <h2 className="font-display text-2xl font-semibold text-white">{p.capTitle}</h2>
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f: any) => (
            <div key={f.title} className="glass glass-hover rounded-2xl p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/10 text-lg ring-1 ring-emerald-500/20">{f.icon}</div>
              <div className="mt-3 text-sm font-semibold text-zinc-100">{f.title}</div>
              <p className="mt-1 text-[12.5px] leading-relaxed text-zinc-500">{f.body}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-14 rounded-3xl border border-emerald-500/20 bg-gradient-to-br from-emerald-500/[0.08] to-lime-500/[0.04] p-8 text-center">
        <h2 className="font-display text-2xl font-semibold text-white">{p.tryTitle}</h2>
        <p className="mx-auto mt-2 max-w-md text-sm text-zinc-400">{p.trySub}</p>
        <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <PrimaryCTA label={h.ctaChat || t.home.ctaChat} />
          <SecondaryCTA label={p.dashSoon.replace(" →","")} />
        </div>
      </div>
    </div>
  );
}
