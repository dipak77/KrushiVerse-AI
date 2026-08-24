import { useEffect, useRef, useState, useMemo, useCallback } from "react";
import { cn } from "../lib/cn";

export interface AttachedImageData {
  file: File;
  preview: string;
  base64: string;
}

const PLACEHOLDERS_MR = [
  "कापूस बोंड अळी फवारणी डोस विचारा… (किंवा फोटो पेस्ट करा)",
  "या आठवड्याचा हवामान अंदाज…",
  "नमो शेतकरी योजना अर्ज कसा…",
  "सोयाबीन खत मात्रा किती…",
  "पिकाच्या पानाचा फोटो अपलोड करा किंवा पेस्ट करा…",
  "आजचे APMC बाजार भाव…",
];

const PLACEHOLDERS_EN = [
  "Ask crop spray dose… (or paste leaf photo)",
  "Weekly weather forecast…",
  "Upload or paste crop photo for AI vision…",
  "Government scheme steps…",
  "Soil NPK and fertilizer…",
  "Today's APMC market rates…",
];

const PLACEHOLDERS_HI = [
  "कपास इल्ली स्प्रे डोज पूछें… (या फोटो पेस्ट करें)",
  "इस सप्ताह का मौसम अनुमान…",
  "फसल की पत्ती का फोटो अपलोड या पेस्ट करें…",
  "नमो शेतकरी योजना आवेदन कैसे…",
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
  const [isDragging, setIsDragging] = useState(false);

  const rotating = useMemo(
    () => (language === "en" ? PLACEHOLDERS_EN : language === "hi" ? PLACEHOLDERS_HI : PLACEHOLDERS_MR),
    [language]
  );
  const [phIndex, setPhIndex] = useState(0);
  const [phFade, setPhFade] = useState(true);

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

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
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

  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<any>(null);

  // Compress via canvas to ~300KB max 1280px, fix double-memory + revoke on replace
  const processImageFile = useCallback((file: File) => {
    if (!file) return;
    const isImage = file.type.startsWith("image/") || /\.(heic|heif|webp|jpg|jpeg|png)$/i.test(file.name);
    if (!isImage) return;
    if (file.size > 15 * 1024 * 1024) {
      alert(language === "hi" ? "फोटो 15MB से कम होना चाहिए।" : "कृपया 15MB पेक्षा लहान फोटो निवडा.");
      return;
    }
    // Revoke previous preview to prevent leak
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
        canvas.toBlob((blob) => {
          if (!blob) {
            const preview = URL.createObjectURL(file);
            onAttachImage?.({ file, preview, base64: origBase64 });
            return;
          }
          const compressedFile = new File([blob], file.name.replace(/\.[^.]+$/, ".webp") || "crop.webp", { type: "image/webp" });
          const fr2 = new FileReader();
          fr2.onload = (ev2) => {
            const base64 = ev2.target?.result as string;
            const preview = URL.createObjectURL(compressedFile);
            onAttachImage?.({ file: compressedFile, preview, base64 });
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
    }
  };

  // Clipboard image copy-paste listener (Ctrl+V or right-click paste)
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

  return (
    <div className="composer-shell sticky bottom-0 z-30 shrink-0 border-t border-white/[0.05] bg-[#040805]/95 backdrop-blur-[32px] backdrop-saturate-[160%]">
      {/* Hyper premium fade + lime aura */}
      <div className="pointer-events-none absolute inset-x-0 -top-12 h-12 bg-gradient-to-t from-[#040805] via-[#040805]/80 to-transparent" />
      <div className="pointer-events-none absolute inset-x-0 -top-8 h-[1px] bg-gradient-to-r from-transparent via-[#D6FF3A]/20 to-transparent opacity-60" />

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

      <div className="safe-bottom mx-auto w-full max-w-[760px] px-3 pb-3 pt-1 sm:px-5 sm:pb-5 sm:pt-2">
        {/* Attached image preview floating bar */}
        {attachedImage && (
          <div className="mb-2 flex animate-fade-in items-center gap-3 rounded-[18px] border border-[#D6FF3A]/40 bg-[rgba(16,28,20,0.92)] p-2.5 shadow-[0_12px_32px_-8px_rgba(0,0,0,0.7),0_0_20px_-4px_rgba(214,255,58,0.2)] backdrop-blur-2xl">
            <div className="relative h-14 w-14 shrink-0 overflow-hidden rounded-xl border border-[#D6FF3A]/30 bg-black/40 shadow-inner">
              <img
                src={attachedImage.preview}
                alt="Attached crop"
                className="h-full w-full object-cover"
              />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="flex h-2 w-2 rounded-full bg-[#D6FF3A] animate-pulse" />
                <p className="truncate text-[13px] font-bold text-white">
                  {attachedImage.file.name || "Pasted Crop Image"}
                </p>
              </div>
              <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-[#D6FF3A]/80">
                <span>{(attachedImage.file.size / 1024).toFixed(0)} KB</span>
                <span>•</span>
                <span>AI Vision Disease Diagnosis Ready</span>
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
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/5 text-zinc-400 transition hover:border-red-500/40 hover:bg-red-500/20 hover:text-red-300"
              aria-label="Remove attached image"
              title="Remove image"
            >
              ✕
            </button>
          </div>
        )}

        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={cn(
            "composer-box group relative flex items-end gap-1.5 rounded-[26px] border px-2 py-1.5 transition-all duration-300 sm:gap-2 sm:rounded-[28px] sm:px-3 sm:py-2.5",
            isDragging
              ? "border-[#D6FF3A] bg-[rgba(20,36,24,0.95)] shadow-[0_0_32px_rgba(214,255,58,0.4)]"
              : "border-white/[0.08] bg-[rgba(12,18,14,0.86)] backdrop-blur-[32px] backdrop-saturate-[160%]",
            "shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06),0_8px_40px_-12px_rgba(0,0,0,0.7),0_0_0_1px_rgba(255,255,255,0.03)_inset]",
            "focus-within:border-[#D6FF3A]/40 focus-within:shadow-[inset_0_1px_0_0_rgba(255,255,255,0.08),0_0_0_1px_rgba(214,255,58,0.15)_inset,0_12px_48px_-8px_rgba(0,0,0,0.6),0_0_40px_-10px_rgba(214,255,58,0.25)]",
            "hover:border-white/[0.12] hover:bg-[rgba(14,22,16,0.9)]"
          )}
        >
          {/* Lime inner glow on focus */}
          <div className="pointer-events-none absolute inset-0 rounded-[inherit] opacity-0 transition-opacity duration-300 group-focus-within:opacity-100">
            <div className="absolute inset-0 rounded-[inherit] bg-gradient-to-b from-[#D6FF3A]/[0.06] to-transparent" />
          </div>

          {/* Attach file button */}
          <button
            type="button"
            aria-label="Attach leaf photo"
            title={language === "hi" ? "फोटो जोड़ें या पेस्ट करें (Attach/Paste Image)" : "फोटो जोडा किंवा पेस्ट करा (Attach/Paste Image)"}
            onClick={() => fileInputRef.current?.click()}
            className={cn(
              "relative mb-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition-all duration-300 sm:h-11 sm:w-11",
              attachedImage
                ? "border-[#D6FF3A]/50 bg-[#D6FF3A]/20 text-[#D6FF3A]"
                : "border-white/[0.08] bg-white/[0.04] text-zinc-400 hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-[#D6FF3A]"
            )}
            disabled={disabled || loading}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48" />
            </svg>
          </button>

          {/* Camera Capture button — visible on mobile where farmers need it */}
          <button
            type="button"
            aria-label="Capture with Camera"
            title={language === "hi" ? "कैमरा से फोटो लें (Camera)" : "कॅमेराने फोटो काढा (Camera)"}
            onClick={() => cameraInputRef.current?.click()}
            className="relative mb-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-white/[0.04] text-zinc-400 transition-all duration-300 hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-[#D6FF3A] sm:h-11 sm:w-11"
            disabled={disabled || loading}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z" />
              <circle cx="12" cy="13" r="3" />
            </svg>
          </button>

          {/* Voice input mic button */}
          <button
            type="button"
            aria-label={isListening ? "Stop listening" : "Voice input"}
            title={isListening ? "ऐकणे थांबवा" : language === "hi" ? "बोलकर पूछें (Voice)" : "बोलून विचारा (Voice)"}
            onClick={toggleListening}
            className={cn(
              "relative mb-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition-all duration-300 sm:h-11 sm:w-11",
              isListening
                ? "border-red-500/50 bg-red-500/20 text-red-400 animate-pulse shadow-[0_0_20px_rgba(239,68,68,0.4)]"
                : "border-white/[0.08] bg-white/[0.04] text-zinc-400 hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-[#D6FF3A]"
            )}
            disabled={disabled || loading}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" y1="19" x2="12" y2="22" />
            </svg>
          </button>

          <div className="relative min-w-0 flex-1">
            {!value && !placeholderProp && !attachedImage && (
              <div
                className={cn(
                  "pointer-events-none absolute inset-0 flex items-center px-3 py-3 text-[14.5px] transition-all duration-300 sm:px-3.5 sm:text-[15px]",
                  phFade ? "opacity-100 translate-y-0" : "opacity-0 translate-y-1",
                  "text-zinc-500"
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
                  if (canSend) onSend();
                }
              }}
              placeholder={placeholderProp || (value || attachedImage ? "" : " ")}
              aria-label="Message"
              enterKeyHint={enterToSend ? "send" : "enter"}
              inputMode="text"
              className="relative z-10 max-h-[168px] min-h-[44px] w-full resize-none bg-transparent px-3 py-2.5 text-[16px] font-[450] leading-relaxed text-zinc-100 outline-none placeholder:text-zinc-600 disabled:opacity-50 sm:min-h-[48px] sm:px-3.5 sm:text-[15px]"
            />
          </div>

          <button
            type="button"
            disabled={!canSend}
            onClick={onSend}
            className={cn(
              "btn-lime relative mb-1 flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-full transition-all duration-300 sm:h-11 sm:w-11",
              canSend
                ? "shadow-[0_0_0_1px_rgba(214,255,58,0.3)_inset,0_1px_0_0_rgba(255,255,255,0.6)_inset,0_10px_30px_-10px_rgba(214,255,58,0.6),0_0_40px_-10px_rgba(214,255,58,0.35)] hover:shadow-[0_0_0_1px_rgba(214,255,58,0.5)_inset,0_1px_0_0_rgba(255,255,255,0.7)_inset,0_14px_36px_-12px_rgba(214,255,58,0.7),0_0_60px_-15px_rgba(214,255,58,0.5)] hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.97]"
                : "bg-white/[0.06] text-zinc-600 border border-white/[0.06]"
            )}
            aria-label="Send"
          >
            {loading ? (
              <span className="h-5 w-5 animate-spin rounded-full border-2 border-black/20 border-t-black" />
            ) : (
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" aria-hidden className="relative z-10">
                <path d="M12 5v14M5 12l7-7 7 7" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            )}
          </button>
        </div>

        <p className="mt-2 flex items-center justify-center gap-2 px-1 text-center text-[10px] leading-snug text-zinc-500 sm:text-[11px]">
          <span className="hidden h-px w-8 bg-gradient-to-r from-transparent to-white/10 sm:inline-block" />
          <span className="inline-flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A] shadow-[0_0_6px_rgba(214,255,58,0.5)]" />
            {language === "hi"
              ? `AI विजन रोग पहचान + कृषि सलाह · फोटो पेस्ट (Ctrl+V) या अपलोड करें · ${enterToSend ? "Enter से भेजें" : "भेजने के लिए क्लिक करें"}`
              : language === "en"
              ? `AI Vision Disease ID + Advisory · Paste (Ctrl+V) or upload photos · ${enterToSend ? "Enter to send" : "Click send"}`
              : `AI व्हिजन रोग ओळख + कृषी सल्ला · फोटो पेस्ट (Ctrl+V) किंवा अपलोड करा · ${enterToSend ? "Enter दाबून पाठवा" : "पाठवण्यासाठी क्लिक करा"}`}
          </span>
          <span className="hidden h-px w-8 bg-gradient-to-l from-transparent to-white/10 sm:inline-block" />
        </p>
      </div>
    </div>
  );
}
