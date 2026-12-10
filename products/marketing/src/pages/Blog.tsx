import { useState } from "react";
import { BLOG_POSTS } from "../data/content";
import type { PageId } from "../data/content";
import { useI18n } from "../i18n/context";
import { PrimaryCTA } from "../components/CTA";

function renderBody(md: string) {
  return md.trim().split(/\n\n+/).map((block, i) => {
    if (block.startsWith("**") && block.endsWith("**") && !block.includes("\n")) {
      return (
        <h2 key={i} className="mt-8 mb-4 font-display text-2xl font-bold tracking-tight text-[#0F1714] border-b border-[#E2E7DC] pb-2">
          {block.replace(/\*\*/g, "")}
        </h2>
      );
    }
    if (block.startsWith("- ")) {
      const items = block.split("\n").filter((l) => l.startsWith("- "));
      return (
        <ul key={i} className="mb-5 list-none space-y-2 pl-1 text-[15.5px] text-[#3B4A42]">
          {items.map((it, idx) => (
            <li key={idx} className="flex items-start gap-2.5">
              <span className="mt-1 text-[#0B6B45] font-bold text-sm">✓</span>
              <span>{formatInline(it.replace(/^- /, ""))}</span>
            </li>
          ))}
        </ul>
      );
    }
    if (/^\d+\./.test(block)) {
      const items = block.split("\n").filter((l) => /^\d+\./.test(l));
      return (
        <ol key={i} className="mb-5 list-decimal space-y-2 pl-5 text-[15.5px] text-[#3B4A42]">
          {items.map((it, idx) => (
            <li key={idx} className="leading-relaxed">
              {formatInline(it.replace(/^\d+\.\s*/, ""))}
            </li>
          ))}
        </ol>
      );
    }
    return (
      <p key={i} className="mb-5 text-[15.5px] leading-relaxed text-[#3B4A42]">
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
        <strong key={i} className="font-bold text-[#0F1714]">
          {p.slice(2, -2)}
        </strong>
      );
    }
    return <span key={i}>{p}</span>;
  });
}

function estimateReadMins(body: string): number {
  const words = body.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(2, Math.ceil(words / 160));
}

