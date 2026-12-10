import { useEffect, useRef, useState, useMemo, useCallback } from "react";
import { cn } from "../lib/cn";
import type { VisionFeaturesTelemetry } from "../types";
import { scanRgbaImageData } from "../lib/image_scanner";

export interface AttachedImageData {
  file: File;
  preview: string;
  base64: string;
  scan?: VisionFeaturesTelemetry | null;
  cropHint?: string | null;
}

const QUICK_CROP_HINTS = [
  { id: "", mr: "स्वयंचलित", hi: "ऑटो स्कैन", en: "Auto Scan" },
  { id: "cotton", mr: "कापूस", hi: "कपास", en: "Cotton" },
  { id: "soybean", mr: "सोयाबीन", hi: "सोयाबीन", en: "Soybean" },
  { id: "tomato", mr: "टोमॅटो", hi: "टमाटर", en: "Tomato" },
  { id: "chilli", mr: "मिरची", hi: "मिर्च", en: "Chilli" },
  { id: "pomegranate", mr: "डाळिंब", hi: "अनार", en: "Pomegranate" },
  { id: "grape", mr: "द्राक्षे", hi: "अंगूर", en: "Grape" },
  { id: "wheat", mr: "गहू", hi: "गेहूं", en: "Wheat" },
  { id: "rice", mr: "भात", hi: "धान", en: "Rice" },
  { id: "onion", mr: "कांदा", hi: "प्याज", en: "Onion" },
];

const PLACEHOLDERS_MR = [
  "कापूस बोंड अळी फवारणी डोस विचारा… (किंवा फोटो जोडा)",
  "या आठवड्याचा हवामान अंदाज…",
  "नमो शेतकरी योजना अर्ज कसा करावा…",
  "सोयाबीन खत मात्रा किती वापरावी…",
  "पिकाच्या पानाचा फोटो अपलोड करा किंवा विचारा…",
  "आजचे APMC बाजार भाव…",
];

const PLACEHOLDERS_EN = [
  "Ask crop spray dose… (or attach leaf photo)",
  "Weekly weather forecast…",
  "Upload or attach crop photo for AI vision…",
  "Government scheme eligibility…",
  "Soil NPK and fertilizer plan…",
  "Today's APMC market rates…",
];

const PLACEHOLDERS_HI = [
  "कपास इल्ली स्प्रे डोज पूछें… (या फोटो जोड़ें)",
  "इस सप्ताह का मौसम अनुमान…",
  "फसल की पत्ती का फोटो अपलोड करें…",
  "नमो शेतकरी योजना आवेदन कैसे करें…",
  "सोयाबीन उर्वरक मात्रा कितनी…",
  "आज के मंडी भाव…",
];

