import { useEffect, useRef } from "react";
import type { ChatMessage } from "../types";
import { PremiumAnswer } from "./PremiumAnswer";
import { renderSafeInline } from "../lib/format";

export function MessageList({
  messages,
  loading,
  onSend,
}: {
  messages: ChatMessage[];
  loading: boolean;
  onSend: (q: string) => void;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 px-3 py-6 sm:px-4">
      {messages.map((m, i) => (
        <div key={i} className={`msg-enter flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
          {m.role === "assistant" && (
            <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-emerald-500/25 bg-emerald-500/10 text-sm">
              🌿
            </div>
          )}
          <div
            className={
              m.role === "user"
                ? "max-w-[85%] rounded-3xl rounded-br-lg bg-zinc-800/90 px-4 py-3 text-[15px] leading-relaxed text-zinc-100"
                : "max-w-[92%] flex-1 rounded-3xl rounded-bl-lg border border-zinc-800/80 bg-zinc-900/40 px-4 py-4"
            }
          >
            {m.role === "user" ? (
              <div className="whitespace-pre-wrap">{m.content}</div>
            ) : m.data?.premium ? (
              <PremiumAnswer data={m.data} onSend={onSend} />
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
          <div className="flex h-8 w-8 items-center justify-center rounded-full border border-zinc-800 bg-zinc-900 text-sm">
            🌿
          </div>
          <div className="flex items-center gap-1.5 rounded-full border border-zinc-800 bg-zinc-900/60 px-4 py-2">
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="ml-2 font-mono text-[11px]">thinking…</span>
          </div>
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
