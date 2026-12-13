import { useCallback, useEffect, useState } from "react";
import { Nav } from "./components/Nav";
import { Footer } from "./components/Footer";
import { Home } from "./pages/Home";
import { Product } from "./pages/Product";
import { Research } from "./pages/Research";
import { Blog } from "./pages/Blog";
import { Releases } from "./pages/Releases";
import { About } from "./pages/About";
import type { PageId } from "./data/content";
import { NAV } from "./data/content";
import { LanguageProvider } from "./i18n/context";

function parseLocation(): { page: PageId; slug: string | null } {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  if (path === "/" || path === "") return { page: "home", slug: null };
  if (path === "/product") return { page: "product", slug: null };
  if (path === "/research") return { page: "research", slug: null };
  if (path === "/releases") return { page: "releases", slug: null };
  if (path === "/about") return { page: "about", slug: null };
  if (path === "/blog") return { page: "blog", slug: null };
  const blogMatch = path.match(/^\/blog\/([^/]+)$/);
  if (blogMatch) return { page: "blog", slug: blogMatch[1]! };
  return { page: "home", slug: null };
}
function pathFor(page: PageId, slug?: string) {
  if (page === "home") return "/";
  if (page === "blog" && slug) return `/blog/${slug}`;
  const item = NAV.find((n) => n.id === page);
  return item?.path || "/";
}
function Shell() {
  const [page, setPage] = useState<PageId>(() => parseLocation().page);
  const [slug, setSlug] = useState<string | null>(() => parseLocation().slug);
  useEffect(() => {
    const onPop = () => {
      const loc = parseLocation();
      setPage(loc.page); setSlug(loc.slug);
      window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const navigate = useCallback((id: PageId, nextSlug?: string) => {
    const path = pathFor(id, nextSlug);
    if (window.location.pathname !== path) window.history.pushState({}, "", path);
    setPage(id); setSlug(nextSlug || null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);
  return (
    <div className="site-bg flex min-h-screen flex-col text-[#0F1714] w-full max-w-[100vw] overflow-x-hidden">
      <Nav page={page} onNavigate={navigate} />
      <main className="flex-1 relative z-10 w-full max-w-[100vw] overflow-x-hidden pt-[56px] sm:pt-[66px]">
        {page === "home" && <Home onNavigate={navigate} />}
        {page === "product" && <Product />}
        {page === "research" && <Research />}
        {page === "blog" && <Blog slug={slug} onNavigate={navigate} />}
        {page === "releases" && <Releases />}
        {page === "about" && <About />}
      </main>
      <Footer onNavigate={navigate} />
    </div>
  );

}
export default function App() {
  return <LanguageProvider><Shell /></LanguageProvider>;
}
