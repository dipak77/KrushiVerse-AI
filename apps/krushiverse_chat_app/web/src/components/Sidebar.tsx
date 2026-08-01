import type { Session, UserInfo } from "../types";
import { cn } from "../lib/cn";

export function Sidebar({
  open,
  onClose,
  sessions,
  currentId,
  onSelect,
  onNew,
  search,
  onSearch,
  user,
  onLogin,
  onAccount,
  healthOk,
}: {
  open: boolean;
  onClose: () => void;
  sessions: Session[];
  currentId: string;
  onSelect: (id: string) => void;
  onNew: () => void;
  search: string;
  onSearch: (v: string) => void;
  user: UserInfo | null;
  onLogin: () => void;
  onAccount: () => void;
  healthOk: boolean | null;
}) {
  return (
    <>
      {open && (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm md:hidden"
          aria-label="Close sidebar"
          onClick={onClose}
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-[280px] flex-col border-r border-zinc-800/80 bg-grok-rail transition-transform duration-300 md:static md:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex items-center justify-between gap-2 border-b border-zinc-800/80 px-4 py-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-lg">
              🌿
            </div>
            <div className="min-w-0">
              <div className="truncate font-display text-sm font-bold text-white">AI Krushi Mitra</div>
              <div className="font-mono text-[10px] text-zinc-500">DipTech AI · Grok shell</div>
            </div>
          </div>
          <button type="button" className="md:hidden text-zinc-500" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="space-y-3 p-3">
          <button
            type="button"
            onClick={onNew}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 py-2.5 text-sm font-bold text-black transition hover:bg-emerald-400"
          >
            <span className="text-lg leading-none">+</span> New chat
          </button>
          <input
            value={search}
            onChange={(e) => onSearch(e.target.value)}
            placeholder="Search chats…"
            className="w-full rounded-xl border border-zinc-800 bg-black/40 px-3 py-2 text-xs text-zinc-200 outline-none placeholder:text-zinc-600 focus:border-emerald-500/40"
          />
        </div>

        <div className="flex-1 overflow-y-auto px-2 scrollbar-thin">
          <div className="px-2 pb-2 font-mono text-[10px] uppercase tracking-wider text-zinc-600">History</div>
          <div className="space-y-0.5 pb-4">
            {sessions.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => onSelect(s.id)}
                className={cn(
                  "flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-left text-xs transition",
                  s.id === currentId
                    ? "bg-emerald-500/15 text-emerald-200"
                    : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                )}
              >
                <span className="opacity-60">💬</span>
                <span className="truncate">{s.title || "Untitled"}</span>
              </button>
            ))}
            {sessions.length === 0 && (
              <p className="px-3 py-6 text-center text-xs text-zinc-600">No chats yet</p>
            )}
          </div>
        </div>

        <div className="border-t border-zinc-800/80 p-3">
          <div className="mb-2 flex items-center gap-2 px-1 font-mono text-[10px] text-zinc-600">
            <span
              className={cn(
                "h-1.5 w-1.5 rounded-full",
                healthOk === null ? "bg-zinc-600" : healthOk ? "bg-emerald-400" : "bg-amber-400"
              )}
            />
            API {healthOk === null ? "…" : healthOk ? "online" : "offline"}
          </div>
          {user ? (
            <button
              type="button"
              onClick={onAccount}
              className="flex w-full items-center gap-2.5 rounded-xl border border-zinc-800 bg-black/30 p-2 text-left hover:border-zinc-700"
            >
              {user.photoURL ? (
                <img src={user.photoURL} alt="" className="h-8 w-8 rounded-full object-cover" />
              ) : (
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-500/20 text-xs font-bold text-emerald-400">
                  {(user.displayName || "?").slice(0, 2).toUpperCase()}
                </div>
              )}
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-semibold text-zinc-200">{user.displayName}</div>
                <div className="truncate text-[10px] text-zinc-500">
                  {user.verified ? "Google ✓" : user.isDemo ? "Demo" : user.email}
                </div>
              </div>
            </button>
          ) : (
            <button
              type="button"
              onClick={onLogin}
              className="w-full rounded-xl border border-emerald-500/30 bg-emerald-500/10 py-2.5 text-xs font-bold text-emerald-300 hover:bg-emerald-500/20"
            >
              Sign in with Google
            </button>
          )}
        </div>
      </aside>
    </>
  );
}
