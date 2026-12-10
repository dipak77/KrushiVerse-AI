import type { ChatResponse } from "../types";
import { cn } from "../lib/cn";

const QUALITY_LABELS: Record<string, { mr: string; hi: string; en: string }> = {
  blurry: { mr: "फोटो अंधुक (Blurry)", hi: "धुंधला फ़ोटो (Blurry)", en: "Blurry photo" },
  too_dark: { mr: "खूप अंधार (Too Dark)", hi: "बहुत अंधेरा (Too Dark)", en: "Too dark" },
  overexposed: { mr: "जास्त चमक (Overexposed)", hi: "अत्यधिक चमक (Overexposed)", en: "Overexposed" },
  no_plant_detected: { mr: "पान/पीक स्पष्ट नाही", hi: "पत्ती/पौधा स्पष्ट नहीं", en: "No foliage detected" },
  unclear_photo: { mr: "लक्षणे अस्पष्ट", hi: "लक्षण अस्पष्ट", en: "Symptoms unclear" },
};

const SYNDROME_LABELS: Record<string, { mr: string; hi: string; en: string }> = {
  healthy_tissue: { mr: "निरोगी ऊती", hi: "स्वस्थ ऊतक", en: "Healthy Tissue" },
  powdery_mildew_like: { mr: "पांढरी बुरशी (Powdery)", hi: "सफ़ेद चूर्णिल फफूंद", en: "Powdery Mildew Like" },
  rust_pustule_like: { mr: "तांबेरा पुटकुळ्या (Rust)", hi: "गेरुआ फफोले (Rust)", en: "Rust Pustule Like" },
  chlorosis_mosaic_stress: { mr: "पिवळसरपणा / मोझॅक", hi: "पीलापन / मोज़ेक", en: "Chlorosis / Mosaic" },
  necrotic_blight_spots: { mr: "करपा / मृत डाग", hi: "नेक्रोटिक झुलसा धब्बे", en: "Necrotic Blight Spots" },
  mixed_lesion_complex: { mr: "मिश्र करपा व पिवळसरपणा", hi: "मिश्रित झुलसा लक्षण", en: "Mixed Lesion Complex" },
  non_plant: { mr: "वनस्पती नाही", hi: "पौधा नहीं", en: "Non-Plant" },
  low_quality_retake: { mr: "गुणवत्ता अपुरी", hi: "गुणवत्ता कम", en: "Low Quality" },
};