export function Composer({
  value,
  onChange,
  onSend,
  attachedImage,
  onAttachImage,
  loading,
  disabled,
  enterToSend = true,
  language = "mr",
  placeholder: placeholderProp,
}: {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  attachedImage?: AttachedImageData | null;
  onAttachImage?: (img: AttachedImageData | null) => void;
  loading?: boolean;
  disabled?: boolean;
  enterToSend?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
  placeholder?: string;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const docInputRef = useRef<HTMLInputElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [sendPulse, setSendPulse] = useState(false);
  const recognitionRef = useRef<any>(null);
  const sendPulseTimerRef = useRef<number | null>(null);

  const isMr = language === "mr" || language === "auto";
  const isHi = language === "hi";

  const rotating = useMemo(
    () => (language === "en" ? PLACEHOLDERS_EN : language === "hi" ? PLACEHOLDERS_HI : PLACEHOLDERS_MR),
    [language]
  );
  const [phIndex, setPhIndex] = useState(0);
  const [phFade, setPhFade] = useState(true);

  // Close attachment menu on outside click or Escape
  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    if (menuOpen) {
      document.addEventListener("mousedown", handleOutside);
      document.addEventListener("keydown", handleEsc);
    }
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, [menuOpen]);

  // Rotating placeholder
  useEffect(() => {
    if (value.trim() || placeholderProp || attachedImage) return;
    const id = window.setInterval(() => {
      setPhFade(false);
      window.setTimeout(() => {
        setPhIndex((i) => (i + 1) % rotating.length);
        setPhFade(true);
      }, 180);
    }, 4200);
    return () => clearInterval(id);
  }, [value, rotating.length, placeholderProp, attachedImage]);

  // Dynamic textarea height expansion upwards (ChatGPT / Claude multi-line style)
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    const nextHeight = Math.max(44, Math.min(el.scrollHeight, 180));
    el.style.height = `${nextHeight}px`;
  }, [value]);

  // Cleanup preview URL on unmount or when image replaced
  useEffect(() => {
    return () => {
      if (attachedImage?.preview) {
        try { URL.revokeObjectURL(attachedImage.preview); } catch {}
      }
    };
  }, [attachedImage?.preview]);

  const canSend = (Boolean(value.trim()) || Boolean(attachedImage)) && !loading && !disabled;
  const activePlaceholder = placeholderProp || rotating[phIndex % rotating.length] || "Message Krushi Mitra…";

  // Premium send-button feedback: squash-and-return pop for ~340ms
  useEffect(() => {
    return () => {
      if (sendPulseTimerRef.current) window.clearTimeout(sendPulseTimerRef.current);
    };
  }, []);

  const triggerSendPulse = useCallback(() => {
    if (sendPulseTimerRef.current) window.clearTimeout(sendPulseTimerRef.current);
    setSendPulse(false);
    sendPulseTimerRef.current = window.setTimeout(() => {
      setSendPulse(true);
      sendPulseTimerRef.current = window.setTimeout(() => {
        setSendPulse(false);
        sendPulseTimerRef.current = null;
      }, 340);
    }, 20);
  }, []);

  const handleSend = () => {
    if (!canSend) return;
    triggerSendPulse();
    onSend();
  };

  // Compress via canvas to ~300KB max 1280px
  const processImageFile = useCallback((file: File) => {
    if (!file) return;
    const isImage = file.type.startsWith("image/") || /\.(heic|heif|webp|jpg|jpeg|png)$/i.test(file.name);
    if (!isImage) return;
    if (file.size > 15 * 1024 * 1024) {
      alert(language === "hi" ? "फोटो 15MB से कम होना चाहिए।" : "कृपया 15MB पेक्षा लहान फोटो निवडा.");
      return;
    }
    if (attachedImage?.preview) {
      try { URL.revokeObjectURL(attachedImage.preview); } catch {}
    }
    const reader = new FileReader();
    reader.onload = (e) => {
      const origBase64 = e.target?.result as string;
      const img = new Image();
      img.onload = () => {
        const maxDim = 1280;
        let { width, height } = img;
        if (width > maxDim || height > maxDim) {
          const ratio = Math.min(maxDim / width, maxDim / height);
          width = Math.round(width * ratio);
          height = Math.round(height * ratio);
        }
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          const preview = URL.createObjectURL(file);
          onAttachImage?.({ file, preview, base64: origBase64 });
          return;
        }
        ctx.drawImage(img, 0, 0, width, height);
        let clientScan: VisionFeaturesTelemetry | null = null;
        try {
          const imgData = ctx.getImageData(0, 0, width, height);
          clientScan = scanRgbaImageData(width, height, imgData.data);
        } catch {
          clientScan = null;
        }
        canvas.toBlob((blob) => {
          if (!blob) {
            const preview = URL.createObjectURL(file);
            onAttachImage?.({ file, preview, base64: origBase64, scan: clientScan, cropHint: null });
            return;
          }
          const compressedFile = new File([blob], file.name.replace(/\.[^.]+$/, ".webp") || "crop.webp", { type: "image/webp" });
          const fr2 = new FileReader();
          fr2.onload = (ev2) => {
            const base64 = ev2.target?.result as string;
            const preview = URL.createObjectURL(compressedFile);
            onAttachImage?.({ file: compressedFile, preview, base64, scan: clientScan, cropHint: null });
          };
          fr2.readAsDataURL(blob);
        }, "image/webp", 0.82);
      };
      img.onerror = () => {
        const preview = URL.createObjectURL(file);
        onAttachImage?.({ file, preview, base64: origBase64 });
      };
      img.src = origBase64;
    };
    reader.readAsDataURL(file);
  }, [language, onAttachImage, attachedImage?.preview]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      processImageFile(file);
      e.target.value = "";
      setMenuOpen(false);
    }
  };

  // Clipboard image copy-paste listener
  const handlePaste = (e: React.ClipboardEvent) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (const item of Array.from(items)) {
      if (item.type.startsWith("image/")) {
        e.preventDefault();
        const file = item.getAsFile();
        if (file) {
          processImageFile(file);
        }
        break;
      }
    }
  };

  // Drag and Drop handlers
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    if (!isDragging) setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file && file.type.startsWith("image/")) {
      processImageFile(file);
    }
  };

  const toggleListening = () => {
    if (isListening) {
      recognitionRef.current?.stop();
      setIsListening(false);
      return;
    }

    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      alert(language === "hi" ? "आपका ब्राउज़र वॉइस इनपुट का समर्थन नहीं करता है।" : "तुमच्या ब्राउझरमध्ये व्हॉइस इनपुट उपलब्ध नाही.");
      return;
    }

    try {
      const recognition = new SpeechRec();
      recognition.lang = language === "hi" ? "hi-IN" : language === "en" ? "en-IN" : "mr-IN";
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;

      recognition.onstart = () => setIsListening(true);
      recognition.onend = () => setIsListening(false);
      recognition.onerror = () => setIsListening(false);
      recognition.onresult = (event: any) => {
        const transcript = event.results[0]?.[0]?.transcript;
        if (transcript) {
          onChange(value ? `${value} ${transcript}` : transcript);
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch {
      setIsListening(false);
    }
  };

  const insertQuickTemplate = (text: string) => {
    onChange(text);
    setMenuOpen(false);
    ref.current?.focus();
  };

  return (
    <div className="kv-veil sticky bottom-0 z-30 shrink-0 border-t border-[var(--kv-veil-line)] backdrop-blur-[32px] backdrop-saturate-[160%]">
      {/* Top aura & gradient fade */}
      <div className="pointer-events-none absolute inset-x-0 -top-10 h-10 bg-gradient-to-t from-[var(--kv-veil)] to-transparent" />
      <div className="pointer-events-none absolute inset-x-0 -top-px h-px bg-gradient-to-r from-transparent via-[#D6FF3A]/30 to-transparent" />

      {/* Hidden file inputs */}
      <input
        type="file"
        ref={fileInputRef}
        accept="image/*,image/heic,image/heif"
        className="hidden"
        onChange={handleFileChange}
      />
      <input
        type="file"
        ref={cameraInputRef}
        accept="image/*,image/heic,image/heif"
        capture="environment"
        className="hidden"
        onChange={handleFileChange}
      />
      <input
        type="file"
        ref={docInputRef}
        accept=".pdf,.doc,.docx,.txt"
        className="hidden"
        onChange={handleFileChange}
      />

      <div className="safe-bottom mx-auto w-full max-w-[820px] px-3 pb-3 pt-2 sm:px-5 sm:pb-4 sm:pt-3">
        {/* Attached image preview floating bar with live Canvas Pre-Scan & Crop Chip */}
        {attachedImage && (
          <div className="mb-2.5 animate-fade-in rounded-2xl border border-[#D6FF3A]/40 bg-[var(--kv-panel-bg)] p-2.5 shadow-[0_12px_32px_-8px_rgba(0,0,0,0.8),0_0_25px_-4px_rgba(214,255,58,0.25)] backdrop-blur-2xl">
            <div className="flex items-center gap-3">
              <div className="relative h-14 w-14 shrink-0 overflow-hidden rounded-xl border border-[#D6FF3A]/40 bg-[var(--kv-panel-bg)] shadow-inner">
                <img
                  src={attachedImage.preview}
                  alt="Attached crop"
                  className="h-full w-full object-cover"
                />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={cn(
                      "flex h-2 w-2 rounded-full",
                      attachedImage.scan && (attachedImage.scan.quality_flags?.length || !attachedImage.scan.is_plant)
                        ? "bg-amber-400 animate-pulse"
                        : "bg-[#D6FF3A] animate-pulse"
                    )}
                  />
                  <p className="truncate text-[13px] font-bold text-[var(--kv-ink)]">
                    {attachedImage.file.name || "Crop Leaf Photo"}
                  </p>
                  {attachedImage.scan && (
                    <span
                      className={cn(
                        "rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold",
                        attachedImage.scan.quality_flags?.length || !attachedImage.scan.is_plant
                          ? "border-amber-400/40 bg-amber-500/15 text-amber-200"
                          : "border-emerald-400/35 bg-emerald-500/15 text-emerald-300"
                      )}
                    >
                      {attachedImage.scan.quality_flags?.includes("no_plant_detected")
                        ? (isHi ? "⚠️ पत्ती स्पष्ट नहीं" : isMr ? "⚠️ पान स्पष्ट नाही" : "⚠️ Low Foliage")
                        : attachedImage.scan.quality_flags?.includes("blurry")
                        ? (isHi ? "⚠️ धुंधला फोटो" : isMr ? "⚠️ अंधुक फोटो" : "⚠️ Blurry")
                        : attachedImage.scan.quality_flags?.includes("too_dark")
                        ? (isHi ? "⚠️ अंधेरा फोटो" : isMr ? "⚠️ अंधार फोटो" : "⚠️ Too Dark")
                        : (isHi
                            ? `✓ हरी पत्ती ${Math.round((attachedImage.scan.vegetation_ratio || 0) * 100)}% • स्पष्ट`
                            : isMr
                            ? `✓ हिरवे पान ${Math.round((attachedImage.scan.vegetation_ratio || 0) * 100)}% • स्पष्ट`
                            : `✓ Foliage ${Math.round((attachedImage.scan.vegetation_ratio || 0) * 100)}% • Sharp`)}
                    </span>
                  )}
                </div>
                <p className="tabular mt-0.5 flex flex-wrap items-center gap-1.5 font-mono text-[11px] text-[var(--theme-primary)]">
                  <span>{(attachedImage.file.size / 1024).toFixed(0)} KB</span>
                  {attachedImage.scan?.width && attachedImage.scan?.height && (
                    <>
                      <span>•</span>
                      <span>{attachedImage.scan.width}×{attachedImage.scan.height}</span>
                    </>
                  )}
                  <span>•</span>
                  <span>
                    {attachedImage.scan?.lesion_coverage_pct != null && attachedImage.scan.is_plant
                      ? (isHi
                          ? `पिक्सेल स्कैन ~${attachedImage.scan.lesion_coverage_pct}% क्षेत्र`
                          : isMr
                          ? `प्राथमिक स्कॅन ~${attachedImage.scan.lesion_coverage_pct}% बाधित`
                          : `Pre-scan ~${attachedImage.scan.lesion_coverage_pct}% affected`)
                      : "AI Vision Spectral Scan Ready"}
                  </span>
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  if (attachedImage?.preview) {
                    try { URL.revokeObjectURL(attachedImage.preview); } catch {}
                  }
                  onAttachImage?.(null);
                }}
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] transition hover:border-red-500/40 hover:bg-red-500/20 hover:text-red-300 active:scale-95"
                aria-label="Remove attached image"
                title="Remove image"
              >
                ✕
              </button>
            </div>
            {/* Quick crop context selector pill strip */}
            <div className="mt-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar pt-1 border-t border-[var(--kv-panel-border)]">
              <span className="shrink-0 text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
                {isHi ? "फसल:" : isMr ? "पीक:" : "Crop:"}
              </span>
              {QUICK_CROP_HINTS.map((c) => {
                const active = (attachedImage.cropHint || "") === c.id;
                const label = isHi ? c.hi : isMr ? c.mr : c.en;
                return (
                  <button
                    key={c.id || "auto"}
                    type="button"
                    onClick={() => onAttachImage?.({ ...attachedImage, cropHint: c.id || null })}
                    className={cn(
                      "shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition",
                      active
                        ? "border-[#D6FF3A] bg-[#D6FF3A]/20 text-[#D6FF3A] font-bold"
                        : "border-[var(--kv-menu-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] hover:border-[#D6FF3A]/40 hover:text-[var(--kv-ink)]"
                    )}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* ═══ QUICK-ACTION SUGGESTION CHIPS (FLOATING ABOVE COCKPIT) ═══ */}
        {!value && !attachedImage && (
          <div className="mb-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar px-1">
            <button
              type="button"
              onClick={() => {
                const text = isMr ? "कापूस बोंड अळी फवारणी डोस काय आहे?" : isHi ? "कपास गुलाबी इल्ली स्प्रे डोज क्या है?" : "What is the spray dose for cotton pink bollworm?";
                onChange(text);
                ref.current?.focus();
              }}
              className="kv-chip kv-chip--lime inline-flex shrink-0 items-center gap-1.5 transition hover:border-[#D6FF3A]/30 hover:bg-[#D6FF3A]/10 hover:text-[var(--theme-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0"
            >
              <span>🐛</span>
              <span>{isMr ? "फवारणी डोस" : isHi ? "कीटनाशक डोज" : "Spray Dose"}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                const text = isMr ? "माझ्या भागातील या आठवड्याचा हवामान अंदाज काय आहे?" : isHi ? "मेरे क्षेत्र में इस सप्ताह का मौसम पूर्वानुमान क्या है?" : "What is this week's weather forecast?";
                onChange(text);
                ref.current?.focus();
              }}
              className="kv-chip kv-chip--sky inline-flex shrink-0 items-center gap-1.5 transition hover:border-sky-400/30 hover:bg-sky-500/10 hover:text-[var(--theme-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0"
            >
              <span>🌦️</span>
              <span>{isMr ? "हवामान अंदाज" : isHi ? "मौसम अनुमान" : "Weather"}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                const text = isMr ? "महाराष्ट्रातील आजचे ताजे APMC सोयाबीन व कापूस बाजार भाव दाखवा" : isHi ? "आज के सोयाबीन और कपास मंडी भाव क्या हैं?" : "Show today's APMC mandi rates";
                onChange(text);
                ref.current?.focus();
              }}
              className="kv-chip kv-chip--emerald inline-flex shrink-0 items-center gap-1.5 transition hover:border-emerald-400/30 hover:bg-emerald-500/10 hover:text-[var(--theme-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0"
            >
              <span>📈</span>
              <span>{isMr ? "APMC बाजार भाव" : isHi ? "ताजा मंडी भाव" : "Mandi Rates"}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                const text = isMr ? "नमो शेतकरी महासन्मान निधी योजनेचा हप्ता व अर्जाची पद्धत सांगा" : isHi ? "नमो शेतकरी योजना आवेदन व किश्त स्थिति बताएं" : "How to apply for Namo Shetkari scheme?";
                onChange(text);
                ref.current?.focus();
              }}
              className="kv-chip kv-chip--amber inline-flex shrink-0 items-center gap-1.5 transition hover:border-amber-400/30 hover:bg-amber-500/10 hover:text-[var(--theme-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0"
            >
              <span>🏛️</span>
              <span>{isMr ? "शासकीय योजना" : isHi ? "सरकारी योजना" : "Govt Schemes"}</span>
            </button>
          </div>
        )}

        {/* ═══ EXPANDING MULTI-LINE CHAT COMPOSER COCKPIT ═══ */}
        <div className="relative">
          <div className="glass-cockpit-halo" />
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className={cn(
              "glass-cockpit group relative flex flex-col rounded-[26px] transition-all duration-300 focus-within:border-[var(--theme-primary)] sm:rounded-[28px]",
              isDragging && "border-[#D6FF3A] bg-[var(--kv-menu-bg)] shadow-[0_0_32px_rgba(214,255,58,0.4)]"
            )}
          >
            {/* Multi-line Editor Textarea Area */}
            <div className="relative min-w-0 flex-1 px-4 pt-3 sm:px-4 sm:pt-3.5">
              {!value && !placeholderProp && !attachedImage && (
                <div
                  className={cn(
                    "pointer-events-none absolute inset-x-4 top-3 flex items-center text-[15px] sm:text-[15.5px] transition-all duration-300 font-[450]",
                    phFade ? "opacity-100 translate-y-0" : "opacity-0 translate-y-1",
                    "text-[var(--kv-ink-dim)]"
                  )}
                  aria-hidden
                >
                  <span className="truncate tracking-tight">{activePlaceholder}</span>
                </div>
              )}
              <textarea
                ref={ref}
                rows={1}
                value={value}
                disabled={disabled || loading}
                onPaste={handlePaste}
                onChange={(e) => onChange(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && enterToSend) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                placeholder={placeholderProp || (value || attachedImage ? "" : " ")}
                aria-label="Message"
                enterKeyHint={enterToSend ? "send" : "enter"}
                inputMode="text"
                className="relative z-10 max-h-[180px] min-h-[44px] w-full resize-none bg-transparent text-[15.5px] sm:text-[15px] font-[450] leading-relaxed text-[var(--kv-ink)] outline-none placeholder:text-[var(--kv-ink-dim)] disabled:opacity-50"
              />
            </div>

            {/* Bottom Action Bar: Plus Drawer on Left, Mic & Send on Right */}
            <div className="relative flex items-center justify-between px-2 pb-2 pt-1 sm:px-3 sm:pb-2.5">
              {/* Left: Plus Attachment Button with Vertical Floating Drawer */}
              <div className="relative" ref={menuRef}>
                <button
                  type="button"
                  aria-label="Add attachment"
                  title={isMr ? "फोटो, कॅमेरा किंवा लक्षण जोडा" : isHi ? "फोटो, कैमरा या लक्षण जोड़ें" : "Attach Photo, Camera, or Diagnostics"}
                  onClick={() => setMenuOpen((v) => !v)}
                  className={cn(
                    "relative flex h-10 w-10 sm:h-10 sm:w-10 shrink-0 items-center justify-center rounded-full border transition-all duration-300",
                    menuOpen
                      ? "border-[#D6FF3A] bg-[#D6FF3A]/20 text-[var(--theme-primary)] shadow-[0_0_16px_rgba(214,255,58,0.4)] rotate-45"
                      : attachedImage
                      ? "border-emerald-400 bg-emerald-500/20 text-emerald-300"
                      : "border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] hover:border-[#D6FF3A]/50 hover:bg-[#D6FF3A]/10 hover:text-[var(--theme-primary)]"
                  )}
                  disabled={disabled || loading}
                >
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="12" y1="5" x2="12" y2="19" />
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                </button>

                {/* ═══ VERTICAL FLOATING ATTACHMENT MENU (UPPER DRAWER) ═══ */}
                {menuOpen && (
                  <div className="absolute bottom-[calc(100%+12px)] left-0 z-50 w-72 sm:w-80 rounded-3xl border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] p-3 shadow-[0_24px_70px_rgba(0,0,0,0.95),0_0_35px_rgba(0,201,80,0.2)] backdrop-blur-3xl transition-colors hover:border-emerald-500/40 focus-within:border-emerald-500/40 animate-[slide-up_0.2s_cubic-bezier(0.22,1,0.36,1)]">
                    <div className="pointer-events-none absolute -bottom-2 left-4 h-3 w-3 rotate-45 border-b border-r border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)]" />

                    <div className="px-3 py-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-400 flex items-center justify-between">
                      <span>{isMr ? "पर्याय निवडा" : isHi ? "विकल्प चुनें" : "Attach or Inspect"}</span>
                      <span className="font-mono text-[10px] text-[var(--kv-ink-dim)]">AI Krushi</span>
                    </div>

                    <div className="mt-1.5 space-y-1">
                      {/* Camera */}
                      <button
                        type="button"
                        onClick={() => {
                          setMenuOpen(false);
                          cameraInputRef.current?.click();
                        }}
                        className="w-full flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-left text-[13.5px] font-semibold text-[var(--kv-ink)] hover:bg-emerald-500/15 hover:text-[var(--kv-ink)] transition group"
                      >
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400 group-hover:bg-emerald-400 group-hover:text-black transition text-lg">
                          📷
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="font-display text-[var(--kv-ink)]">{isMr ? "कॅमेऱ्याने फोटो काढा" : isHi ? "कैमरा से फोटो लें" : "Take Leaf Photo"}</div>
                          <div className="text-[11px] text-[var(--kv-ink-soft)]">{isMr ? "थेट पानावरील रोग तपासणी" : isHi ? "सीधे रोग पहचान" : "Instant leaf diagnosis"}</div>
                        </div>
                      </button>

                      {/* Gallery / File */}
                      <button
                        type="button"
                        onClick={() => {
                          setMenuOpen(false);
                          fileInputRef.current?.click();
                        }}
                        className="w-full flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-left text-[13.5px] font-semibold text-[var(--kv-ink)] hover:bg-lime-500/15 hover:text-[var(--kv-ink)] transition group"
                      >
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#D6FF3A]/15 text-[var(--theme-primary)] group-hover:bg-[#D6FF3A] group-hover:text-black transition text-lg">
                          🖼️
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="font-display text-[var(--kv-ink)]">{isMr ? "गॅलरीतून फोटो अपलोड करा" : isHi ? "गैलरी से फोटो अपलोड करें" : "Upload from Gallery"}</div>
                          <div className="text-[11px] text-[var(--kv-ink-soft)]">{isMr ? "JPG, PNG, WebP (१५MB कमाल)" : isHi ? "JPG, PNG (१५MB तक)" : "Photo files up to 15MB"}</div>
                        </div>
                      </button>

                      {/* Quick Symptom Diagnosis Template */}
                      <button
                        type="button"
                        onClick={() => {
                          insertQuickTemplate(
                            isMr
                              ? "माझ्या कापूस पिकावर गुलाबी बोंड अळीचा प्रादुर्भाव झाला आहे, उपाय सांगा."
                              : isHi
                              ? "मेरे कपास की फसल पर गुलाबी इल्ली का प्रकोप हुआ है, उपाय बताएं।"
                              : "My cotton crop has pink bollworm infestation, please suggest control remedies."
                          );
                        }}
                        className="w-full flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-left text-[13.5px] font-semibold text-[var(--kv-ink)] hover:bg-amber-500/15 hover:text-[var(--kv-ink)] transition group"
                      >
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-500/15 text-amber-300 group-hover:bg-amber-400 group-hover:text-black transition text-lg">
                          🌾
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="font-display text-[var(--kv-ink)]">{isMr ? "रोग लक्षण निवड (Quick)" : isHi ? "रोग लक्षण चुनाव" : "Quick Crop Symptoms"}</div>
                          <div className="text-[11px] text-[var(--kv-ink-soft)]">{isMr ? "बोंड अळी, करपा, तेल्या, मोझॅक" : isHi ? "गुलाबी इल्ली, झुलसा, तेलिया" : "Bollworm, Blight, Mosaic"}</div>
                        </div>
                      </button>

                      {/* Voice Query */}
                      <button
                        type="button"
                        onClick={() => {
                          setMenuOpen(false);
                          toggleListening();
                        }}
                        className="w-full flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-left text-[13.5px] font-semibold text-[var(--kv-ink)] hover:bg-red-500/15 hover:text-[var(--kv-ink)] transition group"
                      >
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-red-500/15 text-red-400 group-hover:bg-red-400 group-hover:text-black transition text-lg">
                          🎙️
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="font-display text-[var(--kv-ink)]">{isMr ? "व्हॉइसने बोला" : isHi ? "बोलकर पूछें" : "Voice Speech Query"}</div>
                          <div className="text-[11px] text-[var(--kv-ink-soft)]">{isMr ? "मराठी/हिंदीत थेट प्रश्न विचारा" : isHi ? "हिंदी में बोलें" : "Speak in your dialect"}</div>
                        </div>
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* Right: Voice Mic & Send Button with Live Audio Visualizer */}
              <div className="flex items-center gap-2">
                {/* Live Speech Waveform Indicator */}
                {isListening && (
                  <div className="flex items-center gap-1.5 rounded-full border border-red-500/40 bg-red-950/40 px-3 py-1.5 backdrop-blur-xl">
                    <div className="flex items-center gap-0.5">
                      <span className="audio-wave-bar" />
                      <span className="audio-wave-bar" />
                      <span className="audio-wave-bar" />
                      <span className="audio-wave-bar" />
                      <span className="audio-wave-bar" />
                    </div>
                    <span className="font-mono text-[10.5px] font-bold text-red-400">
                      {isHi ? "सुन रहे हैं…" : isMr ? "ऐकत आहे…" : "Listening…"}
                    </span>
                  </div>
                )}

                {/* Mic Button */}
                <button
                  type="button"
                  aria-label={isListening ? "Stop listening" : "Voice input"}
                  title={isListening ? "ऐकणे थांबवा" : isHi ? "बोलकर पूछें (Voice)" : "बोलून विचारा (Voice)"}
                  onClick={toggleListening}
                  className={cn(
                    "relative flex h-10 w-10 sm:h-10 sm:w-10 shrink-0 items-center justify-center rounded-full border transition-all duration-300",
                    isListening
                      ? "border-red-500/60 bg-red-500/20 text-red-400 animate-pulse shadow-[0_0_20px_rgba(239,68,68,0.5)]"
                      : "border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-[var(--theme-primary)]"
                  )}
                  disabled={disabled || loading}
                >
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                    <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                    <line x1="12" y1="19" x2="12" y2="22" />
                  </svg>
                </button>

                {/* Send Button */}
                <button
                  type="button"
                  disabled={!canSend}
                  onClick={handleSend}
                  className={cn(
                    "relative flex h-10 w-10 sm:h-10 sm:w-10 shrink-0 items-center justify-center overflow-hidden rounded-full transition-all duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0",
                    canSend
                      ? "bg-[#D6FF3A] text-black shadow-[0_0_28px_rgba(214,255,58,0.55)] hover:scale-105 active:scale-95 hover:shadow-[0_0_40px_rgba(214,255,58,0.8)]"
                      : "cursor-not-allowed border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-dim)] opacity-40",
                    sendPulse && "send-pop"
                  )}
                  aria-label="Send message"
                >
                  {loading ? (
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-black/20 border-t-black" />
                  ) : (
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden className="relative z-10">
                      <path d="M12 19V5M5 12l7-7 7 7" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Footer micro-tagline */}
        <p className="mt-2.5 flex items-center justify-center gap-2 px-1 text-center text-[10.5px] leading-snug text-[var(--kv-ink-soft)] sm:text-[11px]">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A] shadow-[0_0_6px_rgba(214,255,58,0.5)]" />
            {isHi
              ? "AI विज़न + बहुभाषी कृषि सलाह · फोटो खींचें या अपलोड करें"
              : language === "en"
              ? "AI Vision + Multi-Agent Advisory · Attach or take photo"
              : "AI व्हिजन + बहुभाषिक कृषी सल्ला · फोटो काढा किंवा अपलोड करा"}
          </span>
        </p>
      </div>
    </div>
  );
}
