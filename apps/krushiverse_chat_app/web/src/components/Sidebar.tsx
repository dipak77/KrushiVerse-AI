import { useState } from "react";
import type { Session, UserInfo } from "../types";
import { cn } from "../lib/cn";
import { UserMenu } from "./UserMenu";
import { SessionContextMenu } from "./SessionContextMenu";
import { displaySessionTitle } from "../lib/api";

export function Sidebar({
  open,
  onClose,
  collapsed,
  onToggleCollapse,
  sessions,
  currentId,
  onSelect,
  onNew,
  search,
  onSearch,
  user,
  onLogin,
  onLogout,
  onSettings,
  onHelp,
  onRenameSession,
  onDeleteSession,
  onDuplicateSession,
  healthOk,
}: {
  open: boolean;
  onClose: () => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  sessions: Session[];
  currentId: string;
  onSelect: (id: string) => void;
  onNew: () => void;
  search: string;
  onSearch: (v: string) => void;
  user: UserInfo | null;
  onLogin: () => void;
  onLogout: () => void;
  onSettings: () => void;
  onHelp: () => void;
  onRenameSession: (id: string) => void;
  onDeleteSession: (id: string) => void;
  onDuplicateSession: (id: string) => void;
  healthOk: boolean | null;
}) {
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [ctx, setCtx] = useState<{ id: string; x: number; y: number } | null>(null);

  const width = collapsed ? "w-[68px]" : "w-[280px]";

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
          "fixed inset-y-0 left-0 z-50 flex flex-col border-r border-white/[0.06] bg-[#060c08]/96 backdrop-blur-2xl transition-all duration-300 md:static md:translate-x-0",
          width,
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand row */}
        <div
          className={cn(
            "flex h-12 items-center gap-2 border-b border-white/[0.05] px-3 sm:h-14",
            collapsed && "justify-center px-2"
          )}
        >
          {!collapsed && (
            <div className="flex min-w-0 flex-1 items-center gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/12 text-base shadow-[0_0_24px_-6px_rgba(0,201,80,0.5)]">
                🌿
              </div>
              <div className="min-w-0">
                <div className="brand-text truncate text-[13px] font-bold">AI Krushi Mitra</div>
                <div className="font-mono text-[9px] text-zinc-600">DipTech AI</div>
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={onToggleCollapse}
            className="hidden rounded-lg p-2 text-zinc-500 hover:bg-white/5 hover:text-zinc-300 md:inline-flex"
            title={collapsed ? "Expand" : "Collapse"}
          >
            {collapsed ? "»" : "«"}
          </button>
          <button
            type="button"
            className="rounded-lg p-2 text-zinc-500 hover:bg-white/5 md:hidden"
            onClick={onClose}
          >
            ✕
          </button>
        </div>

        <div className={cn("px-2.5 pb-2 pt-2.5", collapsed && "px-1.5")}>
          <button
            type="button"
            onClick={onNew}
            className={cn(
              "flex w-full items-center gap-2 rounded-xl bg-emerald-500 py-2.5 text-sm font-bold text-black shadow-[0_0_28px_-8px_rgba(0,201,80,0.7)] transition hover:bg-emerald-400 active:scale-[0.98]",
              collapsed ? "justify-center px-0" : "px-3"
            )}
            title="New chat"
          >
            <span className="text-lg leading-none">＋</span>
            {!collapsed && <span>नवीन संवाद</span>}
          </button>
        </div>

        {!collapsed && (
          <div className="px-2.5 pb-2">
            <div className="relative">
              <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs text-zinc-600">
                ⌕
              </span>
              <input
                value={search}
                onChange={(e) => onSearch(e.target.value)}
                placeholder="Search chats"
                className="w-full rounded-xl border border-white/[0.05] bg-black/25 py-2 pl-8 pr-3 text-xs text-zinc-200 outline-none placeholder:text-zinc-600 focus:border-emerald-500/25"
              />
            </div>
          </div>
        )}

        <div className="flex-1 overflow-y-auto px-2 scrollbar-thin">
          {!collapsed && (
            <div className="px-2 pb-1.5 pt-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-600">
              Chats
            </div>
          )}
          <div className="space-y-0.5 pb-4">
            {sessions.map((s) => (
              <div
                key={s.id}
                className={cn(
                  "group relative flex items-center rounded-xl transition",
                  s.id === currentId
                    ? "bg-emerald-500/12 ring-1 ring-emerald-500/25"
                    : "hover:bg-white/[0.04]"
                )}
              >
                <button
                  type="button"
                  onClick={() => onSelect(s.id)}
                  onContextMenu={(e) => {
                    e.preventDefault();
                    setCtx({ id: s.id, x: e.clientX, y: e.clientY });
                  }}
                  className={cn(
                    "min-w-0 flex-1 truncate px-3 py-2.5 text-left text-[13px]",
                    s.id === currentId
                      ? "font-semibold text-emerald-100"
                      : "text-zinc-400 group-hover:text-zinc-200",
                    collapsed && "px-2 text-center"
                  )}
                  title={displaySessionTitle(s)}
                >
                  {collapsed ? "💬" : displaySessionTitle(s)}
                </button>
                {!collapsed && (
                  <button
                    type="button"
                    className="mr-1 hidden rounded-md px-1.5 py-1 text-zinc-500 hover:bg-white/10 hover:text-zinc-200 group-hover:inline-flex"
                    onClick={(e) => {
                      e.stopPropagation();
                      const r = (e.target as HTMLElement).getBoundingClientRect();
                      setCtx({ id: s.id, x: r.right, y: r.bottom });
                    }}
                    aria-label="Chat options"
                  >
                    ⋯
                  </button>
                )}
              </div>
            ))}
            {sessions.length === 0 && !collapsed && (
              <p className="px-3 py-8 text-center text-xs text-zinc-600">No chats yet</p>
            )}
          </div>
        </div>

        {/* User footer + menu */}
        <div className="relative border-t border-white/[0.06] p-2">
          {!collapsed && (
            <div className="mb-1.5 flex items-center gap-2 px-2 font-mono text-[10px] text-zinc-600">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  healthOk === null ? "bg-zinc-600" : healthOk ? "bg-emerald-400" : "bg-amber-400"
                )}
              />
              {healthOk === null ? "Connecting…" : healthOk ? "Online" : "API offline"}
            </div>
          )}
          <button
            type="button"
            onClick={() => setUserMenuOpen((v) => !v)}
            className={cn(
              "flex w-full items-center gap-2.5 rounded-xl p-2 text-left transition hover:bg-white/[0.06]",
              collapsed && "justify-center"
            )}
          >
            {user?.photoURL ? (
              <img src={user.photoURL} alt="" className="h-8 w-8 rounded-full object-cover" />
            ) : (
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-emerald-500 to-teal-700 text-[11px] font-bold text-white">
                {(user?.displayName || "?").slice(0, 2).toUpperCase()}
              </div>
            )}
            {!collapsed && (
              <>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[13px] font-medium text-zinc-100">
                    {user?.displayName || "Sign in"}
                  </div>
                  <div className="truncate text-[11px] text-zinc-500">
                    {user ? (user.verified ? "Personal" : user.isDemo ? "Local review" : "Account") : "Guest"}
                  </div>
                </div>
                <span className="text-zinc-600">⋯</span>
              </>
            )}
          </button>
          <UserMenu
            open={userMenuOpen}
            onClose={() => setUserMenuOpen(false)}
            user={user}
            onSettings={onSettings}
            onHelp={onHelp}
            onLogin={onLogin}
            onLogout={onLogout}
          />
        </div>
      </aside>

      <SessionContextMenu
        open={!!ctx}
        x={ctx?.x || 0}
        y={ctx?.y || 0}
        onClose={() => setCtx(null)}
        onRename={() => ctx && onRenameSession(ctx.id)}
        onDelete={() => ctx && onDeleteSession(ctx.id)}
        onDuplicate={() => ctx && onDuplicateSession(ctx.id)}
      />
    </>
  );
}
