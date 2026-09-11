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
    <button type="button" onClick={() => { onClick(); onClose(); }} className={cn("group flex w-full items-center gap-3 rounded-[12px] px-3.5 py-2.5 text-left text-[13px] font-medium transition-all duration-200", danger ? "text-red-300 hover:bg-red-500/10 hover:text-red-200" : "text-zinc-300 hover:bg-white/[0.06] hover:text-white")}>
      <span className="flex h-7 w-7 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-[13px] backdrop-blur-xl transition-all group-hover:border-white/[0.1] group-hover:bg-white/[0.08]">{icon}</span>{label}
    </button>
  );

  return (
    <div ref={ref} className={cn("absolute left-2 right-2 z-[70] overflow-hidden rounded-[16px] border border-white/[0.08] bg-[rgba(12,16,14,0.92)] py-2 shadow-[0_16px_48px_-12px_rgba(0,0,0,0.7),0_0_0_1px_rgba(255,255,255,0.06)_inset] backdrop-blur-[24px] backdrop-saturate-[160%]", anchor === "bottom" ? "bottom-[4.75rem]" : "top-12")}>
      {user && <div className="border-b border-white/[0.06] bg-gradient-to-br from-white/[0.04] to-transparent px-4 py-3.5"><div className="truncate text-[13px] font-bold tracking-tight text-white">{user.displayName}</div><div className="mt-1 flex items-center gap-1.5 truncate text-[11px] text-zinc-500"><span className={cn("h-1 w-1 rounded-full", user.verified ? "bg-emerald-400" : "bg-zinc-600")} />{user.email || user.provider}</div></div>}
      <div className="p-2">
        {isAdmin && onAdminObservability && (
          <button
            type="button"
            onClick={() => { onAdminObservability(); onClose(); }}
            className="group mb-1.5 flex w-full items-center gap-3 rounded-[12px] border border-emerald-500/40 bg-gradient-to-r from-emerald-950/70 to-emerald-900/40 px-3 py-2 text-left text-[12px] font-bold text-emerald-300 shadow-[0_0_15px_rgba(16,185,129,0.15)] transition-all duration-200 hover:border-emerald-400 hover:bg-emerald-900/60 hover:text-white"
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-full border border-emerald-500/40 bg-emerald-500/20 text-[13px] shadow-[0_0_8px_rgba(16,185,129,0.4)]">🛡️</span>
            <div className="flex flex-col min-w-0">
              <span className="truncate">Admin Observability & QA</span>
              <span className="text-[10px] font-normal text-emerald-400/80">Logs, Telemetry, QA Suite</span>
            </div>
          </button>
        )}
        <Item label={labels.settings[langKey]} icon="⚙️" onClick={onSettings} />
        <Item label={labels.help[langKey]} icon="❓" onClick={onHelp} />
        {user && onSwitchAccount && <Item label={labels.switchAcc[langKey]} icon="🔄" onClick={onSwitchAccount} />}
        <div className="my-1.5 h-px bg-gradient-to-r from-transparent via-white/[0.06] to-transparent" />
        {user ? <Item label={labels.logout[langKey]} icon="🚪" onClick={onLogout} danger /> : <Item label={labels.login[langKey]} icon="🔑" onClick={onLogin} />}
      </div>
    </div>
  );
}
