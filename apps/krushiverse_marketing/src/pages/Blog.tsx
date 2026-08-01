import { BLOG_POSTS } from "../data/content";
import type { PageId } from "../data/content";
import { useI18n } from "../i18n/context";

function renderBody(md: string) {
  // Minimal markdown-ish: paragraphs + **bold** + bullets
  return md
    .trim()
    .split(/\n\n+/)
    .map((block, i) => {
      if (block.startsWith("**") && block.endsWith("**") && !block.includes("\n")) {
        return (
          <h2 key={i} className="mt-8 mb-3 font-display text-xl font-semibold text-white">
            {block.replace(/\*\*/g, "")}
          </h2>
        );
      }
      if (block.startsWith("- ")) {
        const items = block.split("\n").filter((l) => l.startsWith("- "));
        return (
          <ul key={i} className="mb-4 list-disc space-y-1.5 pl-5 text-[15px] text-zinc-400">
            {items.map((it) => (
              <li key={it}>{formatInline(it.replace(/^- /, ""))}</li>
            ))}
          </ul>
        );
      }
      if (/^\d+\./.test(block)) {
        const items = block.split("\n").filter((l) => /^\d+\./.test(l));
        return (
          <ol key={i} className="mb-4 list-decimal space-y-1.5 pl-5 text-[15px] text-zinc-400">
            {items.map((it) => (
              <li key={it}>{formatInline(it.replace(/^\d+\.\s*/, ""))}</li>
            ))}
          </ol>
        );
      }
      return (
        <p key={i} className="mb-4 text-[15px] leading-relaxed text-zinc-400">
          {formatInline(block)}
        </p>
      );
    });
}

function formatInline(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) {
      return (
        <strong key={i} className="font-semibold text-zinc-100">
          {p.slice(2, -2)}
        </strong>
      );
    }
    return <span key={i}>{p}</span>;
  });
}

export function Blog({
  slug,
  onNavigate,
}: {
  slug?: string | null;
  onNavigate: (id: PageId, slug?: string) => void;
}) {
  const post = slug ? BLOG_POSTS.find((p) => p.slug === slug) : null;

  const { t } = useI18n();

  if (post) {
    return (
      <article className="fade-in mx-auto max-w-2xl px-4 py-12 sm:px-6 sm:py-16">
        <button
          type="button"
          onClick={() => onNavigate("blog")}
          className="text-[13px] font-medium text-zinc-500 hover:text-emerald-300"
        >
          {t.blogPage.allPosts}
        </button>
        <div className="mt-6 flex items-center gap-2 text-[12px] text-zinc-600">
          <span className="rounded-full bg-emerald-500/12 px-2 py-0.5 text-emerald-400">{post.tag}</span>
          <span className="font-mono">{post.date}</span>
        </div>
        <h1 className="mt-3 font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">
          {post.title}
        </h1>
        <p className="mt-4 text-[15px] leading-relaxed text-zinc-500">{post.excerpt}</p>
        <div className="prose-kv mt-8 border-t border-white/[0.06] pt-8">{renderBody(post.body)}</div>
      </article>
    );
  }

  return (
    <div className="fade-in mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="max-w-xl">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400/90">
          {t.blogPage.eyebrow}
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-white sm:text-4xl">
          {t.blogPage.title}
        </h1>
        <p className="mt-3 text-[14px] text-zinc-500">{t.blogPage.sub}</p>
      </div>

      <div className="mt-10 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {BLOG_POSTS.map((p) => (
          <button
            key={p.slug}
            type="button"
            onClick={() => onNavigate("blog", p.slug)}
            className="flex flex-col rounded-3xl border border-white/[0.07] bg-white/[0.025] p-5 text-left transition hover:border-emerald-500/30 sm:p-6"
          >
            <div className="flex items-center gap-2 text-[11px] text-zinc-600">
              <span className="text-emerald-400/90">{p.tag}</span>
              <span>·</span>
              <span className="font-mono">{p.date}</span>
            </div>
            <h2 className="mt-3 font-display text-lg font-semibold text-white">{p.title}</h2>
            <p className="mt-2 flex-1 text-[13px] leading-relaxed text-zinc-500">{p.excerpt}</p>
            <span className="mt-4 text-sm font-semibold text-emerald-400">{t.blogPage.read}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
