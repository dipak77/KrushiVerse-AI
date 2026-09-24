import type { SearchImage } from "../types";
import { safeWebUrl } from "../lib/responseLanguage";

/** Search references have no diagnosis, symptom stage, or reuse-license guarantee. */
export function SearchImageGallery({ images, language }: { images: SearchImage[]; language: string }) {
  const valid = images.filter((item) => safeWebUrl(item.image_url) && safeWebUrl(item.url));
  if (!valid.length) return null;
  const title =
    language === "hi" ? "वेब से संदर्भ चित्र" : language === "mr" ? "वेबवरील संदर्भ चित्रे" : "Image search references";
  const note =
    language === "hi"
      ? "ये खोज परिणाम हैं। इनसे फसल का निदान या उपयोग का अधिकार प्रमाणित नहीं होता।"
      : language === "mr"
        ? "हे शोध परिणाम आहेत. यामुळे पीक निदान किंवा वापराचे हक्क सिद्ध होत नाहीत."
        : "Search results do not establish a crop diagnosis or permission to reuse an image.";
  return (
    <section className="premium-card grain-subtle relative overflow-hidden rounded-2xl p-4 sm:p-5">
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-white/[0.02] via-transparent to-emerald-500/[0.02]" />
      <div className="relative">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-lg border border-white/[0.06] bg-white/[0.04] text-[12px] backdrop-blur-xl">🖼️</span>
          <h4 className="text-[13px] font-bold tracking-tight text-white">{title}</h4>
          <span className="ml-auto rounded-full border border-white/[0.06] bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] text-zinc-500">{valid.length} refs</span>
        </div>
        <p className="mt-2 rounded-xl border border-amber-500/10 bg-amber-500/5 px-3 py-2 text-[11px] leading-relaxed text-zinc-400 backdrop-blur-xl">{note}</p>
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {valid.map((item, index) => {
            const href = safeWebUrl(item.image_url) || "";
            const link = safeWebUrl(item.url) || "";
            let host = "";
            try {
              host = link ? new URL(link).hostname.replace(/^www\./, "") : "";
            } catch {
              host = "web";
            }
            return (
              <a
                key={item.source_id || index}
                href={link}
                target="_blank"
                rel="noopener noreferrer"
                className="group relative flex flex-col overflow-hidden rounded-2xl border border-white/[0.06] bg-white/[0.03] backdrop-blur-xl transition hover:border-emerald-500/20 hover:bg-white/[0.05] hover:shadow-[0_8px_24px_-12px_rgba(0,201,80,0.18)]"
              >
                <div className="relative h-36 w-full overflow-hidden bg-black/30">
                  {/* Premium gradient + emoji placeholder — visible behind image, never broken */}
                  <div className="art-placeholder absolute inset-0 flex items-center justify-center">
                    <span className="relative z-10 text-3xl opacity-90">🌿</span>
                    <span className="absolute bottom-2 left-2 rounded-full border border-white/10 bg-black/40 px-2 py-0.5 font-mono text-[9px] text-white/70 backdrop-blur-md">
                      {host || "image"}
                    </span>
                  </div>
                  {/* eslint-disable-next-line jsx-a11y/alt-text */}
                  <img
                    src={href}
                    alt={item.title || title}
                    loading="lazy"
                    referrerPolicy="no-referrer"
                    className="relative z-10 h-36 w-full object-cover transition duration-500 group-hover:scale-[1.02]"
                    onError={(e) => {
                      (e.currentTarget as HTMLImageElement).style.display = "none";
                    }}
                  />
                </div>
                <span className="line-clamp-2 p-2.5 text-[12px] font-medium leading-snug text-zinc-200 group-hover:text-white">
                  {item.title || host}
                </span>
                <span className="px-2.5 pb-2.5 font-mono text-[10px] text-zinc-500 truncate">↗ {host}</span>
              </a>
            );
          })}
        </div>
        {/* Skeleton placeholder hint when fewer results */}
        {valid.length < 3 && (
          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 opacity-60">
            {Array.from({ length: Math.max(0, 3 - valid.length) }).map((_, i) => (
              <div key={`sk-${i}`} className="rounded-2xl border border-white/[0.04] bg-white/[0.02] p-3">
                <div className="skeleton h-20 w-full rounded-xl" />
                <div className="skeleton mt-2 h-3 w-3/4 rounded-full" />
                <div className="skeleton mt-1.5 h-2 w-1/2 rounded-full" />
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
