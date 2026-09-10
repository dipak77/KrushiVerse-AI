import type { SearchImage } from "../types";
import { safeWebUrl } from "../lib/responseLanguage";

/** Search references have no diagnosis, symptom stage, or reuse-license guarantee. */
export function SearchImageGallery({ images, language }: { images: SearchImage[]; language: string }) {
  const valid = images.filter(item => safeWebUrl(item.image_url) && safeWebUrl(item.url));
  if (!valid.length) return null;
  const title = language === "hi" ? "वेब से संदर्भ चित्र" : language === "mr" ? "वेबवरील संदर्भ चित्रे" : "Image search references";
  const note = language === "hi" ? "ये खोज परिणाम हैं। इनसे फसल का निदान या उपयोग का अधिकार प्रमाणित नहीं होता।" : language === "mr" ? "हे शोध परिणाम आहेत. यामुळे पीक निदान किंवा वापराचे हक्क सिद्ध होत नाहीत." : "Search results do not establish a crop diagnosis or permission to reuse an image.";
  return <section className="border-t border-white/10 py-4">
    <h4 className="text-sm font-semibold">{title}</h4>
    <p className="mt-1 text-xs text-zinc-400">{note}</p>
    <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
      {valid.map((item, index) => <a key={item.source_id || index} href={safeWebUrl(item.url)} target="_blank" rel="noopener noreferrer" className="overflow-hidden rounded-lg border border-white/10">
        <img src={safeWebUrl(item.image_url)} alt={item.title || title} loading="lazy" referrerPolicy="no-referrer" className="h-36 w-full object-cover" />
        <span className="block p-2 text-xs">{item.title || new URL(item.url).hostname}</span>
      </a>)}
    </div>
  </section>;
}
