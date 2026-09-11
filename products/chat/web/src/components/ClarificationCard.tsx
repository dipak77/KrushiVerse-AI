import { useMemo } from "react";
import { cn } from "../lib/cn";

export interface ClarificationCardProps {
  prompt?: string;
  field?: "location" | "crop" | "general" | string;
  language?: "mr" | "hi" | "en" | "auto" | string;
  onSelect: (value: string) => void;
}

const DISTRICT_CHIPS = [
  { id: "solapur", mr: "सोलापूर", hi: "सोलापुर", en: "Solapur" },
  { id: "pune", mr: "पुणे", hi: "पुणे", en: "Pune" },
  { id: "latur", mr: "लातूर", hi: "लातूर", en: "Latur" },
  { id: "nashik", mr: "नाशिक", hi: "नासिक", en: "Nashik" },
  { id: "akola", mr: "अकोला", hi: "अकोला", en: "Akola" },
  { id: "nagpur", mr: "नागपूर", hi: "नागपुर", en: "Nagpur" },
  { id: "aurangabad", mr: "छ. संभाजीनगर", hi: "छ. संभाजीनगर", en: "Chh. Sambhajinagar" },
  { id: "ahmednagar", mr: "अहिल्यानगर", hi: "अहिल्यानगर", en: "Ahilyanagar" },
];

const CROP_CHIPS = [
  { id: "cotton", mr: "कापूस", hi: "कपास", en: "Cotton" },
  { id: "soybean", mr: "सोयाबीन", hi: "सोयाबीन", en: "Soybean" },
  { id: "onion", mr: "कांदा", hi: "प्याज", en: "Onion" },
  { id: "tomato", mr: "टोमॅटो", hi: "टमाटर", en: "Tomato" },
  { id: "sugarcane", mr: "ऊस", hi: "गन्ना", en: "Sugarcane" },
  { id: "wheat", mr: "गहू", hi: "गेहूं", en: "Wheat" },
];

export function ClarificationCard({
  prompt,
  field = "location",
  language = "mr",
  onSelect,
}: ClarificationCardProps) {
  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";

  const isCrop = field === "crop" || (prompt && (prompt.includes("पीक") || prompt.includes("फसल") || prompt.toLowerCase().includes("crop")));

  const titles = {
    mr: isCrop ? "पिकाची निवड आवश्यक" : "स्थान / जिल्हा आवश्यक",
    hi: isCrop ? "फसल का चयन आवश्यक" : "स्थान / जिला आवश्यक",
    en: isCrop ? "Crop Selection Needed" : "Location / District Needed",
  };

  const subtitles = {
    mr: isCrop
      ? "अचूक उपाय व खत मार्गदर्शनासाठी आपले मुख्य पीक निवडा:"
      : "स्थानिक हवामान आणि अचूक कृषी सल्ला पाहण्यासाठी आपला जिल्हा निवडा:",
    hi: isCrop
      ? "सटीक उपाय और खाद सलाह के लिए अपनी मुख्य फसल चुनें:"
      : "स्थानीय मौसम और सटीक कृषि सलाह देखने के लिए अपना जिला चुनें:",
    en: isCrop
      ? "Select your primary crop for targeted treatment and fertilizer advice:"
      : "Select your district to view accurate local weather and farm advisory:",
  };

  const chips = useMemo(() => {
    return isCrop ? CROP_CHIPS : DISTRICT_CHIPS;
  }, [isCrop]);

  return (
    <div
      role="region"
      aria-label="Clarification request"
      className="my-3 overflow-hidden rounded-[18px] border border-amber-500/30 bg-gradient-to-br from-amber-500/[0.08] via-amber-950/[0.12] to-black/40 p-4 sm:p-5 shadow-[0_8px_32px_-8px_rgba(245,158,11,0.15),inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-xl"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-amber-500/30 bg-amber-500/15 text-xl shadow-[0_0_16px_rgba(245,158,11,0.25)]">
          {isCrop ? "🌱" : "📍"}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h4 className="text-[14px] font-bold tracking-tight text-amber-200">
              {titles[langKey]}
            </h4>
            <span className="rounded-full border border-amber-500/30 bg-amber-500/20 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
              {langKey === "en" ? "Action needed" : langKey === "hi" ? "उत्तर आवश्यक" : "उत्तर आवश्यक"}
            </span>
          </div>
          <p className="mt-1 text-[13px] leading-[1.65] text-zinc-300">
            {prompt || subtitles[langKey]}
          </p>
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-amber-500/15">
        <div className="mb-2 text-[11px] font-semibold text-amber-200/80">
          {subtitles[langKey]}
        </div>
        <div className="flex flex-wrap gap-2">
          {chips.map((chip) => {
            const label = chip[langKey as "mr" | "hi" | "en"] || chip.mr;
            return (
              <button
                key={chip.id}
                type="button"
                onClick={() => onSelect(label)}
                className="group inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-amber-400/25 bg-amber-500/10 px-3.5 py-2 text-[13px] font-medium text-zinc-100 shadow-[0_2px_8px_rgba(0,0,0,0.3)] transition-all duration-200 hover:border-amber-400/60 hover:bg-amber-400/25 hover:text-white hover:shadow-[0_0_16px_rgba(245,158,11,0.35)] active:scale-[0.97]"
              >
                <span>{isCrop ? "🌾" : "📍"}</span>
                <span>{label}</span>
                <span className="text-[11px] text-amber-300/70 transition-transform group-hover:translate-x-0.5">
                  →
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
