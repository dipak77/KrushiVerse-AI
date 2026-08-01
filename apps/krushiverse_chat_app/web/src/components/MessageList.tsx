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
  showReasoning = true,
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
        compact ? "space-y-5 py-4" : "space-y-6 py-5 sm:space-y-8 sm:py-8"
      )}
    >
      {messages.map((m, i) => {
        const isLatestAssistant = m.role === "assistant" && i === lastAssistantIdx && !loading;
        return (
          <div
            key={i}
            className={cn(
              "msg-enter flex w-full gap-2.5 sm:gap-3",
              m.role === "user" ? "justify-end" : "justify-start"
            )}
          >
            {m.role === "assistant" && (
              <div className="mt-0.5 hidden h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-500/12 text-sm ring-1 ring-emerald-500/25 sm:flex">
                🌿
              </div>
            )}

            <div
              className={cn(
                "min-w-0",
                m.role === "user"
                  ? "max-w-[min(92%,28rem)] rounded-2xl rounded-br-md bg-[#1a2e22] px-3.5 py-2.5 text-[14px] leading-relaxed text-zinc-50 sm:max-w-[min(85%,32rem)] sm:px-4 sm:py-3 sm:text-[15px]"
                  : "w-full max-w-full flex-1 sm:max-w-[min(100%,40rem)]"
              )}
            >
              {m.role === "user" ? (
                <div className="whitespace-pre-wrap break-words">{m.content}</div>
              ) : (
                <div className="rounded-2xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3.5 sm:px-5 sm:py-4">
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
                      className="whitespace-pre-wrap break-words text-[14.5px] leading-[1.7] text-zinc-100 sm:text-[15.5px]"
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
        <div className="flex items-center gap-2.5 pl-0 sm:pl-0">
          <div className="hidden h-8 w-8 items-center justify-center rounded-full bg-emerald-500/12 text-sm ring-1 ring-emerald-500/25 sm:flex">
            🌿
          </div>
          <div className="flex items-center gap-1.5 rounded-2xl border border-white/[0.06] bg-white/[0.03] px-4 py-3">
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
          </div>
        </div>
      )}
      <div ref={endRef} className="h-1" />
    </div>
  );
}
