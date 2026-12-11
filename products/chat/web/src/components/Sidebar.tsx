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
  canNew = true,
  search,
  onSearch,
  user,
  language = "mr",
  onLogin,
  onLogout,
  onSwitchAccount,
  onSettings,
  onHelp,
  onRenameSession,
  onDeleteSession,
  onDuplicateSession,
  healthOk,
  onAdminObservability,
}: {
  open: boolean;
  onClose: () => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  sessions: Session[];
  currentId: string;
  onSelect: (id: string) => void;
  onNew: () => void;
  canNew?: boolean;
  search: string;
  onSearch: (v: string) => void;
  user: UserInfo | null;
  language?: "mr" | "hi" | "en" | "auto";
  onLogin: () => void;
  onLogout: () => void;
  onSwitchAccount?: () => void;
  onSettings: () => void;
  onHelp: () => void;
  onRenameSession: (id: string) => void;
  onDeleteSession: (id: string) => void;
  onDuplicateSession: (id: string) => void;
  healthOk: boolean | null;
  onAdminObservability?: () => void;
}) {
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [ctx, setCtx] = useState<{ id: string; x: number; y: number } | null>(null);
  const isAdmin = Boolean(
    user?.email &&
    (user.email.toLowerCase().trim() === "haranedipak@gmail.com" ||
     user.email.toLowerCase().includes("haranedipak"))
  );

  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const t = {
    newChat: { mr: "नवीन संवाद", hi: "नया संवाद", en: "New chat" },
    search: { mr: "संवाद शोधा…", hi: "संवाद खोजें…", en: "Search chats…" },
    chats: { mr: "संवाद", hi: "संवाद", en: "Chats" },
    noChats: { mr: "कोणताही संवाद नाही", hi: "अभी कोई संवाद नहीं है", en: "No chats yet" },
    startNew: { mr: "नवीन संवाद सुरू करा", hi: "नया संवाद शुरू करें", en: "Start a new conversation" },
    connecting: { mr: "जोडत आहे…", hi: "कनेक्ट हो रहा है…", en: "Connecting…" },
    live: { mr: "लाइव्ह • जोडलेले", hi: "लाइव • कनेक्टेड", en: "Live • Connected" },
    offline: { mr: "ऑफलाइन", hi: "ऑफ़लाइन", en: "API offline" },
    guest: { mr: "अतिथी • मोफत", hi: "अतिथि • मुफ़्त", en: "Guest • Free" },
    pro: { mr: "प्रो • सत्यापित", hi: "प्रो • सत्यापित", en: "Pro • Verified" },
    signIn: { mr: "लॉग इन करा", hi: "लॉग इन करें", en: "Sign in" },
  };

  const width = collapsed ? "w-[72px]" : "w-[300px]";

  return (
    <>
      {open && (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-black/40 backdrop-blur-[8px] md:hidden"
          aria-label="Close sidebar"
          onClick={onClose}
        />
      )}
      <aside
        className={cn(
          "sidebar-glass fixed inset-y-0 left-0 z-50 flex h-full max-h-screen flex-col border-r backdrop-blur-[28px] backdrop-saturate-[160%] transition-all duration-500 md:static md:translate-x-0",
          "border-[var(--theme-sidebar-border)] bg-[var(--theme-sidebar)]",
          "shadow-[4px_0_24px_-14px_rgba(0,0,0,0.12)]",
          width,
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Mesh glow behind */}
        <div className="pointer-events-none absolute inset-0 overflow-hidden">
          <div className="absolute -top-24 -left-24 h-64 w-64 rounded-full bg-[radial-gradient(circle_at_center,var(--theme-mesh-1),transparent_70%)] blur-[20px]" />
          <div className="absolute top-1/2 -right-20 h-48 w-48 rounded-full bg-[radial-gradient(circle_at_center,var(--theme-mesh-2),transparent_70%)] blur-[16px]" />
        </div>

        {/* Brand row */}
        <div
          className={cn(
            "sticky top-0 z-20 flex h-[64px] shrink-0 items-center gap-2 border-b border-[var(--theme-sidebar-border)] bg-[var(--theme-sidebar)] px-4 backdrop-blur-xl",
            collapsed && "justify-center px-2"
          )}
        >
          <div className="kv-hairline-shimmer pointer-events-none absolute inset-x-0 bottom-0 h-[1.5px] bg-gradient-to-r from-transparent via-[#0B6B45]/35 via-[#0D9488]/35 to-transparent" />
          {!collapsed ? (
            <button
              type="button"
              onClick={onNew}
              className="group flex min-w-0 flex-1 items-center gap-3 text-left transition-opacity hover:opacity-95"
              title="नवीन संवाद (New Chat / Overview)"
            >
              <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--sidebar-surface-border,var(--kv-chip-border))] bg-[var(--sidebar-surface,var(--kv-chip-bg))] text-[18px] shadow-[0_2px_10px_-3px_rgba(11,107,69,0.22)] transition-all duration-300 group-hover:scale-[1.06] group-hover:border-[var(--sidebar-accent,#059669)]/55 group-hover:shadow-[0_6px_16px_-4px_rgba(11,107,69,0.3)]">
                <span className="relative z-10">🌿</span>
              </div>
              <div className="min-w-0">
                <div className="brand-text truncate text-[14px] font-bold tracking-tight">AI Krushi Mitra</div>
                <div className="flex items-center gap-1.5">
                  <div className="live-dot h-1.5 w-1.5 rounded-full bg-[var(--sidebar-accent,#059669)]" />
                  <span className="font-mono text-[9px] tracking-widest text-[var(--sidebar-muted,var(--kv-ink-dim))]">DipTech AI • 18.12M</span>
                </div>
              </div>
            </button>
          ) : (
            <button
              type="button"
              onClick={onNew}
              className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--sidebar-surface-border,var(--kv-chip-border))] bg-[var(--sidebar-surface,var(--kv-chip-bg))] text-[18px] shadow-[0_2px_10px_-3px_rgba(11,107,69,0.22)] transition-all duration-300 hover:scale-[1.06] hover:border-[var(--sidebar-accent,#059669)]/55"
              title="नवीन संवाद (New Chat / Overview)"
            >
              <span className="relative z-10">🌿</span>
            </button>
          )}
          <button
            type="button"
            onClick={onToggleCollapse}
            className="hidden h-8 w-8 items-center justify-center rounded-lg border border-[var(--sidebar-surface-border,var(--kv-chip-border))] bg-[var(--sidebar-surface,var(--kv-chip-bg))] text-[var(--sidebar-ink-soft,var(--kv-ink-dim))] backdrop-blur-xl transition-all hover:border-[var(--sidebar-accent,var(--theme-primary))]/50 hover:text-[var(--sidebar-ink,var(--kv-ink))] md:inline-flex"
            title={collapsed ? "Expand" : "Collapse"}
          >
            <span className="text-[12px]">{collapsed ? "→" : "←"}</span>
          </button>
          {/* B2: 44px touch target + aria-label on mobile close */}
          <button type="button" aria-label="Close sidebar" className="flex h-11 w-11 items-center justify-center rounded-lg bg-[var(--sidebar-surface,var(--kv-chip-bg))] text-[var(--sidebar-ink-soft,var(--kv-ink-soft))] hover:bg-[var(--sidebar-item-hover,var(--theme-raised))] md:hidden" onClick={onClose}>✕</button>
        </div>

        <div className={cn("relative z-10 px-3 pb-2 pt-4", collapsed && "px-2")}>
          <button
            type="button"
            onClick={onNew}
            disabled={!canNew}
            aria-disabled={!canNew}
            className={cn(
              "btn-lime group relative flex w-full items-center gap-2.5 overflow-hidden rounded-[14px] py-3 text-[13.5px] font-bold tracking-tight transition-all duration-300",
              collapsed ? "justify-center px-0" : "px-4",
              !canNew
                ? "cursor-not-allowed opacity-55 shadow-none"
                : "hover:-translate-y-0.5 active:translate-y-0"
            )}
            title={
              !canNew
                ? langKey === "en"
                  ? "Already on a new session (ask a question to start)"
                  : langKey === "hi"
                  ? "नया सत्र पहले से खुला है (शुरू करने के लिए प्रश्न पूछें)"
                  : "नवीन संवाद आधीच सुरू आहे (सुरुवात करण्यासाठी आधी प्रश्न विचारा)"
                : t.newChat[langKey]
            }
          >
            <span className="relative z-10 flex h-5 w-5 items-center justify-center rounded-full bg-white/20 text-[16px] leading-none ring-1 ring-white/25 transition-transform duration-300 group-hover:rotate-90 group-hover:scale-105">＋</span>
            {!collapsed && <span className="relative z-10">{t.newChat[langKey]}</span>}
          </button>
        </div>

        {!collapsed && (
          <div className="relative z-10 px-3 pb-3">
            <div className="group relative">
              <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[13px] text-[var(--sidebar-muted,var(--kv-ink-dim))] transition-colors group-focus-within:text-[var(--sidebar-accent,var(--theme-primary))]">⌕</span>
              <input
                value={search}
                onChange={(e) => onSearch(e.target.value)}
                placeholder={t.search[langKey]}
                className="h-10 w-full rounded-xl border border-[var(--sidebar-surface-border,var(--kv-chip-border))] bg-[var(--sidebar-surface,var(--theme-surface))] py-2 pl-9 pr-8 text-[13px] text-[var(--sidebar-ink,var(--kv-ink))] outline-none transition-all placeholder:text-[var(--sidebar-muted,var(--kv-ink-dim))] focus:border-[var(--sidebar-accent,var(--theme-primary))] focus:ring-2 focus:ring-[var(--sidebar-accent,var(--theme-primary))]/25"
              />
              {search && (
                <button
                  type="button"
                  aria-label="Clear search"
                  onClick={() => onSearch("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 flex h-5 w-5 items-center justify-center rounded-full bg-[var(--sidebar-item-hover,var(--theme-raised))] text-[10px] text-[var(--sidebar-ink-soft,var(--kv-ink-soft))] hover:text-[var(--sidebar-ink,var(--kv-ink))] transition"
                >
                  ✕
                </button>
              )}
            </div>
          </div>
        )}

        <div className="relative z-10 flex-1 overflow-y-auto px-2.5 scrollbar-thin">
          {!collapsed && <div className="px-2.5 pb-2 pt-1 text-[10px] font-bold uppercase tracking-[0.12em] text-[var(--sidebar-muted,var(--kv-ink-dim))]">{t.chats[langKey]} • {sessions.length}</div>}
          <div className="space-y-1 pb-4">
            {sessions.map((s) => (
              <div
                key={s.id}
                className={cn(
                  "group relative flex items-center overflow-hidden rounded-[12px] border transition-all duration-300",
                  s.id === currentId
                    ? "border-[var(--sidebar-item-active-border,var(--theme-primary)/0.25)] bg-[var(--sidebar-item-active,var(--theme-primary)/0.08)] shadow-sm"
                    : "border-transparent hover:border-[var(--sidebar-surface-border,var(--theme-line))] hover:bg-[var(--sidebar-item-hover,var(--kv-chip-bg))]"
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
                    "min-w-0 flex-1 truncate px-3.5 py-2.5 text-left text-[13px] leading-tight",
                    s.id === currentId ? "font-semibold text-[var(--sidebar-ink,var(--kv-ink))]" : "text-[var(--sidebar-ink-soft,var(--kv-ink-soft))] group-hover:text-[var(--sidebar-ink,var(--kv-ink))]",
                    collapsed && "px-2 text-center"
                  )}
                  title={displaySessionTitle(s)}
                >
                  {collapsed ? "💬" : displaySessionTitle(s)}
                </button>
                {!collapsed && (
                  <button
                    type="button"
                    aria-label={`Chat options: ${displaySessionTitle(s)}`}
                    className={cn(
                      "mr-1 hidden h-11 w-11 items-center justify-center rounded-lg bg-[var(--sidebar-surface,var(--kv-chip-bg))] text-[var(--sidebar-muted,var(--kv-ink-dim))] transition-all hover:bg-[var(--sidebar-item-hover,var(--theme-raised))] hover:text-[var(--sidebar-ink,var(--kv-ink))]",
                      "max-md:flex max-md:h-9 max-md:w-9 max-md:opacity-100 md:group-hover:flex md:group-hover:opacity-100 md:opacity-0",
                    )}
                    onClick={(e) => {
                      e.stopPropagation();
                      const r = (e.target as HTMLElement).getBoundingClientRect();
                      setCtx({ id: s.id, x: r.right, y: r.bottom });
                    }}
                  >
                    ⋯
                  </button>
                )}
                {s.id === currentId && !collapsed && <div className="absolute left-0 top-1/2 h-6 w-[2.5px] -translate-y-1/2 rounded-full bg-[var(--sidebar-accent,var(--theme-primary))]" />}
              </div>
            ))}
            {sessions.length === 0 && !collapsed && (
              <div className="px-3 py-12 text-center">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-[var(--sidebar-surface-border,var(--theme-line))] bg-[var(--sidebar-surface,var(--theme-surface))] text-xl shadow-sm">🌱</div>
                <p className="text-[13px] font-medium text-[var(--sidebar-ink-soft,var(--kv-ink-soft))]">{t.noChats[langKey]}</p>
                <p className="mt-1 text-[11px] text-[var(--sidebar-muted,var(--kv-ink-dim))]">{t.startNew[langKey]}</p>
              </div>
            )}
          </div>
        </div>

        <div className="relative z-20 mt-auto shrink-0 sticky bottom-0 border-t border-[var(--theme-sidebar-border)] bg-[var(--theme-sidebar-footer,var(--theme-sidebar))] p-2.5 backdrop-blur-2xl">
          {!collapsed && (
            <div className="mb-2.5 flex items-center gap-2 px-2.5 font-mono text-[10px]">
              <span className={cn("h-1.5 w-1.5 rounded-full", healthOk === null ? "bg-zinc-400 animate-pulse" : healthOk ? "bg-emerald-400 live-dot" : "bg-amber-400")} />
              <span className={cn(healthOk ? "text-[var(--sidebar-accent,var(--theme-primary))] font-semibold" : "text-[var(--sidebar-muted,var(--kv-ink-dim))]")}>{healthOk === null ? t.connecting[langKey] : healthOk ? t.live[langKey] : t.offline[langKey]}</span>
              <span className="ml-auto text-[9px] text-[var(--sidebar-muted,var(--kv-ink-dim))]">18.12M</span>
            </div>
          )}
          {isAdmin && onAdminObservability && (
            <button
              type="button"
              onClick={onAdminObservability}
              className={cn(
                "mb-2 flex items-center rounded-xl border border-emerald-400/30 bg-emerald-400/10 text-[var(--sidebar-ink-soft,var(--theme-primary))] transition hover:border-emerald-400/50 hover:bg-emerald-400/20",
                collapsed ? "justify-center p-2 w-full" : "w-full justify-between px-2.5 py-1.5 text-left text-[11px] font-bold"
              )}
              title="Admin Observability & QA Suite"
            >
              <div className="flex items-center gap-1.5">
                <span className="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-400/20 text-[10px]">🛡️</span>
                {!collapsed && <span>Admin Suite</span>}
              </div>
              {!collapsed && <span className="rounded bg-emerald-500 px-1.5 py-0.5 font-mono text-[9px] text-white">LIVE</span>}
            </button>
          )}
          <button
            type="button"
            onClick={() => setUserMenuOpen((v) => !v)}
            className={cn(
              "group flex w-full items-center gap-3 rounded-xl border border-[var(--sidebar-surface-border,var(--kv-chip-border))] bg-[var(--sidebar-surface,var(--theme-surface))] p-2.5 text-left shadow-sm transition-all hover:border-[var(--sidebar-accent,var(--theme-primary))]/50",
              collapsed && "justify-center p-2"
            )}
          >
            {user?.photoURL ? (
              <img src={user.photoURL} alt="" className="h-8 w-8 rounded-full object-cover ring-1 ring-[var(--sidebar-surface-border,var(--theme-line))]" />
            ) : (
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-[#A3E635] to-[#10B981] text-[11px] font-bold text-[#041D0F] shadow-sm">
                {(user?.displayName || "?").slice(0, 2).toUpperCase()}
              </div>
            )}
            {!collapsed && (
              <>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    <span className="truncate text-[13px] font-semibold tracking-tight text-[var(--sidebar-ink,var(--kv-ink))]">{user?.displayName || t.signIn[langKey]}</span>
                    <span className="shrink-0 rounded-full border border-amber-400/40 bg-amber-400/15 px-1.5 py-0.5 font-mono text-[8.5px] font-bold uppercase tracking-wider text-amber-300">Pro · SLM</span>
                  </div>
                  <div className="flex items-center gap-1 truncate text-[11px] text-[var(--sidebar-muted,var(--kv-ink-dim))]">
                    <span className={cn("h-1.5 w-1.5 rounded-full", user?.verified ? "bg-emerald-400" : "bg-amber-400/80")} />
                    {user ? (user.verified ? t.pro[langKey] : user.isDemo ? "Local review" : "Account") : t.guest[langKey]}
                  </div>
                </div>
                <span className="text-[var(--sidebar-muted,var(--kv-ink-dim))] transition group-hover:text-[var(--sidebar-ink,var(--kv-ink))]">⋯</span>
              </>
            )}
          </button>
          <UserMenu open={userMenuOpen} onClose={() => setUserMenuOpen(false)} user={user} language={language} onSettings={onSettings} onHelp={onHelp} onLogin={onLogin} onLogout={onLogout} onSwitchAccount={onSwitchAccount} onAdminObservability={onAdminObservability} />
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
