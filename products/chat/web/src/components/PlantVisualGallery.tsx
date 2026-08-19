import React, { useState } from "react";
import type { PlantVisualImage } from "../types";
import { cn } from "../lib/cn";

interface PlantVisualGalleryProps {
  images: PlantVisualImage[];
  title?: string;
}

export function PlantVisualGallery({ images, title = "📸 रोग ओळख व उपचारानंतरचे निरोगी पीक (Before & After Visuals)" }: PlantVisualGalleryProps) {
  const [selectedImage, setSelectedImage] = useState<PlantVisualImage | null>(null);
  const [failedUrls, setFailedUrls] = useState<Record<string, boolean>>({});

  if (!images || images.length === 0) return null;

  return (
    <div className="space-y-3 rounded-[18px] border border-[#D6FF3A]/25 bg-gradient-to-br from-[#D6FF3A]/[0.05] via-zinc-950/80 to-black p-3.5 backdrop-blur-xl sm:p-4 shadow-[0_4px_24px_-8px_rgba(0,0,0,0.5)]">
      {/* Header */}
      <div className="flex items-center justify-between gap-2 border-b border-white/[0.08] pb-2.5">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#D6FF3A]/20 text-[13px] text-[#D6FF3A]">
            🌿
          </span>
          <h4 className="font-display text-[13px] font-bold text-white sm:text-[14px]">
            {title}
          </h4>
        </div>
        <span className="rounded-full border border-[#D6FF3A]/30 bg-[#D6FF3A]/10 px-2.5 py-0.5 font-mono text-[10.5px] font-bold text-[#D6FF3A]">
          {images.length} {images.length > 1 ? "चित्रे" : "चित्र"}
        </span>
      </div>

      {/* Grid of Images */}
      <div className={cn(
        "grid gap-3.5",
        images.length === 1 ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2"
      )}>
        {images.map((img, idx) => {
          const isFailed = failedUrls[img.url];
          const isAfter = (img.tag && (img.tag.includes("After") || img.tag.includes("निरोगी") || img.tag.includes("उपचार"))) ||
                          (img.title && (img.title.includes("निरोगी") || img.title.includes("Healthy") || img.title.includes("उपचारानंतर")));

          return (
            <div
              key={idx}
              onClick={() => setSelectedImage(img)}
              className="group relative cursor-pointer overflow-hidden rounded-[14px] border border-white/[0.1] bg-zinc-900/90 transition-all duration-300 hover:border-[#D6FF3A]/50 hover:shadow-[0_8px_24px_-8px_rgba(214,255,58,0.3)] hover:-translate-y-0.5"
            >
              {/* Image Container with Aspect Ratio */}
              <div className="relative aspect-[16/10] w-full overflow-hidden bg-gradient-to-br from-zinc-900 via-zinc-950 to-black">
                {!isFailed ? (
                  <img
                    src={img.url}
                    alt={img.title || "Plant Disease Reference"}
                    loading="eager"
                    referrerPolicy="no-referrer"
                    crossOrigin="anonymous"
                    onError={() => {
                      setFailedUrls((prev) => ({ ...prev, [img.url]: true }));
                    }}
                    className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                ) : (
                  /* Fallback Interactive Diagnostic Card if external image blocked */
                  <div className="flex h-full w-full flex-col items-center justify-center p-4 text-center">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#D6FF3A]/15 text-2xl text-[#D6FF3A] mb-2 shadow-inner">
                      {isAfter ? "✨" : "🐛"}
                    </div>
                    <span className="font-display text-[13px] font-bold text-white">
                      {img.title}
                    </span>
                    <span className="mt-1 text-[11px] text-[#D6FF3A] font-mono">
                      टॅप करून तपशील पहा 🔍
                    </span>
                  </div>
                )}
                
                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent pointer-events-none" />
                
                {/* Zoom hint icon */}
                <span className="absolute bottom-2.5 right-2.5 flex h-7 w-7 items-center justify-center rounded-full bg-black/70 text-xs text-white backdrop-blur-md transition-transform group-hover:scale-110 group-hover:bg-[#D6FF3A] group-hover:text-black shadow-md">
                  🔍
                </span>

                {/* Dynamic Top Tag (Before vs After Badge) */}
                <span className={cn(
                  "absolute left-2.5 top-2.5 rounded-md px-2 py-0.5 text-[10px] font-bold backdrop-blur-md border",
                  isAfter 
                    ? "bg-emerald-950/80 text-emerald-300 border-emerald-400/40" 
                    : "bg-amber-950/80 text-amber-300 border-amber-400/40"
                )}>
                  {isAfter ? "✨ उपचारानंतर निरोगी पीक (After)" : "⚠️ रोग लक्षणे (Before Dose)"}
                </span>
              </div>

              {/* Content & Symptoms */}
              <div className="p-3.5">
                <h5 className="font-display text-[13.5px] font-bold text-white group-hover:text-[#D6FF3A] transition-colors leading-snug">
                  {img.title}
                </h5>
                {img.caption && (
                  <p className="mt-1 text-[12px] leading-relaxed text-zinc-300">
                    {img.caption}
                  </p>
                )}
                {img.symptoms && (
                  <div className={cn(
                    "mt-2.5 rounded-lg p-2 text-[11.5px] leading-normal border",
                    isAfter 
                      ? "bg-emerald-500/[0.06] text-emerald-200 border-emerald-500/20"
                      : "bg-white/[0.04] text-zinc-300 border-white/[0.06]"
                  )}>
                    <span className="font-semibold text-amber-300">
                      {isAfter ? "✨ सुधारणा व उत्पादन:" : "⚠️ दृश्य लक्षणे:"}
                    </span> {img.symptoms}
                  </div>
                )}
                {img.credit && (
                  <div className="mt-2 text-[10px] font-mono text-zinc-500">
                    स्रोत: {img.credit}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Lightbox / Zoom Modal */}
      {selectedImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4 backdrop-blur-md animate-fade-in"
          onClick={() => setSelectedImage(null)}
        >
          <div
            className="relative max-h-[92vh] max-w-2xl w-full overflow-hidden rounded-[24px] border border-white/20 bg-zinc-950 p-4 sm:p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="relative aspect-[16/10] max-h-[55vh] w-full overflow-hidden rounded-[16px] bg-black">
              <img
                src={selectedImage.url}
                alt={selectedImage.title}
                referrerPolicy="no-referrer"
                crossOrigin="anonymous"
                className="h-full w-full object-contain"
              />
            </div>
            <div className="mt-4 space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="font-display text-[16px] font-bold text-white">
                  {selectedImage.title}
                </h4>
                <button
                  onClick={() => setSelectedImage(null)}
                  className="rounded-full bg-white/10 px-3.5 py-1 text-xs font-semibold text-white hover:bg-white/20 transition-colors"
                >
                  बंद करा ✕
                </button>
              </div>
              {selectedImage.caption && (
                <p className="text-[13px] text-zinc-300 leading-relaxed">
                  {selectedImage.caption}
                </p>
              )}
              {selectedImage.symptoms && (
                <div className="rounded-xl bg-emerald-500/10 p-3 text-[12.5px] text-emerald-200 border border-emerald-500/20 leading-relaxed">
                  <span className="font-bold">तपशील व खात्रीशीर उपाय परिणाम:</span> {selectedImage.symptoms}
                </div>
              )}
              {selectedImage.credit && (
                <p className="text-[11px] font-mono text-zinc-500">
                  अधिकृत संशोधन संदर्भ: {selectedImage.credit}
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
