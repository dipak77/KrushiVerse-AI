import { useMemo, useState } from "react";
import type { CropHealthStage, PlantVisualImage } from "../types";
import { cn } from "../lib/cn";

interface PlantVisualGalleryProps {
  images?: PlantVisualImage[];
  stages?: CropHealthStage[];
  title?: string;
  summary?: string;
  language?: string;
}

const stageNames: Record<string, string> = {
  healthy_reference: "Healthy baseline",
  early_symptom: "Early warning",
  symptom: "Visible symptoms",
  established_symptom: "Visible symptoms",
  severe_symptom: "Severe or spreading",
  diagnostic_reference: "Diagnostic reference",
  recovery_reference: "Recovery reference",
  reference: "Reference",
};

function stagesFromImages(images: PlantVisualImage[]): CropHealthStage[] {
  return images.map((image, index) => ({
    id: image.id || `image_stage_${index + 1}`,
    label: stageNames[image.stage] || image.title,
    sequence: index + 1,
    state: image.stage,
    evidence: image.evidence || (/\.svg(?:\?|$)/i.test(image.url) ? "illustration" : "field_photo"),
    signs: image.symptoms ? [image.symptoms] : [],
    image,
  }));
}

export function PlantVisualGallery({
  images = [],
  stages = [],
  title = "Crop health progression",
  summary,
  language = "en",
}: PlantVisualGalleryProps) {
  const [selectedImage, setSelectedImage] = useState<PlantVisualImage | null>(null);
  const [failedUrls, setFailedUrls] = useState<Record<string, boolean>>({});
  const orderedStages = useMemo(
    () => (stages.length ? [...stages] : stagesFromImages(images)).sort((a, b) => a.sequence - b.sequence),
    [images, stages],
  );
  const isEnglish = language === "en";
  const evidenceNames: Record<string, string> = isEnglish
    ? { field_photo: "Field photo", illustration: "Illustration", guidance_only: "Guide only" }
    : { field_photo: "शेतातील फोटो", illustration: "चित्र-संदर्भ", guidance_only: "फक्त मार्गदर्शक" };

  if (!orderedStages.length) return null;

  return (
    <section className="border-y border-white/[0.08] py-5" aria-labelledby="crop-stage-heading">
      <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h4 id="crop-stage-heading" className="text-[14px] font-semibold text-white">{title}</h4>
          {summary && <p className="mt-1 max-w-2xl text-[12px] leading-relaxed text-zinc-400">{summary}</p>}
        </div>
        <span className="font-mono text-[10px] uppercase text-zinc-500">{orderedStages.length} {isEnglish ? "stages" : "टप्पे"}</span>
      </div>

      <div className="grid grid-cols-1 border-l border-t border-white/[0.08] sm:grid-cols-2 xl:grid-cols-4">
        {orderedStages.map((stage) => {
          const image = stage.image;
          const failed = image ? failedUrls[image.url] : false;
          const stateIsHealthy = stage.state === "healthy_reference";
          return (
            <article key={stage.id} className="min-w-0 border-b border-r border-white/[0.08] bg-black/10">
              <div className="flex min-h-[72px] flex-col items-start justify-center gap-1.5 px-3 py-2">
                <div className="min-w-0">
                  <p className="font-mono text-[10px] text-zinc-500">{isEnglish ? "Stage" : "टप्पा"} {stage.sequence}</p>
                  <h5 className="mt-0.5 break-words text-[11px] font-semibold leading-tight text-zinc-100">{stage.label}</h5>
                </div>
                <span className={cn(
                  "shrink-0 border px-1.5 py-0.5 text-[9px] font-medium uppercase",
                  stage.evidence === "field_photo"
                    ? "border-sky-400/25 bg-sky-400/10 text-sky-200"
                    : stage.evidence === "illustration"
                      ? "border-emerald-400/25 bg-emerald-400/10 text-emerald-200"
                      : "border-white/10 bg-white/[0.04] text-zinc-400",
                )}>{evidenceNames[stage.evidence]}</span>
              </div>

              <div className="relative aspect-[4/3] overflow-hidden border-y border-white/[0.08] bg-zinc-950">
                {image && !failed ? (
                  <>
                    <img
                      src={image.url}
                      alt={image.title}
                      loading="lazy"
                      referrerPolicy="no-referrer"
                      onError={() => setFailedUrls((current) => ({ ...current, [image.url]: true }))}
                      className="h-full w-full object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => setSelectedImage(image)}
                      title="Open image"
                      aria-label={`Open ${image.title}`}
                      className="absolute bottom-2 right-2 flex h-8 w-8 items-center justify-center border border-white/20 bg-black/75 text-lg text-white transition hover:bg-white hover:text-black"
                    >+</button>
                  </>
                ) : (
                  <div className="flex h-full flex-col items-center justify-center px-4 text-center">
                    <span className={cn("mb-2 h-2 w-2", stateIsHealthy ? "bg-emerald-400" : "bg-amber-400")} />
                    <p className="text-[11px] font-medium text-zinc-300">{isEnglish ? "No verified stage image" : "या टप्प्याचे सत्यापित चित्र नाही"}</p>
                    <p className="mt-1 text-[10px] leading-relaxed text-zinc-500">{isEnglish ? "Use the inspection signs below." : "खालील निरीक्षण चिन्हे वापरा."}</p>
                  </div>
                )}
              </div>

              <div className="min-h-28 px-3 py-3">
                {stage.signs?.length ? (
                  <ul className="space-y-1.5">
                    {stage.signs.slice(0, 3).map((sign, index) => (
                      <li key={index} className="flex gap-2 text-[11px] leading-relaxed text-zinc-400">
                        <span className="mt-[7px] h-1 w-1 shrink-0 bg-zinc-600" />
                        <span>{sign}</span>
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-[11px] text-zinc-500">{isEnglish ? "No inspection signs supplied." : "निरीक्षण चिन्हे उपलब्ध नाहीत."}</p>}
              </div>
            </article>
          );
        })}
      </div>

      {selectedImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-3 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label={selectedImage.title}
          onClick={() => setSelectedImage(null)}
        >
          <div className="w-full max-w-3xl border border-white/15 bg-zinc-950 p-3 sm:p-4" onClick={(event) => event.stopPropagation()}>
            <div className="flex items-start justify-between gap-4 pb-3">
              <div>
                <h4 className="text-[14px] font-semibold text-white">{selectedImage.title}</h4>
                {selectedImage.credit && <p className="mt-1 text-[10px] text-zinc-500">Source: {selectedImage.credit}</p>}
              </div>
              <button
                type="button"
                onClick={() => setSelectedImage(null)}
                title="Close image"
                aria-label="Close image"
                className="flex h-8 w-8 shrink-0 items-center justify-center border border-white/15 bg-white/[0.04] text-lg text-zinc-200 hover:bg-white hover:text-black"
              >×</button>
            </div>
            <div className="flex max-h-[65vh] min-h-48 items-center justify-center overflow-hidden bg-black">
              <img src={selectedImage.url} alt={selectedImage.title} className="max-h-[65vh] w-full object-contain" />
            </div>
            {selectedImage.caption && <p className="pt-3 text-[12px] leading-relaxed text-zinc-300">{selectedImage.caption}</p>}
          </div>
        </div>
      )}
    </section>
  );
}
