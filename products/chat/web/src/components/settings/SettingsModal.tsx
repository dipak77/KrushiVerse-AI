
import { useEffect, useRef } from "react";
import type { FreeTierInfo, UserInfo } from "../../types";
import { SETTINGS_NAV, type AppSettings, type SettingsTab } from "../../lib/settings";
import { getRuntimeInfo } from "../../lib/config";
import { cn } from "../../lib/cn";
import { useA11yDialog } from "../../lib/useA11yDialog";
import { Toggle } from "../ui/Toggle";
import { SelectRow } from "../ui/SelectRow";

export function SettingsModal({ open, tab, onTab, onClose, settings, onChange, user, freeTier, healthOk, onLogin, onLogout, onClearHistory, onExport }: {
  open: boolean; tab: SettingsTab; onTab: (t: SettingsTab) => void; onClose: () => void; settings: AppSettings; onChange: (patch: Partial<AppSettings>) => void; user: UserInfo | null; freeTier: FreeTierInfo | null; healthOk: boolean | null; onLogin: () => void; onLogout: () => void; onClearHistory: () => void; onExport: () => void;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const dialogProps = useA11yDialog(open, onClose, panelRef);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center p-3 sm:p-6">
      <button type="button" className="absolute inset-0 bg-[#030a05]/80 backdrop-blur-[16px] backdrop-saturate-[140%]" onClick={onClose} aria-label="Close settings" />
      <div
        {...dialogProps}
        ref={panelRef}
        className="glass-strong relative flex h-[min(720px,92vh)] w-full max-w-5xl overflow-hidden rounded-[24px] border border-white/[0.08] shadow-[0_24px_64px_-16px_rgba(0,0,0,0.7),inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-[32px] backdrop-saturate-[160%] animate-[msg-in_0.32s_cubic-bezier(0.22,1,0.36,1)]"
        aria-label="Settings"
      >
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[#D6FF3A]/[0.03] via-transparent to-emerald-500/[0.02]" />
        <nav className="relative hidden w-64 shrink-0 flex-col border-r border-white/[0.06] bg-[rgba(4,10,5,0.6)] backdrop-blur-2xl sm:flex">
          <div className="border-b border-white/[0.06] px-5 py-5"><div className="brand-text text-[15px] font-bold tracking-tight">Settings</div><div className="mt-1 flex items-center gap-1.5 text-[11px] text-zinc-500"><div className="h-1 w-1 rounded-full bg-[#D6FF3A] live-dot" /> AI Krushi Mitra • Ultra</div></div>
          <div className="flex-1 space-y-1 overflow-y-auto p-3 scrollbar-thin">
            {SETTINGS_NAV.map((item) => (
              <button key={item.id} type="button" onClick={() => onTab(item.id)} className={cn("group flex w-full items-center gap-3 rounded-[12px] border px-3.5 py-3 text-left transition-all duration-300", tab === item.id ? "border-[#D6FF3A]/20 bg-gradient-to-br from-[#D6FF3A]/15 to-emerald-500/10 text-white shadow-[0_0_0_1px_rgba(214,255,58,0.08)_inset,0_2px_12px_-4px_rgba(214,255,58,0.2)]" : "border-transparent text-zinc-400 hover:border-white/[0.06] hover:bg-white/[0.04] hover:text-zinc-200")}>
                <span className={cn("flex h-8 w-8 items-center justify-center rounded-full border text-[14px] backdrop-blur-xl transition-all", tab === item.id ? "border-[#D6FF3A]/20 bg-[#D6FF3A]/15 text-black shadow-[0_0_12px_-2px_rgba(214,255,58,0.5)]" : "border-white/[0.06] bg-white/[0.04] group-hover:border-white/[0.1] group-hover:bg-white/[0.06]")}>{item.icon}</span>
                <div className="min-w-0 flex-1"><div className="text-[13px] font-semibold tracking-tight">{item.label}</div><div className="text-[10px] text-zinc-500 group-hover:text-zinc-400">{(item as any).desc}</div></div>
                {tab === item.id && <div className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A] shadow-[0_0_8px_rgba(214,255,58,0.6)]" />}
              </button>
            ))}
          </div>
          <div className="border-t border-white/[0.06] p-3"><div className="flex items-center gap-2 rounded-full border border-white/[0.06] bg-white/[0.03] px-3 py-1.5 text-[10px] font-medium text-zinc-500 backdrop-blur-xl"><span className={cn("h-1.5 w-1.5 rounded-full", healthOk ? "bg-[#D6FF3A] live-dot" : "bg-amber-400")} />{healthOk ? "API Online • Edge" : "Checking..."}</div></div>
        </nav>
        <div className="relative flex min-w-0 flex-1 flex-col">
          <div className="flex items-center justify-between border-b border-white/[0.06] bg-[rgba(4,10,5,0.4)] px-5 py-4 backdrop-blur-xl sm:px-7">
            <div className="flex items-center gap-3"><h2 className="hidden text-[16px] font-bold tracking-tight text-white sm:block">{SETTINGS_NAV.find((n) => n.id === tab)?.label}</h2><span className="hidden text-[11px] text-zinc-500 sm:block">• {SETTINGS_NAV.find(n=>n.id===tab)?.desc}</span>
              <select value={tab} onChange={(e) => onTab(e.target.value as SettingsTab)} className="rounded-full border border-white/[0.08] bg-black/30 px-3 py-1.5 text-[12px] font-semibold text-white backdrop-blur-xl sm:hidden">{SETTINGS_NAV.map((n) => (<option key={n.id} value={n.id} className="bg-zinc-900">{n.label}</option>))}</select>
            </div>
            <button type="button" onClick={onClose} className="flex h-8 w-8 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-zinc-400 backdrop-blur-xl transition hover:border-white/[0.1] hover:bg-white/[0.08] hover:text-white">✕</button>
          </div>
          <div className="flex-1 overflow-y-auto px-5 py-6 scrollbar-thin sm:px-8 sm:py-8">
            {tab === "general" && (
              <Section title="General" desc="Language and behavior preferences">
                <SelectRow label="Language" description="UI and preferred reply language" value={settings.language} options={[{ value: "mr", label: "मराठी (Marathi)" },{ value: "hi", label: "हिंदी (Hindi)" },{ value: "en", label: "English" },{ value: "auto", label: "Auto-detect" }]} onChange={(v) => onChange({ language: v as any })} />
                <Toggle label="Notifications" description="Browser alerts when answers finish (local only)" checked={settings.notifications} onChange={(v) => onChange({ notifications: v })} />
              </Section>
            )}
            {tab === "account" && (
              <Section title="Account" desc="Profile, quota and sync">
                {user ? (<div className="mb-6 flex items-center gap-4 rounded-[16px] border border-white/[0.08] bg-gradient-to-br from-white/[0.06] to-white/[0.02] p-5 backdrop-blur-xl">{user.photoURL ? <img src={user.photoURL} alt="" className="h-14 w-14 rounded-full object-cover ring-1 ring-white/10" /> : <div className="flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-[#D6FF3A] to-emerald-500 text-lg font-bold text-black shadow-[0_0_20px_-4px_rgba(214,255,58,0.5)]">{(user.displayName || "?").slice(0, 2).toUpperCase()}</div>}<div className="min-w-0"><div className="truncate text-[15px] font-bold tracking-tight text-white">{user.displayName}</div><div className="mt-1 flex items-center gap-1.5 truncate text-[12px] text-zinc-500"><span className="h-1 w-1 rounded-full bg-emerald-400" />{user.email || user.provider} • {user.verified ? "Verified" : "Account"}</div>{freeTier && <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-white/[0.06] bg-black/20 px-2.5 py-1 text-[10px] font-bold text-zinc-400">{freeTier.remaining ?? "?"} chats left</div>}</div></div>) : (<div className="mb-6 rounded-[16px] border border-amber-500/15 bg-gradient-to-br from-amber-500/10 to-orange-500/5 p-4 text-[13px] text-amber-200/80 backdrop-blur-xl">Sign in to sync chats across devices and unlock quota.</div>)}
                {user ? <button type="button" onClick={onLogout} className="w-full rounded-[12px] border border-red-500/20 bg-gradient-to-br from-red-500/10 to-red-600/5 py-3 text-[13px] font-semibold text-red-300 backdrop-blur-xl transition hover:border-red-400/30 hover:from-red-500/15 hover:to-red-600/10 hover:text-red-200">Log out</button> : <button type="button" onClick={onLogin} className="btn-lime w-full rounded-[12px] py-3 text-[13px] font-bold">Sign in with Google</button>}
              </Section>
            )}
            {tab === "appearance" && (<Section title="Appearance" desc="Theme and layout"><SelectRow label="Theme" description="Chat shell color scheme" value={settings.theme} options={[{ value: "dark", label: "Dark" },{ value: "dim", label: "Dim" },{ value: "system", label: "System" }]} onChange={(v) => onChange({ theme: v as any })} /><SelectRow label="Density" description="Spacing of messages and lists" value={settings.density} options={[{ value: "comfortable", label: "Comfortable" },{ value: "compact", label: "Compact" }]} onChange={(v) => onChange({ density: v as any })} /></Section>)}
            {tab === "chat" && (<Section title="Chat" desc="Composer and AI behavior"><Toggle label="Enter to send" description="Shift+Enter always inserts a new line" checked={settings.enterToSend} onChange={(v) => onChange({ enterToSend: v })} /><Toggle label="Crop Pest Animation (पिकावरील अळी)" description="Creative waving caterpillar animation while AI is reasoning" checked={settings.cropPestAnimation ?? true} onChange={(v) => onChange({ cropPestAnimation: v })} /><Toggle label="Show follow-up chips" description="Suggested next questions under answers" checked={settings.showFollowUps} onChange={(v) => onChange({ showFollowUps: v })} /><Toggle label="Show execution details" description="Actual route, model, search status, latency and cache metadata" checked={settings.showReasoning} onChange={(v) => onChange({ showReasoning: v })} /><Toggle label="Typing animation" description="Subtle thinking indicator while waiting" checked={settings.streamStyle} onChange={(v) => onChange({ streamStyle: v })} /></Section>)}
            {tab === "data" && (<Section title="Data controls" desc="Privacy, storage and export"><Toggle label="Save chat history on this device" description="Stored in browser localStorage (v3, quota-safe)" checked={settings.saveHistory} onChange={(v) => onChange({ saveHistory: v })} /><div className="mt-4 grid gap-2.5 sm:grid-cols-2"><button type="button" onClick={onExport} className="rounded-[12px] border border-white/[0.08] bg-white/[0.04] py-3 text-[13px] font-semibold text-zinc-200 backdrop-blur-xl transition hover:border-white/[0.12] hover:bg-white/[0.06] hover:text-white">Export chats (JSON) • Blob safe</button><button type="button" onClick={onClearHistory} className="rounded-[12px] border border-red-500/20 bg-red-500/10 py-3 text-[13px] font-semibold text-red-300 backdrop-blur-xl transition hover:border-red-400/30 hover:bg-red-500/15">Delete all chats</button></div><p className="mt-4 rounded-[12px] border border-white/[0.04] bg-black/20 p-3 text-[11px] leading-relaxed text-zinc-500 backdrop-blur-xl">Cloud sync uses Firebase Auth + gateway /api/sessions when signed in. Local review mode keeps data only on this browser. QuotaExceeded auto-prunes oldest 30%.</p></Section>)}
            {tab === "about" && (<Section title="About" desc="Version and system info"><div className="space-y-4 text-[13px] text-zinc-300"><p><span className="font-bold text-white">AI Krushi Mitra</span> — agricultural assistant by DipTech AI Pune. Hyper Premium Ultra v1.</p><ul className="space-y-1.5 text-[12px] text-zinc-500"><li className="flex items-center gap-2"><span className="h-1 w-1 rounded-full bg-[#D6FF3A]" /> Product: farmer chat (edge + multi-agent + 18M model)</li><li className="flex items-center gap-2"><span className="h-1 w-1 rounded-full bg-emerald-400" /> Company: DipTech AI, Pimpri-Chinchwad, Pune 411003</li><li className="flex items-center gap-2"><span className="h-1 w-1 rounded-full bg-sky-400" /> Founder & CEO: Dipak Harane</li><li className="flex items-center gap-2"><span className="h-1 w-1 rounded-full bg-amber-400" /> UI: Vite + React + Tailwind • Hyper Premium Glass</li></ul>{(() => { const rt = getRuntimeInfo(); return (<div className="rounded-[14px] border border-white/[0.06] bg-black/30 p-4 font-mono text-[11px] leading-relaxed text-zinc-400 backdrop-blur-xl"><div className="grid grid-cols-2 gap-2"><span>Firebase:</span><span className="text-zinc-200">{rt.projectId}</span><span>API:</span><span className="text-zinc-200">{rt.apiBase}</span><span>Mode:</span><span className="text-zinc-200">{rt.mode}</span><span>Version:</span><span className="text-[#D6FF3A]">{rt.version}</span><span>AppCheck:</span><span className={rt.appCheck ? "text-emerald-300" : "text-zinc-500"}>{String(rt.appCheck)}</span><span>Site:</span><span className="text-zinc-200">{rt.siteUrl}</span></div></div>); })()}<p className="rounded-[12px] border border-amber-500/10 bg-amber-500/5 p-3 text-[11px] leading-relaxed text-zinc-500">Guidance only — not a medical/agri prescription. Follow label rates and local experts. Use PPE. Hyper Premium Ultra build includes AbortController, UUID sessions, quota prune, token retry.</p></div></Section>)}
          </div>
        </div>
      </div>
    </div>
  );
}
function Section({ title, desc, children }: { title: string; desc?: string; children: React.ReactNode }) {
  return (<div><div className="mb-4"><h3 className="text-[12px] font-bold uppercase tracking-[0.12em] text-zinc-400">{title}</h3>{desc && <p className="mt-1 text-[11px] text-zinc-600">{desc}</p>}</div><div className="divide-y divide-white/[0.04] overflow-hidden rounded-[16px] border border-white/[0.06] bg-[rgba(0,0,0,0.2)] backdrop-blur-xl [&>*]:px-1">{children}</div></div>);
}
