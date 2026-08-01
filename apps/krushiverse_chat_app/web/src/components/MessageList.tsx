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

  return (
    <div className={cn("mx-auto w-full max-w-3xl px-3 sm:px-4", compact ? "space-y-4 py-4" : "space-y-7 py-8")}>
      {messages.map((m, i) => (
        <div
          key={i}
          className={cn("msg-enter flex gap-3 sm:gap-4", m.role === "user" ? "justify-end" : "justify-start")}
        >
          {m.role === "assistant" && (
            <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-sm ring-1 ring-emerald-500/20">
              🌿
            </div>
          )}
          <div
            className={
              m.role === "user"
                ? "max-w-[min(85%,36rem)] rounded-3xl bg-[#2f2f2f] px-4 py-3 text-[15px] leading-relaxed text-zinc-100"
                : "min-w-0 max-w-[min(100%,42rem)] flex-1 pt-0.5"
            }
          >
            {m.role === "user" ? (
              <div className="whitespace-pre-wrap">{m.content}</div>
            ) : m.data?.premium ? (
              <PremiumAnswer
                data={m.data}
                onSend={onSend}
                showFollowUps={showFollowUps}
                showReasoning={showReasoning}
              />
            ) : (
              <div
                className="whitespace-pre-wrap text-[15px] leading-relaxed text-zinc-200"
                dangerouslySetInnerHTML={{ __html: renderSafeInline(m.content || m.data?.answer || "") }}
              />
            )}
          </div>
        </div>
      ))}

      {loading && (
        <div className="flex items-center gap-3 text-zinc-500">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-500/10 text-sm ring-1 ring-emerald-500/20">
            🌿
          </div>
          <div className="flex items-center gap-1.5 rounded-full bg-white/[0.04] px-4 py-2 ring-1 ring-white/5">
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-zinc-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-zinc-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-zinc-400" />
          </div>
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
