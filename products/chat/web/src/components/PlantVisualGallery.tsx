import { useMemo, useState } from "react";
import type { CropHealthStage, PlantVisualImage } from "../types";
import { cn } from "../lib/cn";
import { safeWebUrl } from "../lib/responseLanguage";

function safePlantMediaUrl(raw?: string): string {
  const s = String(raw || "").trim();
  if (!s) return "";
  if (s.startsWith("/") && !s.startsWith("//")) return s;
  return safeWebUrl(s) || "";
}

interface PlantVisualGalleryProps {
  images?: PlantVisualImage[];
  stages?: CropHealthStage[];
  title?: string;
  summary?: string;
  language?: string;
  onActionClick?: (action: string) => void;
}

function parseSigns(image: PlantVisualImage): string[] {
  if (image.signs) {
    if (Array.isArray(image.signs) && image.signs.length > 0) return image.signs as string[];
    if (typeof image.signs === "string" && (image.signs as string).trim().length > 3) {
      return (image.signs as string).split(/[,•;\n]/).map((s) => s.trim()).filter((s) => s.length > 3);
    }
  }
  if (!image.symptoms) return [];
  return image.symptoms
    .split(/[,•;\n]/)
    .map((s) => s.trim())
    .filter((s) => s.length > 3);
}

function isIllustrationImage(img: PlantVisualImage): boolean {
  return img.evidence === "illustration" || /illustrative|illustration|krushiverse/i.test(img.credit || "") || /\.svg(?:\?|$)/i.test(img.url);
}

function confidenceLabel(conf?: number, isIllustration?: boolean, lang?: string): string {
  const isEn = lang === "en";
  const isHi = lang === "hi";
  if (isIllustration) return isEn ? "ILLUSTRATIVE REFERENCE" : isHi ? "सांकेतिक संदर्भ" : "प्रातिनिधिक संदर्भ";
  if (conf == null) return isEn ? "REFERENCE ONLY" : isHi ? "केवल संदर्भ" : "संदर्भासाठी";
  if (conf >= 0.85) return isEn ? "HIGH CONFIDENCE" : isHi ? "उच्च विश्वास" : "उच्च विश्वास";
  if (conf >= 0.60) return isEn ? "MEDIUM — Verify" : isHi ? "मध्यम — पुष्टि करें" : "मध्यम — पडताळणी करा";
  return isEn ? "LOW — Photo needed" : isHi ? "कम — फोटो आवश्यक" : "कमी — फोटो आवश्यक";
}

function protocolLabel(isVerified: boolean, lang: string): string {
  const isEn = lang === "en";
  const isHi = lang === "hi";
  return isVerified
    ? (isEn ? "ICAR / SAU Research Protocol" : isHi ? "ICAR / कृषि विश्वविद्यालय शिफारिश" : "ICAR / कृषी विद्यापीठ शिफारस")
    : (isEn ? "Illustrative Reference - Not Diagnostic" : isHi ? "सांकेतिक संदर्भ - निदान नहीं" : "प्रातिनिधिक संदर्भ - निदान नाही");
}

