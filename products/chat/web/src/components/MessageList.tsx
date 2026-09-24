import DOMPurify from "dompurify";
import { useEffect, useRef, useState } from "react";

function safeSanitize(html: string): string {
  try {
    const anyPurify: any = DOMPurify as any;
    const fn = anyPurify?.sanitize ?? anyPurify?.default?.sanitize;
    if (typeof fn === "function") {
      const ctx = anyPurify?.sanitize ? anyPurify : anyPurify?.default;
      return fn.call(ctx, html);
    }
    return html;
  } catch {
    return html;
  }
}
import { useVirtualizer } from "@tanstack/react-virtual";
import type { ChatMessage } from "../types";
import { PremiumAnswer } from "./PremiumAnswer";
import { renderSafeInline, formatMessageTime, formatDateDivider, isDifferentDay } from "../lib/format";
import { cn } from "../lib/cn";

const VIRTUALIZE_THRESHOLD = 30;

export function MessageList({
  messages,
  loading,
  onSend,
  showFollowUps = true,
  showReasoning = false,
  compact = false,
  language = "mr",
  cropPestAnimation = true,
}: {
  messages: ChatMessage[];
  loading: boolean;
  onSend: (q: string, imgBase64?: string | null) => void;
  showFollowUps?: boolean;
  showReasoning?: boolean;
  compact?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
  cropPestAnimation?: boolean;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const [scrollEl, setScrollEl] = useState<HTMLElement | null>(null);
  const [scrollMargin, setScrollMargin] = useState(0);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [speakingId, setSpeakingId] = useState<string | null>(null);

  const isMr = language === "mr" || language === "auto";
  const isHi = language === "hi";

  useEffect(() => {
    const root = listRef.current?.closest(".chat-scroll") as HTMLElement | null;
    if (!root) return;
    setScrollEl(root);
    const gap = listRef.current!.getBoundingClientRect().top - root.getBoundingClientRect().top;
    setScrollMargin(Math.max(0, gap + root.scrollTop));
  }, []);

  // Only autoscroll when user is already near the bottom
  useEffect(() => {
    const root = endRef.current?.closest(".chat-scroll") as HTMLElement | null;
    if (!root) return;
    const nearBottom = root.scrollHeight - root.scrollTop - root.clientHeight < 160;
    if (nearBottom) endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  const lastAssistantIdx = (() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i]?.role === "assistant") return i;
    }
    return -1;
  })();

  const virtualizer = useVirtualizer({
    count: messages.length,
    getScrollElement: () => scrollEl,
    estimateSize: () => 160,
    overscan: 6,
    scrollMargin,
    measureElement: (el) => el.getBoundingClientRect().height,
  });
  const virtualized = messages.length > VIRTUALIZE_THRESHOLD && !!scrollEl;

  const handleCopy = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleSpeak = (text: string, id: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    if (speakingId === id) {
      window.speechSynthesis.cancel();
      setSpeakingId(null);
      return;
    }
    window.speechSynthesis.cancel();
    const cleanText = text.replace(/<[^>]*>?/gm, "").replace(/\*\*/g, "");
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = isHi ? "hi-IN" : isMr ? "mr-IN" : "en-IN";
    utterance.onend = () => setSpeakingId(null);
    utterance.onerror = () => setSpeakingId(null);
    setSpeakingId(id);
    window.speechSynthesis.speak(utterance);
  };

  const renderRow = (m: ChatMessage, i: number) => {
    const msgId = (m as any).id || `msg-${i}-${m.role}`;
    const isLatestAssistant = m.role === "assistant" && i === lastAssistantIdx && !loading;
    const prevMsg = i > 0 ? messages[i - 1] : undefined;
    const showDateDivider = i === 0 || isDifferentDay(prevMsg?.timestamp, m.timestamp);
    const msgTime = formatMessageTime(m.timestamp, language);
    const dateText = formatDateDivider(m.timestamp, language);

    return (
      <div key={msgId} className="w-full">
        {/* ═══ DATE DIVIDER ═══ */}
        {showDateDivider && dateText && (
          <div className="my-6 flex items-center justify-center">
            <div className="flex items-center gap-2 rounded-full border border-white/[0.08] bg-black/40 px-3.5 py-1 text-[11px] font-mono font-medium text-zinc-400 backdrop-blur-xl shadow-sm">
              <span>📅</span>
              <span>{dateText}</span>
            </div>
          </div>
        )}

        <div className={cn("msg-enter flex w-full gap-2.5 sm:gap-4", m.role === "user" ? "justify-end" : "justify-start")}>
          {/* Assistant Avatar */}
          {m.role === "assistant" && (
            <div className="mt-1 hidden h-9 w-9 shrink-0 items-center justify-center rounded-2xl border border-[#D6FF3A]/25 bg-gradient-to-br from-[#D6FF3A]/15 via-emerald-500/10 to-[#040805] text-[16px] shadow-[0_0_16px_-4px_rgba(214,255,58,0.3)] sm:flex backdrop-blur-xl">
              🌿
            </div>
          )}

          <div className={cn("min-w-0", m.role === "user" ? "max-w-[min(94%,30rem)] sm:max-w-[min(82%,36rem)]" : "w-full max-w-full flex-1")}>
            {/* ═══ USER MESSAGE ═══ */}
            {m.role === "user" ? (
              <div className="group flex flex-col items-end">
                <div className="relative overflow-hidden rounded-[22px] rounded-br-[6px] border border-[#D6FF3A]/15 bg-gradient-to-br from-[#1c3224] via-[#14261b] to-[#0f1d14] px-4 py-3 text-[14.5px] leading-relaxed text-zinc-50 shadow-[0_4px_20px_-4px_rgba(0,0,0,0.5),inset_0_1px_0_0_rgba(255,255,255,0.08)] backdrop-blur-2xl transition-all hover:border-[#D6FF3A]/30 sm:px-5 sm:py-3.5 sm:text-[15px]">
                  {m.imageUrl && (
                    <div className="mb-2.5 overflow-hidden rounded-xl border border-white/20 bg-black/50 shadow-inner">
                      <img
                        src={m.imageUrl}
                        alt="Uploaded crop leaf"
                        className="max-h-64 w-auto rounded-xl object-cover ring-1 ring-white/10"
                      />
                    </div>
                  )}
                  <div className="relative whitespace-pre-wrap break-words font-[450] tracking-tight">
                    {m.content}
                  </div>
                </div>

                {/* User Message Meta: Time & Status */}
                <div className="mt-1.5 flex items-center gap-1.5 px-2 font-mono text-[10.5px] text-zinc-500">
                  {msgTime && <span>{msgTime}</span>}
                  <span>•</span>
                  <span className="text-emerald-400/80">✓ Sent</span>
                </div>
              </div>
            ) : m.role === "error" ? (
              /* ═══ ERROR MESSAGE ═══ */
              <div className="group relative overflow-hidden rounded-[22px] border border-amber-500/30 bg-amber-500/10 px-4 py-4 text-amber-100 shadow-[0_4px_24px_-8px_rgba(245,158,11,0.3)] backdrop-blur-[20px] sm:px-6 sm:py-5">
                <div className="flex items-start gap-3">
                  <span className="text-lg">⚠️</span>
                  <div className="min-w-0 flex-1">
                    <div className="text-[14px] font-semibold text-amber-200 leading-relaxed">{m.content}</div>
                    {m.failedQuery && (
                      <button
                        type="button"
                        onClick={() => onSend(m.failedQuery!, (m as any).failedImage || null)}
                        className="mt-3 inline-flex items-center gap-2 rounded-xl bg-[#D6FF3A] px-4 py-2 text-[12px] font-bold text-black shadow-md transition hover:scale-105 active:scale-95"
                      >
                        <span>🔄</span>
                        <span>{isHi ? "पुनः प्रयास करें (Retry)" : isMr ? "पुन्हा प्रयत्न करा (Retry)" : "Retry Query"}</span>
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              /* ═══ ASSISTANT MESSAGE ═══ */
              <div className="flex flex-col">
                <div
                  className={cn(
                    "group relative overflow-hidden rounded-[22px] border backdrop-blur-[24px] transition-all duration-300",
                    isLatestAssistant
                      ? "border-[#D6FF3A]/20 bg-gradient-to-b from-white/[0.05] via-[rgba(12,20,15,0.7)] to-[rgba(6,12,8,0.8)] px-4 py-4 shadow-[0_8px_40px_-12px_rgba(214,255,58,0.18),inset_0_1px_0_0_rgba(255,255,255,0.08)] sm:px-6 sm:py-6"
                      : "border-white/[0.07] bg-[rgba(10,16,12,0.7)] px-4 py-4 shadow-[0_4px_24px_-8px_rgba(0,0,0,0.5)] sm:px-6 sm:py-5 hover:border-white/[0.10]"
                  )}
                >
                  {isLatestAssistant && (
                    <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[#D6FF3A]/[0.02] via-transparent to-emerald-500/[0.02]" />
                  )}

                  {m.data?.premium || m.data?.answer ? (
                    <PremiumAnswer
                      data={m.data}
                      onSend={onSend}
                      showFollowUps={showFollowUps}
                      showReasoning={showReasoning}
                      isLatest={isLatestAssistant}
                      language={language}
                    />
                  ) : (
                    <div
                      className="answer-body prose-kv whitespace-pre-wrap break-words text-[15px] leading-[1.75] text-zinc-100 sm:text-[15.5px]"
                      dangerouslySetInnerHTML={{ __html: safeSanitize(renderSafeInline(m.content || "")) }}
                    />
                  )}
                </div>

                {/* Assistant Message Footer Action Bar */}
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-2 text-[11px] font-mono text-zinc-500">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded-md bg-white/[0.04] px-2 py-0.5 text-[10px] text-zinc-400 border border-white/[0.06]">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                      18.12M Pro
                    </span>
                    {msgTime && <span>{msgTime}</span>}
                  </div>

                  {/* Actions: Copy & TTS Speak */}
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => handleCopy(m.data?.answer || m.content || "", msgId)}
                      className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] text-zinc-400 hover:bg-white/[0.06] hover:text-zinc-200 transition"
                      title="Copy response"
                    >
                      <span>{copiedId === msgId ? "✓" : "📋"}</span>
                      <span className="hidden sm:inline">{copiedId === msgId ? "Copied" : "Copy"}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleSpeak(m.data?.answer || m.content || "", msgId)}
                      className={cn(
                        "inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition",
                        speakingId === msgId
                          ? "bg-emerald-500/20 text-emerald-300 font-bold"
                          : "text-zinc-400 hover:bg-white/[0.06] hover:text-zinc-200"
                      )}
                      title="Read aloud"
                    >
                      <span>{speakingId === msgId ? "⏹️" : "🔊"}</span>
                      <span className="hidden sm:inline">{speakingId === msgId ? "Stop" : "Listen"}</span>
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* User Avatar */}
          {m.role === "user" && (
            <div className="mt-1 hidden h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-white/[0.04] text-[14px] backdrop-blur-xl sm:flex">
              👨‍🌾
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div
      ref={listRef}
      className={cn(
        "mx-auto w-full max-w-[820px] px-3 sm:px-5",
        compact ? "py-4" : "py-5 sm:py-8",
        !virtualized && (compact ? "space-y-5" : "space-y-6 sm:space-y-8")
      )}
    >
      {virtualized ? (
        <div style={{ height: virtualizer.getTotalSize(), position: "relative" }}>
          {virtualizer.getVirtualItems().map((vi) => (
            <div
              key={(messages[vi.index] as any).id || `vmsg-${vi.index}`}
              data-index={vi.index}
              ref={virtualizer.measureElement}
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                width: "100%",
                transform: `translateY(${vi.start - scrollMargin}px)`,
              }}
            >
              <div className={compact ? "pb-5" : "pb-6 sm:pb-8"}>
                {renderRow(messages[vi.index]!, vi.index)}
              </div>
            </div>
          ))}
        </div>
      ) : (
        messages.map((m, i) => renderRow(m, i))
      )}

      {/* Loading Indicator */}
      {loading && (
        <div className="msg-enter flex items-start gap-3 sm:gap-4">
          <div className="mt-1 hidden h-9 w-9 items-center justify-center rounded-2xl border border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A]/20 via-emerald-500/15 to-[#040805] text-[16px] shadow-[0_0_20px_-4px_rgba(214,255,58,0.4)] backdrop-blur-xl sm:flex">
            {cropPestAnimation ? <span className="pest-caterpillar text-[18px]">🐛</span> : "🌿"}
          </div>
          <div className="flex items-center gap-3.5 rounded-[22px] border border-[#D6FF3A]/25 bg-gradient-to-r from-[rgba(10,22,14,0.95)] to-[rgba(6,16,10,0.9)] px-5 py-3.5 shadow-[0_8px_32px_-8px_rgba(0,0,0,0.6),0_0_24px_-6px_rgba(214,255,58,0.2)] backdrop-blur-[24px]">
            {cropPestAnimation ? (
              <div className="pest-avatar !h-7 !w-7">
                <span className="pest-caterpillar !text-[15px]">🐛</span>
              </div>
            ) : (
              <div className="flex items-center gap-1">
                <span className="equalizer-bar" />
                <span className="equalizer-bar" />
                <span className="equalizer-bar" />
              </div>
            )}
            <span className="font-display text-[13.5px] font-bold text-[#D6FF3A] tracking-tight">
              {isHi
                ? "AI कृषि मित्र विश्लेषण कर रहा है…"
                : isMr
                ? "AI कृषी मित्र विश्लेषण करत आहे…"
                : "AI Krushi Mitra is reasoning…"}
            </span>
          </div>
        </div>
      )}

      <div ref={endRef} />
    </div>
  );
}
