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
    <div
      className={cn(
        "mx-auto w-full max-w-3xl px-3 sm:px-4",
        compact ? "space-y-4 py-4" : "space-y-6 py-7"
      )}
    >
      {messages.map((m, i) => (
        <div
          key={i}
          className={cn(
            "msg-enter flex gap-3 sm:gap-3.5",
            m.role === "user" ? "justify-end" : "justify-start"
          )}
        >
          {m.role === "assistant" && (
            <div className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl border border-emerald-500/35 bg-emerald-500/15 text-base shadow-glow">
              🌿
            </div>
          )}
          <div
            className={
              m.role === "user"
                ? "max-w-[min(88%,36rem)] rounded-[22px] rounded-br-md border border-emerald-900/30 bg-[#122018] px-4 py-3 text-[14.5px] leading-relaxed text-slate-100 shadow-glass"
                : "min-w-0 max-w-[min(100%,44rem)] flex-1 rounded-[22px] rounded-bl-md border border-emerald-500/20 bg-[#0a140b]/80 px-4 py-4 shadow-glass backdrop-blur-md sm:px-5"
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
                className="whitespace-pre-wrap text-[15px] leading-relaxed text-slate-100"
                dangerouslySetInnerHTML={{
                  __html: renderSafeInline(m.content || m.data?.answer || ""),
                }}
              />
            )}
          </div>
          {m.role === "user" && (
            <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-slate-700 bg-slate-900 text-sm">
              👨‍🌾
            </div>
          )}
        </div>
      ))}

      {loading && (
        <div className="flex items-center gap-3 text-zinc-500">
          <div className="flex h-9 w-9 items-center justify-center rounded-2xl border border-emerald-500/30 bg-emerald-500/10 text-base">
            🌿
          </div>
          <div className="flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-950/40 px-4 py-2">
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="ml-2 font-mono text-[11px] text-emerald-400/80">thinking…</span>
          </div>
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