export function VisionScanCard({
  data,
  language = "mr",
}: {
  data: ChatResponse;
  language?: string;
}) {
  const vf = data.vision_features;
  const hasTelemetry = Boolean(
    data.is_vision_diagnosis ||
      vf ||
      data.photo_quality ||
      (Array.isArray(data.quality_flags) && data.quality_flags.length > 0)
  );
  if (!hasTelemetry) return null;

  const lang = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const measured = Boolean(vf && typeof vf.vegetation_ratio === "number");
  const qualityPoor = data.photo_quality === "poor" || Boolean(data.quality_flags?.length);
  const vlmVerified = Boolean(vf?.verified_by_vlm || data.is_neural_cv);

  const engineLabel = vlmVerified
    ? lang === "hi"
      ? "VLM + स्पेक्ट्रल CV स्कैन"
      : lang === "en"
      ? "VLM + Spectral CV Scan"
      : "VLM + स्पेक्ट्रल CV स्कॅन"
    : measured
    ? lang === "hi"
      ? "स्पेक्ट्रल पिक्सेल स्कैन"
      : lang === "en"
      ? "Spectral Pixel Scan"
      : "स्पेक्ट्रल पिक्सेल स्कॅन"
    : lang === "hi"
    ? "टेम्पलेट / ऑफलाइन अनुमान"
    : lang === "en"
    ? "Unmeasured Template"
    : "अमोजलेले टेम्पलेट";

  const vegPct = measured ? Math.round((vf!.vegetation_ratio || 0) * 100) : null;
  const sevPct =
    data.severity_percentage != null
      ? Number(data.severity_percentage)
      : measured && vf!.lesion_coverage_pct != null
      ? Number(vf!.lesion_coverage_pct)
      : null;
  const spots = data.lesion_spots ?? vf?.lesion_spot_count ?? null;
  const organ = data.organ_detected || vf?.organ_type || null;
  const syndromeKey = data.visual_syndrome || vf?.visual_syndrome || "";
  const syndromeText = SYNDROME_LABELS[syndromeKey]?.[lang] || syndromeKey;

  const spectralBars = [
    { key: "necrosis", label: lang === "en" ? "Necrosis" : lang === "hi" ? "मृत धब्बे" : "मृत डाग", val: Number(vf?.necrosis_pct || 0), bar: "bg-rose-400" },
    { key: "chlorosis", label: lang === "en" ? "Chlorosis" : lang === "hi" ? "पीलापन" : "पिवळेपणा", val: Number(vf?.chlorosis_pct || 0), bar: "bg-amber-400" },
    { key: "powdery", label: lang === "en" ? "Powdery" : lang === "hi" ? "सफ़ेद फफूंद" : "पांढरी बुरशी", val: Number(vf?.powdery_white_pct || 0), bar: "bg-sky-300" },
    { key: "rust", label: lang === "en" ? "Rust" : lang === "hi" ? "गेरुआ" : "तांबेरा", val: Number(vf?.rust_orange_pct || 0), bar: "bg-orange-400" },
  ].filter((x) => x.val >= 0.4);

  return (
    <section
      aria-label="Vision scan telemetry"
      className="premium-card overflow-hidden p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#D6FF3A]/35 bg-[#D6FF3A]/15 px-2.5 py-1 font-mono text-[10.5px] font-bold uppercase tracking-wider text-[var(--theme-primary)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A]" />
            {engineLabel}
          </span>
          {organ && (
            <span className="rounded-full border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] px-2.5 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide text-[var(--kv-ink-soft)]">
              {organ.replace("_", " ")}
            </span>
          )}
          {syndromeText && (
            <span className="rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2.5 py-0.5 text-[10.5px] font-semibold text-emerald-300">
              {syndromeText}
            </span>
          )}
        </div>

        <span
          className={cn(
            "rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider",
            qualityPoor
              ? "border-amber-400/40 bg-amber-500/15 text-amber-300"
              : "border-emerald-400/30 bg-emerald-500/15 text-emerald-300"
          )}
        >
          {qualityPoor
            ? lang === "hi"
              ? "⚠️ गुणवत्ता सुधारें"
              : lang === "en"
              ? "⚠️ Retake Quality"
              : "⚠️ फोटो गुणवत्ता तपासा"
            : lang === "hi"
            ? "✓ स्कैन गुणवत्ता सही"
            : lang === "en"
            ? "✓ Photo Quality OK"
            : "✓ फोटो गुणवत्ता योग्य"}
        </span>
      </div>

      {Array.isArray(data.quality_flags) && data.quality_flags.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {data.quality_flags.map((flag) => (
            <span
              key={flag}
              className="rounded-lg border border-amber-400/30 bg-amber-500/10 px-2.5 py-1 text-[11px] font-medium text-amber-200"
            >
              ⚠️ {QUALITY_LABELS[flag]?.[lang] || flag}
            </span>
          ))}
        </div>
      )}

      {measured && (
        <div className="mt-3.5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <div className="rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] p-2.5">
            <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
              {lang === "hi" ? "पत्ती / वनस्पति" : lang === "en" ? "Foliage Cover" : "हिरवे पान"}
            </p>
            <p className="tabular mt-1 font-mono text-[16px] font-bold text-emerald-300">
              {vegPct != null ? `${vegPct}%` : "—"}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] p-2.5">
            <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
              {lang === "hi" ? "प्रभावित क्षेत्र" : lang === "en" ? "Lesion Area" : "बाधित क्षेत्र"}
            </p>
            <p
              className={cn(
                "tabular mt-1 font-mono text-[16px] font-bold",
                sevPct == null
                  ? "text-[var(--kv-ink-soft)]"
                  : sevPct < 2
                  ? "text-emerald-300"
                  : sevPct < 15
                  ? "text-amber-300"
                  : "text-rose-300"
              )}
            >
              {sevPct != null ? `${sevPct}%` : "—"}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] p-2.5">
            <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
              {lang === "hi" ? "पहचाने गए धब्बे" : lang === "en" ? "Lesion Spots" : "मोजलेले ठिपके"}
            </p>
            <p className="tabular mt-1 font-mono text-[16px] font-bold text-[var(--kv-ink)]">
              {spots != null ? spots : "—"}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] p-2.5">
            <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
              {lang === "hi" ? "फोकस / प्रकाश" : lang === "en" ? "Focus / Light" : "फोकस / प्रकाश"}
            </p>
            <p className="tabular mt-1 font-mono text-[13px] font-bold text-[var(--kv-ink)]">
              {vf?.blur_score != null ? Math.round(vf.blur_score) : "—"}{" "}
              <span className="text-[10.5px] font-normal text-[var(--kv-ink-soft)]">
                • {vf?.exposure_flag || "ok"}
              </span>
            </p>
          </div>
        </div>
      )}

      {spectralBars.length > 0 && (
        <div className="mt-3 space-y-1.5 rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] p-3">
          <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
            {lang === "hi" ? "स्पेक्ट्रल लक्षण विभाजन" : lang === "en" ? "Spectral Pathology Breakdown" : "स्पेक्ट्रल लक्षण विभागणी"}
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {spectralBars.map((item) => (
              <div key={item.key} className="space-y-1">
                <div className="flex items-center justify-between text-[11px] text-[var(--kv-ink-soft)]">
                  <span>{item.label}</span>
                  <span className="font-mono font-bold text-[var(--kv-ink)]">{item.val.toFixed(1)}%</span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
                  <div
                    className={cn("h-full rounded-full transition-all", item.bar)}
                    style={{ width: `${Math.min(100, Math.max(4, item.val))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.visual_reasoning && (
        <p className="mt-3 rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-[12px] leading-relaxed text-[var(--kv-ink-soft)]">
          <span className="font-bold text-emerald-300">
            {lang === "hi" ? "दृश्य अवलोकन: " : lang === "en" ? "Visual Observation: " : "प्रत्यक्ष निरीक्षण: "}
          </span>
          {data.visual_reasoning}
        </p>
      )}
    </section>
  );
}
