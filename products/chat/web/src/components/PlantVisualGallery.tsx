import React, { useState } from "react";
import type { PlantVisualImage } from "../types";
import { cn } from "../lib/cn";

interface PlantVisualGalleryProps {
  images: PlantVisualImage[];
  title?: string;
}

export function PlantVisualGallery({ images, title = "📸 रोग व कीड दृश्य ओळख (Visual Diagnosis Reference)" }: PlantVisualGalleryProps) {
  const [selectedImage, setSelectedImage] = useState<PlantVisualImage | null>(null);

  if (!images || images.length === 0) return null;

  return (
    <div className="space-y-2.5 rounded-[18px] border border-[#D6FF3A]/20 bg-gradient-to-br from-[#D6FF3A]/[0.04] to-black/40 p-3.5 backdrop-blur-xl sm:p-4">
      {/* Header */}
      <div className="flex items-center justify-between gap-2 border-b border-white/[0.06] pb-2.5">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#D6FF3A]/15 text-[13px] text-[#D6FF3A]">
            🌿
          </span>
          <h4 className="font-display text-[13px] font-bold text-white sm:text-[14px]">
            {title}
          </h4>
        </div>
        <span className="rounded-full border border-white/[0.08] bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] text-zinc-400">
          {images.length} {images.length > 1 ? "चित्रे" : "चित्र"}
        </span>
      </div>

      {/* Grid of Images */}
      <div className={cn(
        "grid gap-3",
        images.length === 1 ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2"
      )}>
        {images.map((img, idx) => (
          <div
            key={idx}
            onClick={() => setSelectedImage(img)}
            className="group relative cursor-pointer overflow-hidden rounded-[14px] border border-white/[0.08] bg-zinc-900/80 transition-all duration-300 hover:border-[#D6FF3A]/40 hover:shadow-[0_8px_24px_-8px_rgba(214,255,58,0.25)]"
          >
            {/* Image Container with Aspect Ratio */}
            <div className="relative aspect-[16/10] w-full overflow-hidden bg-black/50">
              <img
                src={img.url}
                alt={img.title || "Plant Disease Reference"}
                loading="lazy"
                onError={(e) => {
                  // Fallback to placeholder if broken
                  (e.target as HTMLElement).style.display = "none";
                }}
                className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent" />
              
              {/* Zoom hint icon */}
              <span className="absolute bottom-2 right-2 flex h-7 w-7 items-center justify-center rounded-full bg-black/60 text-xs text-white backdrop-blur-md transition-transform group-hover:scale-110 group-hover:bg-[#D6FF3A] group-hover:text-black">
                🔍
              </span>

              {/* Top Tag */}
              <span className="absolute left-2.5 top-2.5 rounded-md bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-[#D6FF3A] backdrop-blur-md">
                दृश्य संदर्भ
              </span>
            </div>

            {/* Content & Symptoms */}
            <div className="p-3">
              <h5 className="font-display text-[13px] font-bold text-white group-hover:text-[#D6FF3A] transition-colors">
                {img.title}
              </h5>
              {img.caption && (
                <p className="mt-1 text-[12px] leading-relaxed text-zinc-300">
                  {img.caption}
                </p>
              )}
              {img.symptoms && (
                <div className="mt-2 rounded-lg bg-white/[0.03] p-2 text-[11.5px] leading-normal text-zinc-400">
                  <span className="font-semibold text-amber-300">लक्षणे:</span> {img.symptoms}
                </div>
              )}
              {img.credit && (
                <div className="mt-2 text-[10px] font-mono text-zinc-500">
                  संदर्भ: {img.credit}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Lightbox / Zoom Modal */}
      {selectedImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4 backdrop-blur-md animate-fade-in"
          onClick={() => setSelectedImage(null)}
        >
          <div
            className="relative max-h-[90vh] max-w-2xl overflow-hidden rounded-[20px] border border-white/20 bg-zinc-950 p-4 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="relative aspect-[16/10] max-h-[60vh] w-full overflow-hidden rounded-[14px]">
              <img
                src={selectedImage.url}
                alt={selectedImage.title}
                className="h-full w-full object-contain"
              />
            </div>
            <div className="mt-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <h4 className="font-display text-[16px] font-bold text-white">
                  {selectedImage.title}
                </h4>
                <button
                  onClick={() => setSelectedImage(null)}
                  className="rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-white hover:bg-white/20"
                >
                  बंद करा ✕
                </button>
              </div>
              {selectedImage.caption && (
                <p className="text-[13px] text-zinc-300">
                  {selectedImage.caption}
                </p>
              )}
              {selectedImage.symptoms && (
                <div className="rounded-lg bg-amber-500/10 p-2.5 text-[12px] text-amber-200 border border-amber-500/20">
                  <span className="font-bold">लक्षणे व प्रादुर्भाव:</span> {selectedImage.symptoms}
                </div>
              )}
              {selectedImage.credit && (
                <p className="text-[10.5px] font-mono text-zinc-500">
                  अधिकृत छायाचित्र स्रोत: {selectedImage.credit}
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
