import { useEffect, useRef } from "react";
import type { ChatMessage } from "../types";
import { PremiumAnswer } from "./PremiumAnswer";
import { renderSafeInline } from "../lib/format";
import { cn } from "../lib/cn";

export function MessageList({
  messages,
  loading,
  onSend,
  showFollowUps = true,
  showReasoning = false,
  compact = false,
}: {
  messages: ChatMessage[];
  loading: boolean;
  onSend: (q: string) => void;
  showFollowUps?: boolean;
  showReasoning?: boolean;
  compact?: boolean;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  const lastAssistantIdx = (() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i]?.role === "assistant") return i;
    }
    return -1;
  })();

  return (
    <div
      className={cn(
        "mx-auto w-full max-w-[720px] px-3 sm:px-5",
        compact ? "space-y-5 py-4" : "space-y-6 py-5 sm:space-y-9 sm:py-8"
      )}
    >
      {messages.map((m, i) => {
        const isLatestAssistant = m.role === "assistant" && i === lastAssistantIdx && !loading;
        return (
          <div
            key={i}
            className={cn(
              "msg-enter flex w-full gap-2.5 sm:gap-3.5",
              m.role === "user" ? "justify-end" : "justify-start"
            )}
          >
            {m.role === "assistant" && (
              <div className="mt-1 hidden h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-emerald-500/20 to-emerald-700/10 text-sm ring-1 ring-emerald-500/30 sm:flex">
                🌿
              </div>
            )}

            <div
              className={cn(
                "min-w-0",
                m.role === "user"
                  ? "max-w-[min(92%,28rem)] sm:max-w-[min(82%,34rem)]"
                  : "w-full max-w-full flex-1"
              )}
            >
              {m.role === "user" ? (
                <div className="rounded-2xl rounded-br-md bg-gradient-to-br from-[#1a2e22] to-[#14241b] px-3.5 py-2.5 text-[14.5px] leading-relaxed text-zinc-50 shadow-[0_2px_12px_rgba(0,0,0,0.2)] ring-1 ring-white/[0.04] sm:px-4 sm:py-3 sm:text-[15px]">
                  <div className="whitespace-pre-wrap break-words">{m.content}</div>
                </div>
              ) : (
                <div
                  className={cn(
                    "rounded-2xl border px-3.5 py-3.5 sm:rounded-[1.25rem] sm:px-5 sm:py-5",
                    isLatestAssistant
                      ? "border-emerald-500/15 bg-gradient-to-b from-white/[0.04] to-white/[0.015] shadow-[0_8px_32px_-12px_rgba(0,201,80,0.12)]"
                      : "border-white/[0.06] bg-white/[0.025]"
                  )}
                >
                  {m.data?.premium || m.data?.answer ? (
                    <PremiumAnswer
                      data={m.data}
                      onSend={onSend}
                      showFollowUps={showFollowUps}
                      showReasoning={showReasoning}
                      isLatest={isLatestAssistant}
                    />
                  ) : (
                    <div
                      className="answer-body whitespace-pre-wrap break-words text-[15px] leading-[1.72] text-zinc-100 sm:text-[15.5px]"
                      dangerouslySetInnerHTML={{
                        __html: renderSafeInline(m.content || ""),
                      }}
                    />
                  )}
                </div>
              )}
            </div>
          </div>
        );
      })}

      {loading && (
        <div className="msg-enter flex items-start gap-2.5 sm:gap-3.5">
          <div className="mt-1 hidden h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-emerald-500/20 to-emerald-700/10 text-sm ring-1 ring-emerald-500/30 sm:flex">
            🌿
          </div>
          <div className="flex items-center gap-2 rounded-2xl border border-white/[0.06] bg-white/[0.03] px-4 py-3.5">
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            <span className="ml-1 text-[12px] text-zinc-500">विचार करत आहे…</span>
          </div>
        </div>
      )}
      {/* Extra scroll room so follow-ups + composer don't collide */}
      <div ref={endRef} className="h-6 sm:h-8" />
    </div>
  );
}
