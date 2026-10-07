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
import { postFeedback } from "../lib/api";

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
  sessionId,
}: {
  messages: ChatMessage[];
  loading: boolean;
  onSend: (q: string, imgBase64?: string | null) => void;
  showFollowUps?: boolean;
  showReasoning?: boolean;
  compact?: boolean;
  language?: "mr" | "hi" | "en" | "auto";
  cropPestAnimation?: boolean;
  sessionId?: string;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const [scrollEl, setScrollEl] = useState<HTMLElement | null>(null);
  const [scrollMargin, setScrollMargin] = useState(0);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<Record<string, "up" | "down">>({});
  const [feedbackFailed, setFeedbackFailed] = useState<string | null>(null);
  const [pendingFeedback, setPendingFeedback] = useState<Record<string, boolean>>({});
  const [sharedId, setSharedId] = useState<string | null>(null);
  const [showJump, setShowJump] = useState(false);

  // Stable local session id fallback when App has not resolved a real one yet.
  const fallbackSidRef = useRef<string>(
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `sid-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`
  );

  const isMr = language === "mr" || language === "auto";
  const isHi = language === "hi";

  useEffect(() => {
    const root = listRef.current?.closest(".chat-scroll") as HTMLElement | null;
    if (!root) return;
    setScrollEl(root);
    const gap = listRef.current!.getBoundingClientRect().top - root.getBoundingClientRect().top;
    setScrollMargin(Math.max(0, gap + root.scrollTop));
  }, []);

  // Floating "scroll to bottom" pill — only when far away from the latest message.
  useEffect(() => {
    if (typeof window === "undefined") return;
    const root = listRef.current?.closest(".chat-scroll") as HTMLElement | null;
    if (!root) return;
    const evaluate = () => {
      setShowJump(root.scrollHeight - root.scrollTop - root.clientHeight > 240);
    };
    evaluate();
    root.addEventListener("scroll", evaluate, { passive: true });
    return () => root.removeEventListener("scroll", evaluate);
  }, [messages, loading]);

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

  const handleShare = async (text: string, id: string) => {
    const cleanText = text.replace(/<[^>]*>?/gm, "").slice(0, 400);
    const shareData = {
      title: "AI Krushi Mitra — कृषी सल्ला",
      text: `${cleanText}\n\nसविस्तर वाचा: https://chat.aikrushimitra.in`,
      url: "https://chat.aikrushimitra.in",
    };
    if (typeof navigator !== "undefined" && navigator.share) {
      try {
        await navigator.share(shareData);
        setSharedId(id);
        setTimeout(() => setSharedId(null), 2000);
        return;
      } catch {}
    }
    navigator.clipboard.writeText(`${cleanText}\nhttps://chat.aikrushimitra.in`);
    setSharedId(id);
    setTimeout(() => setSharedId(null), 2000);
  };

  const handleFeedback = (id: string, type: "up" | "down", m: ChatMessage) => {
    const sid = sessionId || fallbackSidRef.current;
    setFeedback((prev) => ({ ...prev, [id]: type }));
    setPendingFeedback((prev) => ({ ...prev, [id]: true }));
    const rollback = () => {
      setFeedback((prev) => {
        const next = { ...prev };
        delete next[id];
        return next;
      });
      setFeedbackFailed(id);
      setTimeout(() => setFeedbackFailed(null), 2500);
    };
    void postFeedback({
      sessionId: sid,
      messageId: id,
      verdict: type,
      language,
      traceId: (m as any)?.data?.request_id || (m as any)?.data?.response_id || undefined,
    })
      .then((ok) => {
        if (!ok) rollback();
      })
      .catch(rollback)
      .finally(() => {
        setPendingFeedback((prev) => {
          const next = { ...prev };
          delete next[id];
          return next;
        });
      });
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
            <div className="flex items-center gap-2 rounded-full border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] px-3.5 py-1 text-[11px] font-mono font-medium text-[var(--kv-ink-dim)] backdrop-blur-xl shadow-sm">
              <span>📅</span>
              <span>{dateText}</span>
            </div>
          </div>
        )}

        <div className={cn("msg-enter flex w-full gap-2.5 sm:gap-4", m.role === "user" ? "justify-end" : "justify-start")}>
          {/* Assistant Avatar with Neural Ring */}
          {m.role === "assistant" && (
            <div className="relative mt-1 hidden h-10 w-10 shrink-0 items-center justify-center rounded-2xl border border-[var(--kv-avatar-border)] bg-gradient-to-br from-[var(--kv-avatar-1)] via-emerald-500/20 to-[var(--kv-avatar-2)] text-[18px] sm:flex backdrop-blur-xl group">
              <span className="relative z-10 transition-transform group-hover:scale-110">🌿</span>
              <div className="absolute inset-0 rounded-2xl bg-gradient-to-br from-white/10 to-transparent" />
            </div>
          )}

          <div className={cn("min-w-0", m.role === "user" ? "max-w-[min(94%,30rem)] sm:max-w-[min(82%,36rem)]" : "w-full max-w-full flex-1")}>
            {/* ═══ USER MESSAGE ═══ */}
            {m.role === "user" ? (
              <div className="group flex flex-col items-end">
                <div className="bubble-user relative overflow-hidden rounded-[24px] rounded-br-[6px] px-4 py-3.5 text-[15px] leading-relaxed backdrop-blur-2xl transition-all sm:px-5 sm:py-4">
                  {m.imageUrl && (
                    <div className="mb-3 overflow-hidden rounded-xl border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] shadow-inner">
                      <img
                        src={m.imageUrl}
                        alt="Uploaded crop leaf"
                        className="max-h-72 w-auto rounded-xl object-cover ring-1 ring-white/15 transition-transform hover:scale-[1.02]"
                      />
                    </div>
                  )}
                  <div className="relative whitespace-pre-wrap break-words font-[450] tracking-tight">
                    {m.content}
                  </div>
                </div>

                {/* User Message Meta: Time & Status */}
                <div className="mt-1.5 flex items-center gap-1.5 px-2 font-mono text-[10.5px] text-[var(--kv-ink-dim)]">
                  {msgTime && <span>{msgTime}</span>}
                  <span>•</span>
                  <span className="text-[var(--theme-primary)] font-medium">✓ Sent</span>
                </div>
              </div>
            ) : m.role === "error" ? (
              /* ═══ ERROR MESSAGE ═══ */
              <div className="group relative overflow-hidden rounded-[24px] border border-amber-500/35 bg-gradient-to-br from-amber-500/15 to-amber-950/20 px-4 py-4 text-amber-100 shadow-[0_8px_32px_-8px_rgba(245,158,11,0.35)] backdrop-blur-[24px] sm:px-6 sm:py-5">
                <div className="flex items-start gap-3">
                  <span className="text-xl">⚠️</span>
                  <div className="min-w-0 flex-1">
                    <div className="text-[14.5px] font-semibold text-amber-200 leading-relaxed">{m.content}</div>
                    {m.failedQuery && (
                      <button
                        type="button"
                        onClick={() => onSend(m.failedQuery!, (m as any).failedImage || null)}
                        className="mt-3.5 inline-flex items-center gap-2 rounded-xl bg-[#D6FF3A] px-4 py-2 text-[12.5px] font-bold text-black shadow-md transition hover:scale-105 active:scale-95"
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
                    "group relative overflow-hidden rounded-[24px] backdrop-blur-[28px] transition-all duration-300",
                    isLatestAssistant
                      ? "bubble-ai bubble-ai--latest px-4 py-4 sm:px-6 sm:py-6"
                      : "bubble-ai px-4 py-4 sm:px-6 sm:py-5"
                  )}
                >
                  {isLatestAssistant && (
                    <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[#D6FF3A]/[0.03] via-transparent to-emerald-500/[0.03]" />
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
                      className="answer-body prose-kv whitespace-pre-wrap break-words text-[15px] leading-[1.78] text-[var(--kv-ink)] sm:text-[15.5px]"
                      dangerouslySetInnerHTML={{ __html: safeSanitize(renderSafeInline(m.content || "")) }}
                    />
                  )}
                </div>

                {/* Assistant Message Footer Action Bar */}
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 px-2 text-[11px] font-mono text-[var(--kv-ink-dim)]">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded-md bg-[var(--kv-menu-bg)] px-2.5 py-0.5 text-[10px] font-semibold text-[var(--kv-ink-soft)] border border-[var(--kv-menu-border)] shadow-sm">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                      18.12M Neural Pro
                    </span>
                    {msgTime && <span>{msgTime}</span>}
                  </div>

                  {/* Actions: Copy, Share, Feedback, TTS Speak */}
                  <div className="flex items-center gap-1">
                    {/* Thumbs Up / Down RLHF Feedback */}
                    <div
                      className="mr-1 flex items-center gap-0.5 rounded-lg border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] p-0.5"
                      title={
                        feedbackFailed === msgId
                          ? isMr
                            ? "प्रतिसाद जतन झाला नाही — पुन्हा प्रयत्न करा (Retry)"
                            : isHi
                            ? "फ़ीडबैक सेव नहीं हुआ — फिर से कोशिश करें (Retry)"
                            : "Feedback not saved — tap again to retry"
                          : undefined
                      }
                    >
                      {feedbackFailed === msgId && (
                        <span className="px-0.5 text-[11px] text-amber-400" aria-hidden="true">
                          ⚠
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => handleFeedback(msgId, "up", m)}
                        disabled={pendingFeedback[msgId] === true}
                        aria-pressed={feedback[msgId] === "up"}
                        className={cn(
                          "feedback-btn focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:outline-none",
                          feedback[msgId] === "up" && "bg-emerald-500/20 text-emerald-300 border-emerald-400/40 font-bold"
                        )}
                        title={isMr ? "उपयुक्त उत्तर (Helpful)" : isHi ? "उपयोगी उत्तर (Helpful)" : "Helpful"}
                        aria-label="Thumbs up"
                      >
                        <span>👍</span>
                        {feedback[msgId] === "up" && <span className="text-[10px] hidden sm:inline">उपयुक्त</span>}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleFeedback(msgId, "down", m)}
                        disabled={pendingFeedback[msgId] === true}
                        aria-pressed={feedback[msgId] === "down"}
                        className={cn(
                          "feedback-btn focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:outline-none",
                          feedback[msgId] === "down" && "bg-amber-500/20 text-amber-300 border-amber-400/40 font-bold"
                        )}
                        title={isMr ? "सुधारणा आवश्यक (Not helpful)" : isHi ? "सुधार चाहिए (Not helpful)" : "Not helpful"}
                        aria-label="Thumbs down"
                      >
                        <span>👎</span>
                        {feedback[msgId] === "down" && <span className="text-[10px] hidden sm:inline">सुधारणा</span>}
                      </button>
                    </div>

                    {/* WhatsApp Share Advisory */}
                    <button
                      type="button"
                      onClick={() => handleShare(m.data?.answer || m.content || "", msgId)}
                      className={cn(
                        "inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:outline-none",
                        sharedId === msgId ? "bg-emerald-500/20 text-emerald-300 font-bold" : "text-[var(--kv-ink-dim)] hover:bg-[var(--kv-menu-bg)] hover:text-[var(--kv-ink)]"
                      )}
                      title="Share advisory"
                      aria-label="Share advisory"
                    >
                      <span>{sharedId === msgId ? "✓" : "📲"}</span>
                      <span className="hidden sm:inline">{sharedId === msgId ? "Shared" : "Share"}</span>
                    </button>

                    {/* Copy Response */}
                    <button
                      type="button"
                      onClick={() => handleCopy(m.data?.answer || m.content || "", msgId)}
                      className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] text-[var(--kv-ink-dim)] hover:bg-[var(--kv-menu-bg)] hover:text-[var(--kv-ink)] transition focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:outline-none"
                      title="Copy response"
                      aria-label="Copy response"
                    >
                      <span>{copiedId === msgId ? "✓" : "📋"}</span>
                      <span className="hidden sm:inline">{copiedId === msgId ? "Copied" : "Copy"}</span>
                    </button>

                    {/* Text-to-Speech Speak */}
                    <button
                      type="button"
                      onClick={() => handleSpeak(m.data?.answer || m.content || "", msgId)}
                      className={cn(
                        "inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:outline-none",
                        speakingId === msgId
                          ? "bg-emerald-500/20 text-emerald-300 font-bold"
                          : "text-[var(--kv-ink-dim)] hover:bg-[var(--kv-menu-bg)] hover:text-[var(--kv-ink)]"
                      )}
                      title="Read aloud"
                      aria-label={speakingId === msgId ? "Stop reading aloud" : "Read aloud"}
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
            <div className="mt-1 hidden h-9 w-9 shrink-0 items-center justify-center rounded-2xl border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] text-[15px] backdrop-blur-xl shadow-sm sm:flex">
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
          <div className="mt-1 hidden h-9 w-9 items-center justify-center rounded-2xl border border-[var(--kv-avatar-border)] bg-gradient-to-br from-[var(--kv-avatar-1)] via-emerald-500/20 to-[var(--kv-avatar-2)] text-[16px] backdrop-blur-xl sm:flex">
            {cropPestAnimation ? <span className="pest-caterpillar text-[18px]">🐛</span> : "🌿"}
          </div>
          <div className="flex items-center gap-3.5 rounded-[22px] border border-[var(--kv-ai-border)] bg-gradient-to-r from-[var(--kv-ai-1)] to-[var(--kv-ai-3)] px-5 py-3.5 shadow-[0_8px_32px_-8px_rgba(0,0,0,0.6),0_0_24px_-6px_rgba(214,255,58,0.2)] backdrop-blur-[24px]">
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
            <span className="font-display text-[13.5px] font-bold text-[var(--theme-primary)] tracking-tight">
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

      {/* Floating "jump to latest" pill — sticky over the scroll container */}
      <div className="sticky bottom-4 z-20 h-0">
        <div
          className={cn(
            "absolute bottom-0 right-0 transition-all duration-200",
            showJump ? "pointer-events-auto translate-y-0 opacity-100" : "pointer-events-none translate-y-2 opacity-0"
          )}
        >
          <button
            type="button"
            aria-label="Scroll to latest"
            title={isMr ? "नवीनतम वर जा" : isHi ? "नवीतम तक जाएँ" : "Scroll to latest"}
            tabIndex={showJump ? 0 : -1}
            onClick={() => {
              const root = listRef.current?.closest(".chat-scroll") as HTMLElement | null;
              root?.scrollTo({ top: root.scrollHeight, behavior: "smooth" });
            }}
            className="kv-chip shadow-kv-pop flex h-8 min-w-8 items-center justify-center !px-2.5 !text-[14px]"
          >
            <span aria-hidden="true">↓</span>
          </button>
        </div>
      </div>
    </div>
  );
}