export function Blog({ slug, onNavigate }: { slug?: string | null; onNavigate: (id: PageId, slug?: string) => void }) {
  const post = slug ? BLOG_POSTS.find((p) => p.slug === slug) : null;
  const { t, lang } = useI18n();
  const isMr = lang === "mr";
  const isHi = lang === "hi";

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedTag, setSelectedTag] = useState("All");
  const [copiedSlug, setCopiedSlug] = useState(false);

  const tags = ["All", "Product", "Engineering", "Roadmap"];

  const filteredPosts = BLOG_POSTS.filter((p) => {
    const matchesTag = selectedTag === "All" || p.tag.toLowerCase() === selectedTag.toLowerCase();
    const matchesSearch =
      searchQuery.trim() === "" ||
      p.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      p.excerpt.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesTag && matchesSearch;
  });

  if (post) {
    return (
      <div className="relative min-h-screen bg-[#FAFBF8] font-sans antialiased overflow-hidden py-12 sm:py-16">
        <article className="relative z-10 mx-auto max-w-3xl px-4 sm:px-6">
          <div className="flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => onNavigate("blog")}
              className="inline-flex items-center gap-2 rounded-full border border-[#DCE2D5] bg-white px-4 py-2 text-[13px] font-bold text-[#3E4D45] shadow-sm hover:border-[#0B6B45]/45 hover:text-[#0F1714] transition"
            >
              ← {t.blogPage.allPosts}
            </button>
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(window.location.href);
                setCopiedSlug(true);
                setTimeout(() => setCopiedSlug(false), 2000);
              }}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#DCE2D5] bg-white px-3.5 py-2 font-mono text-[11.5px] text-[#3E4D45] shadow-sm hover:border-[#0B6B45]/45 hover:text-[#0F1714] transition"
            >
              <span>{copiedSlug ? "✓ Link Copied" : "🔗 Share"}</span>
            </button>
          </div>

          <div className="mt-8 card-luxury p-6 sm:p-10">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="badge-pill-emerald text-[11px] font-bold">{post.tag}</span>
              <span className="font-mono text-[12px] text-[#66756D]">{post.date}</span>
              <span className="text-[#C8D1BE]">·</span>
              <span className="font-mono text-[12px] text-[#4E5E56]">{estimateReadMins(post.body)} min read</span>
            </div>

            <h1 className="mt-4 font-display text-3xl sm:text-4xl font-extrabold tracking-tight text-[#0F1714] leading-tight">
              {post.title}
            </h1>

            <p className="mt-4 text-[16px] leading-relaxed text-[#415149] italic border-l-2 border-[#0B6B45] pl-4 py-1">
              {post.excerpt}
            </p>

            <div className="mt-8 pt-8 border-t border-[#E2E7DC] prose-kv">
              {renderBody(post.body)}
            </div>

            {/* Author / DipTech Card */}
            <div className="mt-10 card-luxury-inner flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="h-12 w-12 rounded-xl bg-gradient-to-br from-[#0B6B45] to-emerald-500 text-white flex items-center justify-center text-xl shadow-sm">
                  🌾
                </div>
                <div>
                  <div className="font-display text-[14px] font-bold text-[#0F1714]">DipTech AI Engineering</div>
                  <div className="text-[12px] text-[#0B6B45] font-medium">Pune, Maharashtra · Bharat</div>
                </div>
              </div>
              <PrimaryCTA label={t.home.ctaChat} className="text-[12px] px-5 py-2.5" />
            </div>
          </div>
        </article>
      </div>
    );
  }

  return (
    <div className="relative min-h-screen bg-[#FAFBF8] font-sans antialiased overflow-hidden py-12 sm:py-16">
      <div className="relative z-10 mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8">
        {/* ═══ HERO SECTION ═══ */}
        <div className="mx-auto max-w-4xl text-center fade-in">
          <div className="page-header-eyebrow">
            <span className="h-2 w-2 rounded-full bg-[#0B6B45] animate-pulse" />
            <span>{t.blogPage.eyebrow}</span>
          </div>

          <h1 className="mt-4 page-header-title">
            <span className="gradient-text-luxury">{t.blogPage.title}</span>
          </h1>

          <p className="page-header-sub mx-auto">
            {t.blogPage.sub}
          </p>
        </div>

        {/* ═══ SEARCH & FILTER CONTROLS ═══ */}
        <div className="mt-10 mx-auto max-w-3xl flex flex-col sm:flex-row items-center justify-between gap-4">
          {/* Tag Pills */}
          <div className="w-full sm:w-auto overflow-x-auto no-scrollbar pb-1">
            <div className="inline-flex rounded-full border border-[#DCE2D5] bg-white p-1.5 shadow-sm shrink-0">
              {tags.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  onClick={() => setSelectedTag(tag)}
                  className={`rounded-full px-3.5 sm:px-4 py-1.5 text-[11.5px] sm:text-[12px] font-bold transition-all duration-300 shrink-0 whitespace-nowrap ${
                    selectedTag === tag
                      ? "bg-gradient-to-r from-[#0F1714] via-[#132A20] to-[#0B6B45] text-white shadow-[0_6px_18px_-6px_rgba(11,107,69,0.45)]"
                      : "text-[#415149] hover:text-[#0F1714] hover:bg-[#F2F5EE]"
                  }`}
                >
                  {tag}
                </button>
              ))}
            </div>
          </div>

          {/* Search Input */}
          <div className="relative w-full sm:w-64">
            <input
              type="text"
              placeholder={isMr ? "लेख शोधा..." : isHi ? "लेख खोजें..." : "Search articles..."}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full rounded-full border border-[#DCE2D5] bg-white px-4 py-2 text-[13px] text-[#0F1714] placeholder-[#66756D] shadow-sm focus:border-[#0B6B45] focus:outline-none"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery("")}
                className="absolute right-3 top-2.5 text-xs text-[#66756D] hover:text-[#0F1714]"
              >
                ✕
              </button>
            )}
          </div>
        </div>

        {/* ═══ FEATURED LEAD POST (WHEN UNFILTERED) ═══ */}
        {selectedTag === "All" && !searchQuery.trim() && filteredPosts[0] && (
          <button
            type="button"
            onClick={() => onNavigate("blog", filteredPosts[0]!.slug)}
            className="mt-10 w-full card-luxury p-6 sm:p-9 text-left border-[#C6E0D0] bg-gradient-to-br from-[#FFFFFF] to-[#EFF7F2] group block"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <span className="badge-pill-lime text-[10px] uppercase tracking-wider">Featured</span>
                <span className="badge-pill-emerald text-[11px] font-bold">{filteredPosts[0]!.tag}</span>
              </div>
              <span className="font-mono text-[11.5px] text-[#66756D]">{filteredPosts[0]!.date} · {estimateReadMins(filteredPosts[0]!.body)} min read</span>
            </div>
            <h2 className="mt-4 font-display text-2xl sm:text-3xl font-extrabold gradient-text-luxury transition leading-tight">
              {filteredPosts[0]!.title}
            </h2>
            <p className="mt-3 max-w-3xl text-[15px] leading-relaxed text-[#3E4D45]">
              {filteredPosts[0]!.excerpt}
            </p>
            <div className="mt-5 inline-flex items-center gap-1.5 text-[13px] font-bold text-[#0B6B45]">
              <span>{t.blogPage.read}</span>
              <span className="transition-transform group-hover:translate-x-1">→</span>
            </div>
          </button>
        )}

        {/* ═══ POSTS GRID ═══ */}
        <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {(selectedTag === "All" && !searchQuery.trim() ? filteredPosts.slice(1) : filteredPosts).map((p) => (
            <button
              key={p.slug}
              type="button"
              onClick={() => onNavigate("blog", p.slug)}
              className="card-luxury p-6 sm:p-7 text-left flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="badge-pill-emerald text-[11px] font-bold">{p.tag}</span>
                  <span className="font-mono text-[11px] text-[#66756D]">{p.date}</span>
                </div>

                <h2 className="mt-4 font-display text-xl font-bold text-[#0F1714] group-hover:text-[#0B6B45] transition leading-snug">
                  {p.title}
                </h2>

                <p className="mt-3 text-[13.5px] leading-relaxed text-[#415149] line-clamp-3">
                  {p.excerpt}
                </p>
              </div>

              <div className="mt-6 pt-4 border-t border-[#E5EAE0] flex items-center justify-between">
                <span className="text-[12px] font-bold text-[#0B6B45] flex items-center gap-1">
                  {t.blogPage.read}
                  <span className="transition-transform group-hover:translate-x-1">→</span>
                </span>
                <span className="font-mono text-[11px] text-[#66756D]">{estimateReadMins(p.body)} min read</span>
              </div>
            </button>
          ))}
        </div>

        {filteredPosts.length === 0 && (
          <div className="mt-12 card-luxury p-12 text-center">
            <p className="text-[#415149]">
              {isMr ? "कोणतेही लेख आढळले नाहीत." : isHi ? "कोई लेख नहीं मिला।" : "No articles match your search."}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
