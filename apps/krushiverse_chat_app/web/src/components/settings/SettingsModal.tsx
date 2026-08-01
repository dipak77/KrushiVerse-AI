import { useEffect } from "react";
import type { FreeTierInfo, UserInfo } from "../../types";
import {
  SETTINGS_NAV,
  type AppSettings,
  type SettingsTab,
} from "../../lib/settings";
import { getRuntimeInfo } from "../../lib/config";
import { cn } from "../../lib/cn";
import { Toggle } from "../ui/Toggle";
import { SelectRow } from "../ui/SelectRow";

export function SettingsModal({
  open,
  tab,
  onTab,
  onClose,
  settings,
  onChange,
  user,
  freeTier,
  healthOk,
  onLogin,
  onLogout,
  onClearHistory,
  onExport,
}: {
  open: boolean;
  tab: SettingsTab;
  onTab: (t: SettingsTab) => void;
  onClose: () => void;
  settings: AppSettings;
  onChange: (patch: Partial<AppSettings>) => void;
  user: UserInfo | null;
  freeTier: FreeTierInfo | null;
  healthOk: boolean | null;
  onLogin: () => void;
  onLogout: () => void;
  onClearHistory: () => void;
  onExport: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center p-3 sm:p-6">
      <button type="button" className="absolute inset-0 bg-black/70 backdrop-blur-md" onClick={onClose} aria-label="Close" />
      <div className="glass relative flex h-[min(720px,92vh)] w-full max-w-4xl overflow-hidden rounded-2xl border border-emerald-500/25 shadow-2xl">
        {/* Left nav */}
        <nav className="hidden w-56 shrink-0 flex-col border-r border-emerald-500/15 bg-[#070d08]/95 sm:flex">
          <div className="border-b border-emerald-500/15 px-4 py-4">
            <div className="brand-text text-sm font-bold">Settings</div>
            <div className="mt-0.5 text-[11px] text-zinc-500">AI Krushi Mitra · Ultra</div>
          </div>
          <div className="flex-1 space-y-0.5 overflow-y-auto p-2 scrollbar-thin">
            {SETTINGS_NAV.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onTab(item.id)}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-sm transition",
                  tab === item.id
                    ? "bg-emerald-500/15 text-emerald-200"
                    : "text-zinc-400 hover:bg-emerald-950/40 hover:text-zinc-200"
                )}
              >
                <span className="text-base opacity-80">{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        </nav>

        {/* Content */}
        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex items-center justify-between border-b border-zinc-800/80 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-2 sm:hidden">
              <select
                value={tab}
                onChange={(e) => onTab(e.target.value as SettingsTab)}
                className="rounded-lg border border-zinc-700 bg-zinc-900 px-2 py-1.5 text-xs text-white"
              >
                {SETTINGS_NAV.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.label}
                  </option>
                ))}
              </select>
            </div>
            <h2 className="hidden text-base font-semibold text-white sm:block">
              {SETTINGS_NAV.find((n) => n.id === tab)?.label}
            </h2>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-2 py-1 text-zinc-400 hover:bg-white/5 hover:text-white"
            >
              ✕
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-4 py-4 scrollbar-thin sm:px-6">
            {tab === "general" && (
              <Section title="General">
                <SelectRow
                  label="Language"
                  description="UI and preferred reply language"
                  value={settings.language}
                  options={[
                    { value: "mr", label: "मराठी (Marathi)" },
                    { value: "en", label: "English" },
                    { value: "auto", label: "Auto-detect" },
                  ]}
                  onChange={(v) => onChange({ language: v as AppSettings["language"] })}
                />
                <Toggle
                  label="Notifications"
                  description="Browser tips when long answers finish (local only)"
                  checked={settings.notifications}
                  onChange={(v) => onChange({ notifications: v })}
                />
                <Toggle
                  label="Web search default"
                  description="Prefer live web context when the backend supports it"
                  checked={settings.webSearchDefault}
                  onChange={(v) => onChange({ webSearchDefault: v })}
                />
                <Toggle
                  label="Local LLM default"
                  description="Use on-device / factory model when available"
                  checked={settings.localLlmDefault}
                  onChange={(v) => onChange({ localLlmDefault: v })}
                />
              </Section>
            )}

            {tab === "account" && (
              <Section title="Account">
                {user ? (
                  <div className="mb-4 flex items-center gap-4 rounded-2xl border border-zinc-800 bg-black/30 p-4">
                    {user.photoURL ? (
                      <img src={user.photoURL} alt="" className="h-14 w-14 rounded-full object-cover" />
                    ) : (
                      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500/20 text-lg font-bold text-emerald-400">
                        {(user.displayName || "?").slice(0, 2).toUpperCase()}
                      </div>
                    )}
                    <div className="min-w-0">
                      <div className="truncate text-base font-semibold text-white">{user.displayName}</div>
                      <div className="truncate text-sm text-zinc-400">{user.email || "No email"}</div>
                      <div className="mt-1 font-mono text-[10px] text-zinc-600">
                        {user.verified ? "Google verified" : user.isDemo ? "Local review" : user.provider}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="mb-4 rounded-2xl border border-zinc-800 bg-black/30 p-4 text-sm text-zinc-400">
                    Not signed in. Sign in to sync history across devices.
                    <button
                      type="button"
                      onClick={onLogin}
                      className="mt-3 block w-full rounded-xl bg-emerald-500 py-2.5 text-sm font-bold text-black"
                    >
                      Continue with Google
                    </button>
                  </div>
                )}

                <div className="rounded-2xl border border-zinc-800 bg-black/20 p-4 text-xs text-zinc-400">
                  <div className="mb-2 font-medium text-zinc-200">Plan & usage</div>
                  {freeTier?.unlimited ? (
                    <p>Unlimited (admin)</p>
                  ) : (
                    <p>
                      Free tier: {freeTier?.usage ?? "—"} / {freeTier?.limit ?? 30} chats today
                      {freeTier?.remaining != null ? ` · ${freeTier.remaining} left` : ""}
                      {freeTier?.backend ? ` · ${freeTier.backend}` : ""}
                    </p>
                  )}
                  <p className="mt-2">
                    API:{" "}
                    {healthOk === null ? "checking…" : healthOk ? "online" : "offline"}
                  </p>
                </div>

                {user && (
                  <button
                    type="button"
                    onClick={onLogout}
                    className="mt-4 w-full rounded-xl border border-red-900/50 bg-red-950/30 py-2.5 text-sm font-medium text-red-300 hover:bg-red-950/50"
                  >
                    Log out
                  </button>
                )}
              </Section>
            )}

            {tab === "appearance" && (
              <Section title="Appearance">
                <SelectRow
                  label="Theme"
                  description="Chat shell color scheme"
                  value={settings.theme}
                  options={[
                    { value: "dark", label: "Dark" },
                    { value: "dim", label: "Dim" },
                    { value: "system", label: "System" },
                  ]}
                  onChange={(v) => onChange({ theme: v as AppSettings["theme"] })}
                />
                <SelectRow
                  label="Density"
                  description="Spacing of messages and lists"
                  value={settings.density}
                  options={[
                    { value: "comfortable", label: "Comfortable" },
                    { value: "compact", label: "Compact" },
                  ]}
                  onChange={(v) => onChange({ density: v as AppSettings["density"] })}
                />
              </Section>
            )}

            {tab === "chat" && (
              <Section title="Chat">
                <Toggle
                  label="Enter to send"
                  description="Shift+Enter always inserts a new line"
                  checked={settings.enterToSend}
                  onChange={(v) => onChange({ enterToSend: v })}
                />
                <Toggle
                  label="Show follow-up chips"
                  description="Suggested next questions under answers"
                  checked={settings.showFollowUps}
                  onChange={(v) => onChange({ showFollowUps: v })}
                />
                <Toggle
                  label="Show reasoning panel"
                  description="Expandable CoT / think blocks when present"
                  checked={settings.showReasoning}
                  onChange={(v) => onChange({ showReasoning: v })}
                />
                <Toggle
                  label="Typing animation"
                  description="Subtle thinking indicator while waiting"
                  checked={settings.streamStyle}
                  onChange={(v) => onChange({ streamStyle: v })}
                />
              </Section>
            )}

            {tab === "data" && (
              <Section title="Data controls">
                <Toggle
                  label="Save chat history on this device"
                  description="Stored in browser localStorage"
                  checked={settings.saveHistory}
                  onChange={(v) => onChange({ saveHistory: v })}
                />
                <div className="mt-2 space-y-2">
                  <button
                    type="button"
                    onClick={onExport}
                    className="w-full rounded-xl border border-zinc-700 bg-zinc-900/60 py-2.5 text-sm text-zinc-200 hover:bg-zinc-800"
                  >
                    Export chats (JSON)
                  </button>
                  <button
                    type="button"
                    onClick={onClearHistory}
                    className="w-full rounded-xl border border-red-900/40 bg-red-950/20 py-2.5 text-sm text-red-300 hover:bg-red-950/40"
                  >
                    Delete all chats
                  </button>
                </div>
                <p className="mt-4 text-xs leading-relaxed text-zinc-500">
                  Cloud sync uses Firebase Auth + gateway `/api/sessions` when signed in. Local review mode keeps data only on this browser.
                </p>
              </Section>
            )}

            {tab === "about" && (
              <Section title="About">
                <div className="space-y-3 text-sm text-zinc-300">
                  <p>
                    <span className="font-semibold text-white">AI Krushi Mitra</span> — agricultural assistant by DipTech AI Pune.
                  </p>
                  <ul className="space-y-1.5 text-xs text-zinc-500">
                    <li>· Product: farmer chat (edge + multi-agent + 18M model)</li>
                    <li>· Company: DipTech AI, Pimpri-Chinchwad, Pune 411003</li>
                    <li>· Founder & CEO: Dipak Harane</li>
                    <li>· UI: Vite + React (ChatGPT-class shell)</li>
                  </ul>
                  {(() => {
                    const rt = getRuntimeInfo();
                    return (
                      <div className="rounded-xl border border-zinc-800 bg-black/40 p-3 font-mono text-[11px] text-zinc-400 space-y-1">
                        <div>Firebase project: <span className="text-zinc-200">{rt.projectId}</span></div>
                        <div>API base: <span className="text-zinc-200">{rt.apiBase}</span></div>
                        <div>Mode: <span className="text-zinc-200">{rt.mode}</span></div>
                        <div>Local review mock: <span className="text-zinc-200">{String(rt.localReview)}</span></div>
                        <div>App Check: <span className="text-zinc-200">{String(rt.appCheck)}</span></div>
                      </div>
                    );
                  })()}
                  <p className="text-xs text-zinc-500">
                    Guidance only — not a medical/agri prescription. Follow label rates and local experts. Use PPE.
                  </p>
                </div>
              </Section>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-500">{title}</h3>
      <div className="divide-y divide-zinc-800/80 rounded-2xl border border-zinc-800/80 bg-black/20 px-3 [&>*]:min-h-[3rem]">
        {children}
      </div>
    </div>
  );
}

