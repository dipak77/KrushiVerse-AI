import { BLOG_POSTS } from "../data/content";
import type { PageId } from "../data/content";
import { useI18n } from "../i18n/context";

function renderBody(md: string) {
  return md.trim().split(/\n\n+/).map((block, i) => {
    if (block.startsWith("**") && block.endsWith("**") && !block.includes("\n")) {
      return <h2 key={i} className="mt-8 mb-3 font-display text-xl font-semibold text-white">{block.replace(/\*\*/g,"")}</h2>;
    }
    if (block.startsWith("- ")) {
      const items = block.split("\n").filter((l) => l.startsWith("- "));
      return <ul key={i} className="mb-4 list-disc space-y-1.5 pl-5 text-[15px] text-zinc-400">{items.map((it) => <li key={it}>{formatInline(it.replace(/^- /,""))}</li>)}</ul>;
    }
    if (/^\d+\./.test(block)) {
      const items = block.split("\n").filter((l) => /^\d+\./.test(l));
      return <ol key={i} className="mb-4 list-decimal space-y-1.5 pl-5 text-[15px] text-zinc-400">{items.map((it) => <li key={it}>{formatInline(it.replace(/^\d+\.\s*/,""))}</li>)}</ol>;
    }
    return <p key={i} className="mb-4 text-[15px] leading-relaxed text-zinc-400">{formatInline(block)}</p>;
  });
}
function formatInline(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={i} className="font-semibold text-zinc-100">{p.slice(2,-2)}</strong>;
    return <span key={i}>{p}</span>;
  });
}

export function Blog({ slug, onNavigate }: { slug?: string | null; onNavigate: (id: PageId, slug?: string) => void }) {
  const post = slug ? BLOG_POSTS.find((p) => p.slug === slug) : null;
  const { t } = useI18n();

  if (post) {
    return (
      <article className="fade-in mx-auto max-w-3xl px-4 py-12 sm:px-6 sm:py-16">
        <button type="button" onClick={() => onNavigate("blog")} className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-[13px] font-medium text-zinc-400 hover:text-white">← {t.blogPage.allPosts}</button>
        <div className="mt-8 overflow-hidden rounded-[2rem] border border-white/[0.06] bg-white/[0.02]">
          <div className="h-48 bg-gradient-to-br from-emerald-500/20 via-lime-500/10 to-amber-500/10 flex items-center justify-center text-4xl">📝</div>
          <div className="p-8">
            <div className="flex items-center gap-2 text-[12px] text-zinc-600"><span className="rounded-full bg-emerald-500/15 px-2.5 py-1 text-emerald-400">{post.tag}</span><span className="font-mono">{post.date}</span><span>· 5 min read</span></div>
            <h1 className="mt-4 font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">{post.title}</h1>
            <p className="mt-4 text-[16px] leading-relaxed text-zinc-500">{post.excerpt}</p>
            <div className="prose-kv mt-8 border-t border-white/[0.06] pt-8">{renderBody(post.body)}</div>
          </div>
        </div>
      </article>
    );
  }

  return (
    <div className="fade-in mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-xl">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">{t.blogPage.eyebrow}</p>
          <h1 className="mt-2 font-display text-4xl font-semibold text-white">{t.blogPage.title}</h1>
          <p className="mt-3 text-[15px] text-zinc-500">{t.blogPage.sub}</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="rounded-full border border-white/10 bg-white/[0.03] px-4 py-2 text-[13px] text-zinc-400">🔍 Search posts...</div>
          <div className="hidden sm:flex gap-1.5">
            {["All","Architecture","Roadmap","Engineering"].map((cat) => (
              <span key={cat} className={`rounded-full px-3 py-1.5 text-[11px] font-semibold ${cat==="All" ? "bg-[#D6FF3A] text-black" : "bg-white/[0.06] text-zinc-400"}`}>{cat}</span>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-10 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {BLOG_POSTS.map((p) => (
          <button key={p.slug} type="button" onClick={() => onNavigate("blog", p.slug)} className="group flex flex-col overflow-hidden rounded-3xl border border-white/[0.07] bg-white/[0.025] text-left transition hover:-translate-y-1 hover:border-emerald-500/30">
            <div className="h-36 bg-gradient-to-br from-emerald-500/15 to-lime-500/10 flex items-center justify-center text-3xl group-hover:from-emerald-500/25 group-hover:to-lime-500/15 transition">🌾</div>
            <div className="p-6 flex-1 flex flex-col">
              <div className="flex items-center gap-2 text-[11px] text-zinc-600"><span className="text-emerald-400/90">{p.tag}</span><span>·</span><span className="font-mono">{p.date}</span></div>
              <h2 className="mt-3 font-display text-[18px] font-semibold leading-tight text-white group-hover:text-emerald-100">{p.title}</h2>
              <p className="mt-2 flex-1 text-[13px] leading-relaxed text-zinc-500 line-clamp-3">{p.excerpt}</p>
              <span className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-emerald-400">{t.blogPage.read} <span className="transition group-hover:translate-x-0.5">→</span></span>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}
