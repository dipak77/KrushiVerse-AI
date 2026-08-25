import { useEffect, useRef, useState } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import type { ChatMessage } from "../types";
import { PremiumAnswer } from "./PremiumAnswer";
import { renderSafeInline } from "../lib/format";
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

  useEffect(() => {
    const root = listRef.current?.closest(".chat-scroll") as HTMLElement | null;
    if (!root) return;
    setScrollEl(root);
    // D3: offset of this list inside the scroller — virtual rows are positioned
    // relative to the list, the virtualizer needs the scroller-space offset.
    const gap = listRef.current!.getBoundingClientRect().top - root.getBoundingClientRect().top;
    setScrollMargin(Math.max(0, gap + root.scrollTop));
  }, []);

  // B2: only autoscroll when the user is already near the bottom — re-reading an
  // earlier answer must not be yanked away when a reply arrives.
  useEffect(() => {
    const root = endRef.current?.closest(".chat-scroll") as HTMLElement | null;
    if (!root) return;
    const nearBottom = root.scrollHeight - root.scrollTop - root.clientHeight < 160;
    if (nearBottom) endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  const lastAssistantIdx = (() => { for (let i = messages.length - 1; i >= 0; i--) { if (messages[i]?.role === "assistant") return i; } return -1; })();

  // D3: windowing for long chats — full PremiumAnswer/gallery trees per message
  // made very long sessions degrade sharply. Below the threshold the plain map
  // keeps identical behavior (and keeps tests/simple chats untouched).
  const virtualizer = useVirtualizer({
    count: messages.length,
    getScrollElement: () => scrollEl,
    estimateSize: () => 160,
    overscan: 6,
    scrollMargin,
    measureElement: (el) => el.getBoundingClientRect().height,
  });
  const virtualized = messages.length > VIRTUALIZE_THRESHOLD && !!scrollEl;

  const renderRow = (m: ChatMessage, i: number) => {
    const isLatestAssistant = m.role === "assistant" && i === lastAssistantIdx && !loading;
    return (
      <div key={(m as any).id || `msg-${i}-${m.role}`} className={cn("msg-enter flex w-full gap-3 sm:gap-4", m.role === "user" ? "justify-end" : "justify-start")}>
        {m.role === "assistant" && (
          <div className="mt-1 hidden h-9 w-9 shrink-0 items-center justify-center rounded-[12px] border border-[#D6FF3A]/20 bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 text-[16px] shadow-[0_0_16px_-4px_rgba(214,255,58,0.3)] sm:flex backdrop-blur-xl">🌿</div>
        )}
        <div className={cn("min-w-0", m.role === "user" ? "max-w-[min(92%,28rem)] sm:max-w-[min(82%,36rem)]" : "w-full max-w-full flex-1")}>
          {m.role === "user" ? (
            <div className="group relative overflow-hidden rounded-[20px] rounded-br-[6px] border border-[#D6FF3A]/10 bg-gradient-to-br from-[#1a2e22] via-[#14241b] to-[#0f1a13] px-4 py-3 text-[14.5px] leading-relaxed text-zinc-50 shadow-[0_4px_20px_-4px_rgba(0,0,0,0.4),inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-xl transition-all hover:border-[#D6FF3A]/20 hover:shadow-[0_8px_32px_-8px_rgba(0,0,0,0.5),0_0_20px_-8px_rgba(214,255,58,0.2)] sm:px-5 sm:py-3.5 sm:text-[15px]">
              <div className="absolute inset-0 bg-gradient-to-br from-white/[0.06] to-transparent opacity-0 transition-opacity group-hover:opacity-100" />
              {m.imageUrl && (
                <div className="mb-2.5 overflow-hidden rounded-[14px] border border-white/15 bg-black/40 shadow-inner">
                  <img src={m.imageUrl} alt="Uploaded sample" className="max-h-64 w-auto rounded-[14px] object-cover ring-1 ring-white/10" />
                </div>
              )}
              <div className="relative whitespace-pre-wrap break-words font-[450] tracking-tight">{m.content}</div>
            </div>
          ) : m.role === "error" ? (
            <div className="group relative overflow-hidden rounded-[20px] border border-amber-500/30 bg-amber-500/10 px-4 py-4 text-amber-100 shadow-[0_4px_24px_-8px_rgba(245,158,11,0.3)] backdrop-blur-[20px] sm:rounded-[22px] sm:px-6 sm:py-5">
              <div className="flex items-start gap-3">
                <span className="text-lg">⚠️</span>
                <div className="min-w-0 flex-1">
                  <div className="text-[14px] font-semibold text-amber-200 leading-relaxed">{m.content}</div>
                  {m.failedQuery && (
                    <button
                      type="button"
                      onClick={() => onSend(m.failedQuery!, (m as any).failedImage || null)}
                      className="btn-lime mt-3 inline-flex items-center gap-2 rounded-xl px-4 py-2 text-[12px] font-bold text-black shadow-md transition hover:scale-105 active:scale-95"
                    >
                      <span>🔄</span>
                      <span>{language === "hi" ? "पुनः प्रयास करें (Retry)" : language === "en" ? "Retry Query" : "पुन्हा प्रयत्न करा (Retry)"}</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div
              className={cn(
                "group relative overflow-hidden rounded-[20px] border backdrop-blur-[20px] transition-all duration-500 sm:rounded-[22px]",
                isLatestAssistant
                  ? "border-[#D6FF3A]/15 bg-gradient-to-b from-white/[0.06] to-white/[0.02] px-4 py-4 shadow-[0_8px_40px_-12px_rgba(214,255,58,0.15),inset_0_1px_0_0_rgba(255,255,255,0.06)] sm:px-6 sm:py-6 hover:border-[#D6FF3A]/20 hover:shadow-[0_12px_48px_-16px_rgba(214,255,58,0.2)]"
                  : "border-white/[0.06] bg-[rgba(12,18,14,0.6)] px-4 py-4 shadow-[0_4px_24px_-8px_rgba(0,0,0,0.4)] sm:px-6 sm:py-5 hover:border-white/[0.08] hover:bg-[rgba(14,20,16,0.7)]"
              )}
            >
              {isLatestAssistant && <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[#D6FF3A]/[0.03] via-transparent to-emerald-500/[0.02]" />}
              {m.data?.premium || m.data?.answer ? (
                <PremiumAnswer data={m.data} onSend={onSend} showFollowUps={showFollowUps} showReasoning={showReasoning} isLatest={isLatestAssistant} language={language} />
              ) : (
                <div className="answer-body prose-kv whitespace-pre-wrap break-words text-[15px] leading-[1.75] text-zinc-100 sm:text-[15.5px]" dangerouslySetInnerHTML={{ __html: renderSafeInline(m.content || "") }} />
              )}
            </div>
          )}
        </div>
        {m.role === "user" && <div className="mt-1 hidden h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-[14px] backdrop-blur-xl sm:flex">👨‍🌾</div>}
      </div>
    );
  };

  return (
    <div ref={listRef} className={cn("mx-auto w-full max-w-[760px] px-3 sm:px-5", compact ? "py-4" : "py-5 sm:py-8", !virtualized && (compact ? "space-y-5" : "space-y-6 sm:space-y-8"))}>
      {virtualized ? (
        <div style={{ height: virtualizer.getTotalSize(), position: "relative" }}>
          {virtualizer.getVirtualItems().map((vi) => (
            <div
              key={(messages[vi.index] as any).id || `vmsg-${vi.index}`}
              data-index={vi.index}
              ref={virtualizer.measureElement}
              style={{ position: "absolute", top: 0, left: 0, width: "100%", transform: `translateY(${vi.start - scrollMargin}px)` }}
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
      {loading && (
        <div className="msg-enter flex items-start gap-3 sm:gap-4">
          <div className="mt-1 hidden h-9 w-9 items-center justify-center rounded-[14px] border border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A]/20 via-emerald-500/15 to-[#040805] text-[16px] shadow-[0_0_20px_-4px_rgba(214,255,58,0.4),inset_0_1px_0_rgba(255,255,255,0.15)] backdrop-blur-xl sm:flex">
            {cropPestAnimation ? <span className="pest-caterpillar text-[18px]">🐛</span> : "🌿"}
          </div>
          <div className="flex items-center gap-3.5 rounded-[22px] border border-[#D6FF3A]/25 bg-gradient-to-r from-[rgba(10,22,14,0.92)] to-[rgba(6,16,10,0.85)] px-5 py-3.5 shadow-[0_8px_32px_-8px_rgba(0,0,0,0.6),0_0_24px_-6px_rgba(214,255,58,0.18),inset_0_1px_0_rgba(255,255,255,0.08)] backdrop-blur-[24px]">
            {cropPestAnimation ? (
              <div className="pest-avatar !h-7 !w-7">
                <span className="pest-caterpillar !text-[15px]">🐛</span>
              </div>
            ) : (
              <div className="flex items-center gap-1">
                <span className="equalizer-bar" />
                <span className="equalizer-bar" />
                <span className="equalizer-bar" />
                <span className="equalizer-bar" />
                <span className="equalizer-bar" />
              </div>
            )}
            <div className="flex items-center gap-2">
              <span className="text-[13px] font-semibold tracking-tight text-zinc-100">
                {language === "hi"
                  ? "कृषि AI विचार कर रहा है…"
                  : language === "en"
                  ? "Krushi AI Reasoning…"
                  : "कृषी AI विचार करत आहे…"}
              </span>
              <div className="flex items-center gap-1 pl-1">
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#D6FF3A] [animation-delay:-0.3s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#D6FF3A] [animation-delay:-0.15s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#D6FF3A]" />
              </div>
            </div>
          </div>
        </div>
      )}
      <div ref={endRef} className="h-8 sm:h-12" />
    </div>
  );
}
