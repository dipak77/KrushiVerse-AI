import { useEffect, useRef } from "react";
import type { UserInfo } from "../types";
import { cn } from "../lib/cn";

export function UserMenu({
  open,
  onClose,
  user,
  anchor = "bottom",
  onSettings,
  onHelp,
  onLogin,
  onLogout,
}: {
  open: boolean;
  onClose: () => void;
  user: UserInfo | null;
  anchor?: "bottom" | "top";
  onSettings: () => void;
  onHelp: () => void;
  onLogin: () => void;
  onLogout: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("mousedown", onDoc);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  if (!open) return null;

  const Item = ({
    label,
    icon,
    onClick,
    danger,
  }: {
    label: string;
    icon: string;
    onClick: () => void;
    danger?: boolean;
  }) => (
    <button
      type="button"
      onClick={() => {
        onClick();
        onClose();
      }}
      className={cn(
        "flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition hover:bg-white/10",
        danger ? "text-red-300" : "text-zinc-200"
      )}
    >
      <span className="w-5 text-center opacity-80">{icon}</span>
      {label}
    </button>
  );

  return (
    <div
      ref={ref}
      className={cn(
        "absolute left-2 right-2 z-[70] overflow-hidden rounded-xl border border-zinc-700/80 bg-[#1a1a1e] py-1.5 shadow-2xl",
        anchor === "bottom" ? "bottom-[4.5rem]" : "top-12"
      )}
    >
      {user && (
        <div className="border-b border-zinc-800 px-3 py-3">
          <div className="truncate text-sm font-semibold text-white">{user.displayName}</div>
          <div className="truncate text-xs text-zinc-500">{user.email || user.provider}</div>
        </div>
      )}
      <div className="p-1">
        <Item label="Settings" icon="⚙️" onClick={onSettings} />
        <Item label="Help & FAQ" icon="❓" onClick={onHelp} />
        <div className="my-1 border-t border-zinc-800" />
        {user ? (
          <Item label="Log out" icon="🚪" onClick={onLogout} danger />
        ) : (
          <Item label="Log in" icon="🔑" onClick={onLogin} />
        )}
      </div>
    </div>
  );
}
