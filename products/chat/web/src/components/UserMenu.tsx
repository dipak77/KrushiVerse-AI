import { useEffect, useRef } from "react";
import type { UserInfo } from "../types";
import { cn } from "../lib/cn";
export function UserMenu({
  open,
  onClose,
  user,
  anchor = "bottom",
  language = "mr",
  onSettings,
  onHelp,
  onLogin,
  onLogout,
  onSwitchAccount,
  onAdminObservability,
}: {
  open: boolean;
  onClose: () => void;
  user: UserInfo | null;
  anchor?: "bottom" | "top";
  language?: "mr" | "hi" | "en" | "auto";
  onSettings: () => void;
  onHelp: () => void;
  onLogin: () => void;
  onLogout: () => void;
  onSwitchAccount?: () => void;
  onAdminObservability?: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";
  const isAdmin = Boolean(
    user?.email &&
    (user.email.toLowerCase().trim() === "haranedipak@gmail.com" ||
     user.email.toLowerCase().includes("haranedipak"))
  );

  const labels = {
    settings: { mr: "सेटिंग्ज", hi: "सेटिंग्स", en: "Settings" },
    help: { mr: "मदत व सपोर्ट", hi: "मदद और सहायता", en: "Help & FAQ" },
    switchAcc: { mr: "Google खाते बदला", hi: "गूगल खाता बदलें", en: "Switch Google Account" },
    logout: { mr: "लॉग आउट", hi: "लॉग आउट", en: "Log out" },
    login: { mr: "लॉग इन", hi: "लॉग इन", en: "Log in" },
  };

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) onClose(); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("mousedown", onDoc);
    window.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDoc); window.removeEventListener("keydown", onKey); };
  }, [open, onClose]);

  if (!open) return null;

  const Item = ({ label, icon, onClick, danger }: { label: string; icon: string; onClick: () => void; danger?: boolean }) => (
    <button type="button" onClick={() => { onClick(); onClose(); }} className={cn("group flex w-full items-center gap-3 rounded-[12px] px-3.5 py-2.5 text-left text-[13px] font-medium transition-all duration-200", danger ? "text-rose-600 hover:bg-rose-500/10" : "text-[var(--kv-ink-soft)] hover:bg-[var(--theme-raised)] hover:text-[var(--kv-ink)]")}>
      <span className="flex h-7 w-7 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[13px] transition-all">{icon}</span>{label}
    </button>
  );

  return (
    <div ref={ref} className={cn("absolute left-2 right-2 z-[70] overflow-hidden rounded-[16px] border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] py-2 shadow-xl backdrop-blur-[24px]", anchor === "bottom" ? "bottom-[4.75rem]" : "top-12")}>
      {user && <div className="border-b border-[var(--theme-line)] bg-[var(--theme-raised)]/50 px-4 py-3.5"><div className="truncate text-[13px] font-bold tracking-tight text-[var(--kv-ink)]">{user.displayName}</div><div className="mt-1 flex items-center gap-1.5 truncate text-[11px] text-[var(--kv-ink-dim)]"><span className={cn("h-1.5 w-1.5 rounded-full", user.verified ? "bg-emerald-500" : "bg-zinc-400")} />{user.email || user.provider}</div></div>}
      <div className="p-2">
        {isAdmin && onAdminObservability && (
          <button
            type="button"
            onClick={() => { onAdminObservability(); onClose(); }}
            className="group mb-1.5 flex w-full items-center gap-3 rounded-[12px] border border-emerald-600/30 bg-emerald-500/10 px-3 py-2 text-left text-[12px] font-bold text-[var(--theme-primary)] transition-all duration-200 hover:border-emerald-600/50 hover:bg-emerald-500/20"
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-full border border-emerald-500/30 bg-emerald-500/15 text-[13px]">🛡️</span>
            <div className="flex flex-col min-w-0">
              <span className="truncate">Admin Observability & QA</span>
              <span className="text-[10px] font-normal opacity-80">Logs, Telemetry, QA Suite</span>
            </div>
          </button>
        )}
        <Item label={labels.settings[langKey]} icon="⚙️" onClick={onSettings} />
        <Item label={labels.help[langKey]} icon="❓" onClick={onHelp} />
        {user && onSwitchAccount && <Item label={labels.switchAcc[langKey]} icon="🔄" onClick={onSwitchAccount} />}
        <div className="my-1.5 h-px bg-[var(--theme-line)]" />
        {user ? <Item label={labels.logout[langKey]} icon="🚪" onClick={onLogout} danger /> : <Item label={labels.login[langKey]} icon="🔑" onClick={onLogin} />}
      </div>
    </div>
  );
}
