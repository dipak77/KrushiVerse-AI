import { useEffect, useRef, useState, useMemo } from "react";
import { cn } from "../lib/cn";

const PLACEHOLDERS_MR = [
  "कापूस बोंड अळी फवारणी डोस विचारा…",
  "या आठवड्याचा हवामान अंदाज…",
  "नमो शेतकरी योजना अर्ज कसा…",
  "सोयाबीन खत मात्रा किती…",
  "आजचे APMC बाजार भाव…",
  "माती NPK परीक्षण कसे…",
];

const PLACEHOLDERS_EN = [
  "Ask about crop spray dose…",
  "Weekly weather forecast…",
  "Government scheme steps…",
  "Soil NPK and fertilizer…",
  "Today's APMC market rates…",
  "Pest control for cotton…",
];

const PLACEHOLDERS_HI = [
  "कपास इल्ली स्प्रे डोज पूछें…",
  "इस सप्ताह का मौसम अनुमान…",
  "नमो शेतकरी योजना आवेदन कैसे…",
  "सोयाबीन उर्वरक मात्रा कितनी…",
  "आज के मंडी भाव…",
  "मृदा NPK परीक्षण कैसे करें…",
];

export function Composer({
  value,
  onChange,
  onSend,
  loading,
  disabled,
  enterToSend = true,
  language = "mr",
  placeholder: placeholderProp,
  onImageUpload,
}: {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  loading?: boolean;
  disabled?: boolean;
  enterToSend?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
  placeholder?: string;
  onImageUpload?: (files: FileList) => void;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const rotating = useMemo(
    () => (language === "en" ? PLACEHOLDERS_EN : language === "hi" ? PLACEHOLDERS_HI : PLACEHOLDERS_MR),
    [language]
  );
  const [phIndex, setPhIndex] = useState(0);
  const [phFade, setPhFade] = useState(true);

  useEffect(() => {
    if (value.trim() || placeholderProp) return;
    const id = window.setInterval(() => {
      setPhFade(false);
      window.setTimeout(() => {
        setPhIndex((i) => (i + 1) % rotating.length);
        setPhFade(true);
      }, 180);
    }, 4200);
    return () => clearInterval(id);
  }, [value, rotating.length, placeholderProp]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [value]);

  const canSend = Boolean(value.trim()) && !loading && !disabled;
  const activePlaceholder = placeholderProp || rotating[phIndex % rotating.length] || "Message Krushi Mitra…";
  const fileRef = useRef<HTMLInputElement>(null);

  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<any>(null);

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

      <div className="safe-bottom mx-auto w-full max-w-[760px] px-3 pb-3 pt-1 sm:px-5 sm:pb-5 sm:pt-2">
        <div
          className={cn(
            "composer-box group relative flex items-end gap-2 rounded-[26px] border px-2.5 py-2 transition-all duration-300 sm:gap-2.5 sm:rounded-[28px] sm:px-3 sm:py-2.5",
            "border-white/[0.08] bg-[rgba(12,18,14,0.86)] backdrop-blur-[32px] backdrop-saturate-[160%]",
            "shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06),0_8px_40px_-12px_rgba(0,0,0,0.7),0_0_0_1px_rgba(255,255,255,0.03)_inset]",
            "focus-within:border-[#D6FF3A]/40 focus-within:shadow-[inset_0_1px_0_0_rgba(255,255,255,0.08),0_0_0_1px_rgba(214,255,58,0.15)_inset,0_12px_48px_-8px_rgba(0,0,0,0.6),0_0_40px_-10px_rgba(214,255,58,0.25)]",
            "hover:border-white/[0.12] hover:bg-[rgba(14,22,16,0.9)]"
          )}
        >
          {/* Lime inner glow on focus */}
          <div className="pointer-events-none absolute inset-0 rounded-[inherit] opacity-0 transition-opacity duration-300 group-focus-within:opacity-100">
            <div className="absolute inset-0 rounded-[inherit] bg-gradient-to-b from-[#D6FF3A]/[0.06] to-transparent" />
          </div>

          {/* Voice input mic button */}
          <button
            type="button"
            aria-label={isListening ? "Stop listening" : "Voice input"}
            title={isListening ? "ऐकणे थांबवा" : language === "hi" ? "बोलकर पूछें" : "बोलून विचारा (Voice)"}
            onClick={toggleListening}
            className={cn(
              "relative mb-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition-all duration-300 sm:h-12 sm:w-12",
              isListening
                ? "border-red-500/50 bg-red-500/20 text-red-400 animate-pulse shadow-[0_0_20px_rgba(239,68,68,0.4)]"
                : "border-white/[0.08] bg-white/[0.04] text-zinc-300 hover:border-[#D6FF3A]/40 hover:bg-[#D6FF3A]/10 hover:text-[#D6FF3A]"
            )}
            disabled={disabled || loading}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" y1="19" x2="12" y2="22" />
            </svg>
          </button>

          <div className="relative min-w-0 flex-1">
            {!value && !placeholderProp && (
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
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && enterToSend) {
                  e.preventDefault();
                  if (canSend) onSend();
                }
              }}
              placeholder={placeholderProp || (value ? "" : " ")}
              aria-label="Message"
              className="relative z-10 max-h-[168px] min-h-[48px] w-full resize-none bg-transparent px-3 py-3 text-[14.5px] font-[450] leading-relaxed text-zinc-100 outline-none placeholder:text-zinc-600 disabled:opacity-50 sm:min-h-[52px] sm:px-3.5 sm:text-[15px]"
            />
          </div>

          <button
            type="button"
            disabled={!canSend}
            onClick={onSend}
            className={cn(
              "btn-lime relative mb-1 flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-full transition-all duration-300 sm:h-12 sm:w-12",
              canSend
                ? "shadow-[0_0_0_1px_rgba(214,255,58,0.3)_inset,0_1px_0_0_rgba(255,255,255,0.6)_inset,0_10px_30px_-10px_rgba(214,255,58,0.6),0_0_40px_-10px_rgba(214,255,58,0.35)] hover:shadow-[0_0_0_1px_rgba(214,255,58,0.5)_inset,0_1px_0_0_rgba(255,255,255,0.7)_inset,0_14px_36px_-12px_rgba(214,255,58,0.7),0_0_60px_-15px_rgba(214,255,58,0.5)] hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.97]"
                : "bg-white/[0.06] text-zinc-600 border border-white/[0.06]"
            )}
            aria-label="Send"
          >
            {loading ? (
              <span className="h-5 w-5 animate-spin rounded-full border-2 border-black/20 border-t-black" />
            ) : (
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden className="relative z-10">
                <path d="M12 5v14M5 12l7-7 7 7" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            )}
          </button>
        </div>

        <p className="mt-2.5 flex items-center justify-center gap-2 px-1 text-center text-[10px] leading-snug text-zinc-500 sm:text-[11px]">
          <span className="hidden h-px w-8 bg-gradient-to-r from-transparent to-white/10 sm:inline-block" />
          <span className="inline-flex items-center gap-1.5">
            <span className="h-1 w-1 rounded-full bg-emerald-400/60" />
            {language === "hi"
              ? `सामान्य कृषि मार्गदर्शन · फोटो संदर्भ मात्र · ${enterToSend ? "Enter से भेजें" : "भेजने के लिए क्लिक करें"}`
              : language === "en"
              ? `General agri guidance · images are reference only · ${enterToSend ? "Enter to send" : "Click send"}`
              : `सामान्य कृषी मार्गदर्शन · चित्रे संदर्भासाठी · ${enterToSend ? "Enter दाबून पाठवा" : "पाठवण्यासाठी क्लिक करा"}`}
          </span>
          <span className="hidden h-px w-8 bg-gradient-to-l from-transparent to-white/10 sm:inline-block" />
        </p>
        <p className="mt-1 text-center text-[10px] leading-snug text-zinc-600">{language === "hi" ? "यह फोटो विश्लेषण नहीं — संदर्भ चित्रे मात्र" : language === "en" ? "Not a photo diagnosis — reference images only" : "हा फोटो विश्लेषण नाही, संदर्भासाठी आहे"}</p>
      </div>
    </div>
  );
}