function scrollToSection(action: string) {
  const act = String(action || "").toLowerCase();
  const direct = document.getElementById(`section-${act}`) || document.getElementById(act);
  if (direct) {
    direct.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  // Resilient fallback query selectors for all module IDs
  const selectorMap: Record<string, string> = {
    management: "#section-management_options, #section-treatment_plan, [id*='management'], [id*='treatment']",
    prevention: "#section-prevention_guidelines, #section-safety_notice, [id*='prevention'], [id*='safety']",
    ipm: "#section-ipm_measures, #section-management_options, [id*='ipm']",
  };
  const selector = selectorMap[act] || `[id*="${act}"]`;
  const el = document.querySelector(selector);
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function PlantVisualGallery({
  images = [],
  stages = [],
  title = "पीक आरोग्य व कीड-रोग दृश्य तुलना (Visual Comparison)",
  summary,
  language = "mr",
  onActionClick,
}: PlantVisualGalleryProps) {
  const [selectedImage, setSelectedImage] = useState<PlantVisualImage | null>(null);
  const [sliderPos, setSliderPos] = useState<number>(50);
  const isEnglish = language === "en";
  const handleAction = (action: string) => {
    if (onActionClick) onActionClick(action);
    else scrollToSection(action);
  };

  // Collect all images from stages or images prop — merge stage signs into image
  const allImages: PlantVisualImage[] = useMemo(() => {
    const rawList: PlantVisualImage[] =
      images.length > 0
        ? images
        : stages
            .map((s) => {
              if (!s.image) return null;
              const merged: PlantVisualImage = { ...s.image };
              if (s.signs?.length && !merged.signs) merged.signs = s.signs;
              if (!merged.evidence && s.evidence) merged.evidence = s.evidence;
              return merged;
            })
            .filter((img): img is PlantVisualImage => Boolean(img));
    return rawList
      .map((img) => ({ ...img, url: safePlantMediaUrl(img.url) }))
      .filter((img) => Boolean(img.url));
  }, [images, stages]);

  const healthyImage = useMemo(
    () => allImages.find((img) => img.stage === "healthy_reference" || img.tag?.includes("निरोगी") || img.title?.includes("निरोगी") || img.title?.includes("Healthy")) || allImages[1] || allImages[0],
    [allImages]
  );

  const diseasedImage = useMemo(
    () => allImages.find((img) => img.stage !== "healthy_reference" && !img.title?.includes("निरोगी") && !img.title?.includes("Healthy")) || allImages[0],
    [allImages]
  );

  const hasBothForSlider = Boolean(healthyImage && diseasedImage && healthyImage.url !== diseasedImage.url);

  const hasIllustration = useMemo(() => allImages.some(isIllustrationImage), [allImages]);
  const primaryConfidence = useMemo(() => {
    const cands = allImages.map((img) => img.confidence).filter((v): v is number => typeof v === "number");
    return cands.length ? Math.max(...cands) : undefined;
  }, [allImages]);
  const isVerified = useMemo(() => allImages.some((img) => img.evidence === "field_photo" && !isIllustrationImage(img)), [allImages]);

  if (!allImages.length) return null;

  return (
    <section className="my-6 overflow-hidden rounded-xl border border-white/10 bg-[#090d12]/90 p-4 sm:p-5 shadow-2xl backdrop-blur-md" aria-labelledby="crop-visual-heading">
      {/* 1. Header with Badge & Title */}
      <div className="mb-5 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between border-b border-white/[0.08] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-2 w-2 rounded-full bg-[#D6FF3A] animate-pulse" />
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--theme-primary)]">
              {isEnglish ? "REFERENCE IMAGES (संदर्भ चित्रे)" : "संदर्भ चित्रे (Reference Images)"}
            </span>
          </div>
          <h4 id="crop-visual-heading" className="mt-1 text-[16px] font-bold text-white sm:text-[18px]">
            {title}
          </h4>
          {summary && <p className="mt-1 max-w-3xl text-[12px] leading-relaxed text-zinc-400">{summary}</p>}
          <p className="mt-1 text-[11px] leading-relaxed text-amber-200/80">{isEnglish ? "This is not a photo diagnosis — for comparison only" : "हा फोटो विश्लेषण नाही, संदर्भासाठी आहे"}</p>
        </div>
        <span className={`inline-flex self-start sm:self-auto items-center rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${hasIllustration || (primaryConfidence != null && primaryConfidence < 0.6) ? "border-amber-500/30 bg-amber-500/10 text-amber-300" : primaryConfidence != null && primaryConfidence >= 0.85 ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400" : "border-zinc-500/30 bg-zinc-500/10 text-zinc-300"}`}>
          {confidenceLabel(primaryConfidence, hasIllustration, language)}
        </span>
      </div>

      {/* 2. Interactive Healthy vs Diseased Comparison Slider (Reference UI Feature) */}
      {hasBothForSlider && (
        <div className="mb-6 rounded-xl border border-white/10 bg-[#05070a] p-4 sm:p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="text-base text-sky-400">⚖️</span>
              <h5 className="text-[13px] font-semibold text-white">
                {isEnglish ? "Healthy vs Diseased Comparison Slider" : "निरोगी विरुद्ध बाधित पीक तुलना स्लायडर"}
              </h5>
            </div>
            <span className="text-[11px] text-zinc-400 hidden sm:inline">
              {isEnglish ? "Drag the slider to compare side by side" : "दोन बाजूंची तुलना करण्यासाठी स्लायडर फिरवा"}
            </span>
          </div>

          <div className="relative h-[180px] sm:h-[210px] w-full overflow-hidden rounded-lg border border-white/15 bg-black select-none">
            {/* Left Image: Healthy */}
            <div className="absolute inset-0 h-full w-full">
              <img
                src={healthyImage.url}
                alt={healthyImage.title}
                className="h-full w-full object-cover"
                loading="lazy"
                referrerPolicy="no-referrer"
              />
              <div className="absolute top-2.5 left-2.5 z-10">
                <span className="flex items-center gap-1.5 rounded-full bg-emerald-600/90 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white shadow-lg backdrop-blur-sm">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-300 animate-pulse" />
                  {isEnglish ? "HEALTHY" : "निरोगी पीक"}
                </span>
              </div>
            </div>

            {/* Right Image: Diseased — clipped via clipPath on container, same width as healthy for alignment */}
            <div
              className="absolute inset-0 h-full w-full overflow-hidden"
              style={{ clipPath: `inset(0 ${100 - sliderPos}% 0 0)` }}
            >
              <img
                src={diseasedImage.url}
                alt={diseasedImage.title}
                className="h-full w-full object-cover"
                loading="lazy"
                referrerPolicy="no-referrer"
              />
              <div className="absolute top-2.5 right-2.5 z-10">
                <span className="flex items-center gap-1.5 rounded-full bg-amber-600/90 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white shadow-lg backdrop-blur-sm">
                  <span className="h-1.5 w-1.5 rounded-full bg-amber-300" />
                  {isEnglish ? "DISEASED / PEST" : "बाधित / कीड"}
                </span>
              </div>
            </div>

            {/* Slider Divider Line with Handle */}
            <div
              className="absolute inset-y-0 z-20 w-0.5 bg-white shadow-[0_0_12px_rgba(255,255,255,0.8)]"
              style={{ left: `${sliderPos}%` }}
            >
              <div className="absolute top-1/2 -left-3.5 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white bg-zinc-900 text-[11px] font-bold text-white shadow-xl cursor-ew-resize">
                ⟷
              </div>
            </div>

            {/* Native range input for accessibility & touch scrubbing */}
            <input
              type="range"
              min="0"
              max="100"
              value={sliderPos}
              onChange={(e) => setSliderPos(Number(e.target.value))}
              aria-label="Comparison slider"
              className="absolute inset-0 z-30 h-full w-full opacity-0 cursor-ew-resize"
            />
          </div>

          <p className="mt-2 text-center text-[11px] text-zinc-400">
            {isEnglish
              ? "Compare to visually identify healthy versus diseased plant and crop conditions"
              : "निरोगी आणि बाधित पिकाची लक्षणे दृश्य स्वरूपात अचूक ओळखण्यासाठी तुलना करा"}
          </p>
        </div>
      )}

      {/* 3. Visual Diagnosis Cards Grid */}
      <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
        {allImages.slice(0, 4).map((img, index) => {
          const isHealthy = img.stage === "healthy_reference" || img.title?.includes("निरोगी");
          const signs = parseSigns(img);

          return (
            <article
              key={img.id || index}
              className="flex flex-col justify-between rounded-xl border border-white/10 bg-[#0d1219]/90 p-3 sm:p-3.5 transition hover:border-[#D6FF3A]/30 hover:bg-[#121822]"
            >
              <div>
                {/* Card Top: Image Container with Badge */}
                <div className="relative h-32 sm:h-36 w-full overflow-hidden rounded-lg border border-white/10 bg-black">
                  <img
                    src={img.url}
                    alt={img.title}
                    className="h-full w-full object-cover transition duration-300 hover:scale-105"
                    loading="lazy"
                    referrerPolicy="no-referrer"
                  />
                  <div className="absolute top-2 right-2">
                    <span
                      className={cn(
                        "flex items-center gap-1 rounded-full px-2 py-0.5 text-[9.5px] font-bold uppercase tracking-wide text-white shadow-md backdrop-blur-sm",
                        isHealthy ? "bg-emerald-600/90" : "bg-amber-600/90"
                      )}
                    >
                      <span className={cn("h-1.5 w-1.5 rounded-full", isHealthy ? "bg-emerald-300" : "bg-amber-300")} />
                      {isHealthy ? (isEnglish ? "Healthy" : "निरोगी संदर्भ") : (isEnglish ? "Symptom" : "लक्षण दृश्य")}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => setSelectedImage(img)}
                    title={isEnglish ? "Enlarge preview" : "मोठा फोटो पाहा"}
                    className="absolute bottom-2 right-2 flex h-7 w-7 items-center justify-center rounded-full border border-white/20 bg-black/80 text-xs text-white transition hover:bg-white hover:text-black"
                  >
                    🔍
                  </button>
                </div>

                {/* Card Middle: Titles */}
                <div className="mt-3.5">
                  <h5 className="text-[14px] font-bold text-white">{img.title}</h5>
                  {img.caption && (
                    <p className="mt-1 text-[12px] leading-relaxed text-zinc-300">{img.caption}</p>
                  )}
                </div>

                {/* Key Bullet Signs */}
                {signs.length > 0 && (
                  <ul className="mt-3 space-y-1.5 border-t border-white/[0.06] pt-2.5">
                    {signs.map((sign, sIdx) => (
                      <li key={sIdx} className="flex items-start gap-2 text-[11.5px] leading-relaxed text-zinc-300">
                        <span className={cn("mt-1.5 h-1 w-1 shrink-0 rounded-full", isHealthy ? "bg-emerald-400" : "bg-amber-400")} />
                        <span>{sign}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {/* Card Footer: Tag Badge */}
              <div className="mt-4 pt-2 flex items-center justify-between border-t border-white/[0.06]">
                <span className="inline-flex items-center rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-medium text-emerald-300">
                  {img.tag || (isEnglish ? "Visual Diagnostic Reference" : "दृश्य लक्षणांचे संदर्भचित्र")}
                </span>
                {img.credit && <span className="text-[9.5px] text-zinc-500 truncate max-w-[160px]">{img.credit}</span>}
              </div>
            </article>
          );
        })}
      </div>

      {/* 4. Bottom Reference Bar & Action Pills (Matching Mockup) */}
      <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-t border-white/[0.08] pt-4 text-[11px] text-zinc-400">
        <div className="flex items-center gap-1.5 flex-wrap">
          <span>{isEnglish ? "For reference only" : "फक्त तुलना व मार्गदर्शनासाठी"}</span>
          <span>•</span>
          <span className={`font-medium ${isVerified ? "text-emerald-300" : "text-amber-300"}`}>{protocolLabel(isVerified, language)}</span>
          <span>•</span>
          <span>{isEnglish ? "Consult local agri officer" : "स्थानिक कृषी अधिकारी सल्ला घ्यावा"}</span>
        </div>

        {/* Quick Action Navigation Pills */}
        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={() => handleAction("management")}
            className="flex items-center gap-1 rounded-lg border border-white/15 bg-white/[0.04] px-3 py-1.5 text-[11px] font-medium text-zinc-200 transition hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-white"
          >
            <span>🍃</span>
            <span>{isEnglish ? "Management" : "व्यवस्थापन"}</span>
          </button>
          <button
            type="button"
            onClick={() => handleAction("prevention")}
            className="flex items-center gap-1 rounded-lg border border-white/15 bg-white/[0.04] px-3 py-1.5 text-[11px] font-medium text-zinc-200 transition hover:border-sky-400/40 hover:bg-sky-400/10 hover:text-white"
          >
            <span>🛡️</span>
            <span>{isEnglish ? "Prevention" : "प्रतिबंध"}</span>
          </button>
          <button
            type="button"
            onClick={() => handleAction("ipm")}
            className="flex items-center gap-1 rounded-lg border border-white/15 bg-white/[0.04] px-3 py-1.5 text-[11px] font-medium text-zinc-200 transition hover:border-emerald-400/40 hover:bg-emerald-400/10 hover:text-white"
          >
            <span>ℹ️</span>
            <span>{isEnglish ? "IPM Guidance" : "IPM पद्धत"}</span>
          </button>
        </div>
      </div>

      {/* 5. Fullscreen Zoom Modal */}
      {selectedImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4 backdrop-blur-md"
          role="dialog"
          aria-modal="true"
          aria-label={selectedImage.title}
          onClick={() => setSelectedImage(null)}
        >
          <div
            className="w-full max-w-3xl overflow-hidden rounded-xl border border-white/20 bg-zinc-950 p-4 sm:p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4 pb-3 border-b border-white/10">
              <div>
                <h4 className="text-[15px] font-bold text-white">{selectedImage.title}</h4>
                {selectedImage.credit && <p className="mt-1 text-[11px] text-zinc-400">Source: {selectedImage.credit}</p>}
              </div>
              <button
                type="button"
                onClick={() => setSelectedImage(null)}
                aria-label="Close image preview"
                autoFocus
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/20 bg-white/5 text-lg text-white hover:bg-white hover:text-black"
              >
                ✕
              </button>
            </div>
            <div className="mt-4 flex max-h-[65vh] min-h-48 items-center justify-center overflow-hidden rounded-lg bg-black">
              <img src={selectedImage.url} alt={selectedImage.title} className="max-h-[65vh] w-full object-contain" />
            </div>
            {selectedImage.caption && <p className="mt-3 text-[12px] leading-relaxed text-zinc-300">{selectedImage.caption}</p>}
          </div>
        </div>
      )}
    </section>
  );
}

