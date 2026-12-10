import { useEffect, useRef } from "react";
import type { FreeTierInfo, UserInfo } from "../../types";
import { type AppSettings, type SettingsTab, type ThemeMode } from "../../lib/settings";
import { getRuntimeInfo } from "../../lib/config";
import { cn } from "../../lib/cn";
import { useA11yDialog } from "../../lib/useA11yDialog";
import { Toggle } from "../ui/Toggle";
import { SelectRow } from "../ui/SelectRow";

interface ThemeOption {
  id: ThemeMode;
  name: { mr: string; hi: string; en: string };
  desc: { mr: string; hi: string; en: string };
  canvas: string;
  surface: string;
  border: string;
  accent: string;
}

const THEME_OPTIONS: ThemeOption[] = [
  {
    id: "light",
    name: { mr: "मिल्क व्हाईट स्टुडिओ (डीफॉल्ट)", hi: "मिल्क व्हाइट स्टूडियो (डिफ़ॉल्ट)", en: "Milk Bright White (Default)" },
    desc: {
      mr: "निर्मळ दुधाळ पांढरा कॅनव्हास आणि गडद वनस्पती हिरवा लूक",
      hi: "निर्मल दूधिया सफेद कैनवास और गहरा वनस्पति हरा रंग",
      en: "Luminous milk-white studio canvas & deep botanical emerald",
    },
    canvas: "#FAFBF8",
    surface: "#FFFFFF",
    border: "#E2E7DC",
    accent: "#0B6B45",
  },
  {
    id: "dark",
    name: { mr: "कृषी डार्क", hi: "कृषि डार्क", en: "Krushi Dark" },
    desc: {
      mr: "काळी कसदार माती, वन पृष्ठभाग आणि लिंबू हायलाइट",
      hi: "गहरी काली मिट्टी, वन सतह और लाइम ग्लो",
      en: "Obsidian soil, forest surface & lime glow",
    },
    canvas: "#0B100D",
    surface: "#141C16",
    border: "#324238",
    accent: "#D6EE8B",
  },
  {
    id: "emerald",
    name: { mr: "डीप एमराल्ड", hi: "डीप एमराल्ड", en: "Deep Emerald" },
    desc: {
      mr: "मध्यरात्रीचे हिरवे रान आणि पन्ना रंगाची चमक",
      hi: "आधी रात का हरा जंगल और पन्ना चमक",
      en: "Lush midnight forest & emerald glow",
    },
    canvas: "#040D07",
    surface: "#091D11",
    border: "#1D432C",
    accent: "#10B981",
  },
  {
    id: "oled",
    name: { mr: "OLED स्टील्थ", hi: "OLED स्टील्थ", en: "OLED Stealth" },
    desc: {
      mr: "अथांग काळा आणि उच्च-व्होल्टेज निऑन लिंबू",
      hi: "गहरा काला और हाई-वोल्टेज नीयन लाइम",
      en: "Pure pitch black & high-voltage neon lime",
    },
    canvas: "#000000",
    surface: "#0B0B0B",
    border: "#222222",
    accent: "#E2FF4F",
  },
  {
    id: "dim",
    name: { mr: "डिम चारकोल", hi: "डिम चारकोल", en: "Dim Charcoal" },
    desc: {
      mr: "मऊ स्लेट कोळसा आणि सेज हिरवा रंग",
      hi: "मुलायम स्लेट चारकोल और सेज ग्रीन",
      en: "Soft slate charcoal & sage green",
    },
    canvas: "#121517",
    surface: "#1A2024",
    border: "#35424D",
    accent: "#4ADE80",
  },
  {
    id: "system",
    name: { mr: "सिस्टम (स्वयंचलित)", hi: "सिस्टम (स्वचालित)", en: "System (Auto)" },
    desc: {
      mr: "डिव्हाइसच्या रंगसंगतीनुसार आपोआप बदलते",
      hi: "डिवाइस की रंग योजना के अनुसार स्वचालित",
      en: "Follows your device system preferences",
    },
    canvas: "#1F2937",
    surface: "#374151",
    border: "#4B5563",
    accent: "#10B981",
  },
];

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
  onAdminObservability,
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
  onAdminObservability?: () => void;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const dialogProps = useA11yDialog(open, onClose, panelRef);

  const langKey = settings.language === "hi" ? "hi" : settings.language === "en" ? "en" : "mr";
  const isAdmin = Boolean(
    user?.email &&
    (user.email.toLowerCase().trim() === "haranedipak@gmail.com" ||
     user.email.toLowerCase().includes("haranedipak"))
  );

  const tabsConfig = [
    {
      id: "general" as SettingsTab,
      label: { mr: "सामान्य", hi: "सामान्य", en: "General" },
      icon: "⚙️",
      desc: { mr: "भाषा आणि सूचना", hi: "भाषा और सूचनाएं", en: "Language & behavior" },
    },
    {
      id: "account" as SettingsTab,
      label: { mr: "खाते", hi: "खाता", en: "Account" },
      icon: "👤",
      desc: { mr: "प्रोफाइल आणि सिंक", hi: "प्रोफाइल और सिंक", en: "Profile & sync" },
    },
    {
      id: "appearance" as SettingsTab,
      label: { mr: "थीम व रंग", hi: "थीम और रंग", en: "Appearance" },
      icon: "🎨",
      desc: { mr: "थीम आणि घनता", hi: "थीम और लेआउट", en: "Theme & layout" },
    },
    {
      id: "chat" as SettingsTab,
      label: { mr: "संवाद / AI", hi: "चैट / AI", en: "Chat" },
      icon: "💬",
      desc: { mr: "टायपिंग आणि AI वर्तन", hi: "टाइपिंग और AI व्यवहार", en: "Composer & AI" },
    },
    {
      id: "data" as SettingsTab,
      label: { mr: "डेटा नियंत्रण", hi: "डेटा नियंत्रण", en: "Data controls" },
      icon: "🗄️",
      desc: { mr: "गोपनीयता आणि एक्सपोर्ट", hi: "गोपनीयता और निर्यात", en: "Privacy & export" },
    },
    {
      id: "about" as SettingsTab,
      label: { mr: "माहिती", hi: "के बारे में", en: "About" },
      icon: "ℹ️",
      desc: { mr: "आवृत्ती आणि कंपनी", hi: "संस्करण और कंपनी", en: "Version & info" },
    },
  ];

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center p-3 sm:p-6">
      <button
        type="button"
        className="absolute inset-0 bg-[#030a05]/80 backdrop-blur-[16px] backdrop-saturate-[140%]"
        onClick={onClose}
        aria-label="Close settings"
      />
      <div
        {...dialogProps}
        ref={panelRef}
        className="glass-strong relative flex h-[min(740px,94vh)] w-full max-w-5xl overflow-hidden rounded-[24px] border border-white/[0.08] shadow-[0_24px_64px_-16px_rgba(0,0,0,0.7),inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-[32px] backdrop-saturate-[160%] animate-[msg-in_0.32s_cubic-bezier(0.22,1,0.36,1)]"
        aria-label="Settings"
      >
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[#D6FF3A]/[0.03] via-transparent to-emerald-500/[0.02]" />

        {/* Sidebar Tabs (Desktop) */}
        <nav className="relative hidden w-64 shrink-0 flex-col border-r border-white/[0.06] bg-[rgba(4,10,5,0.6)] backdrop-blur-2xl sm:flex">
          <div className="border-b border-white/[0.06] px-5 py-5">
            <div className="brand-text text-[15px] font-bold tracking-tight">
              {langKey === "en" ? "Settings" : langKey === "hi" ? "सेटिंग्स" : "सेटिंग्ज"}
            </div>
            <div className="mt-1 flex items-center gap-1.5 text-[11px] text-zinc-500">
              <div className="h-1 w-1 rounded-full bg-[#D6FF3A] live-dot" />
              AI Krushi Mitra • Ultra
            </div>
          </div>
          <div className="flex-1 space-y-1 overflow-y-auto p-3 scrollbar-thin">
            {tabsConfig.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onTab(item.id)}
                className={cn(
                  "group flex w-full items-center gap-3 rounded-[12px] border px-3.5 py-3 text-left transition-all duration-300",
                  tab === item.id
                    ? "border-[#D6FF3A]/20 bg-gradient-to-br from-[#D6FF3A]/15 to-emerald-500/10 text-white shadow-[0_0_0_1px_rgba(214,255,58,0.08)_inset,0_2px_12px_-4px_rgba(214,255,58,0.2)]"
                    : "border-transparent text-zinc-400 hover:border-white/[0.06] hover:bg-white/[0.04] hover:text-zinc-200"
                )}
              >
                <span
                  className={cn(
                    "flex h-8 w-8 items-center justify-center rounded-full border text-[14px] backdrop-blur-xl transition-all",
                    tab === item.id
                      ? "border-[#D6FF3A]/20 bg-[#D6FF3A]/15 text-black shadow-[0_0_12px_-2px_rgba(214,255,58,0.5)]"
                      : "border-white/[0.06] bg-white/[0.04] group-hover:border-white/[0.1] group-hover:bg-white/[0.06]"
                  )}
                >
                  {item.icon}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="text-[13px] font-semibold tracking-tight">
                    {item.label[langKey]}
                  </div>
                  <div className="text-[10px] text-zinc-500 group-hover:text-zinc-400">
                    {item.desc[langKey]}
                  </div>
                </div>
                {tab === item.id && (
                  <div className="h-1.5 w-1.5 rounded-full bg-[#D6FF3A] shadow-[0_0_8px_rgba(214,255,58,0.6)]" />
                )}
              </button>
            ))}
          </div>
          {isAdmin && onAdminObservability && (
            <div className="border-t border-white/[0.06] p-3">
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onAdminObservability();
                }}
                className="flex w-full items-center justify-between rounded-xl border border-emerald-500/40 bg-gradient-to-r from-emerald-950/80 to-emerald-900/50 px-3 py-2 text-left text-xs font-bold text-emerald-300 shadow-[0_0_12px_rgba(16,185,129,0.2)] transition hover:border-emerald-400 hover:bg-emerald-900/80 hover:text-white"
              >
                <div className="flex items-center gap-2">
                  <span>🛡️</span>
                  <span>Admin QA Suite</span>
                </div>
                <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 font-mono text-[9px] text-emerald-300">OPEN</span>
              </button>
            </div>
          )}
          <div className="border-t border-white/[0.06] p-3">
            <div className="flex items-center gap-2 rounded-full border border-white/[0.06] bg-white/[0.03] px-3 py-1.5 text-[10px] font-medium text-zinc-500 backdrop-blur-xl">
              <span className={cn("h-1.5 w-1.5 rounded-full", healthOk ? "bg-[#D6FF3A] live-dot" : "bg-amber-400")} />
              {healthOk ? "API Online • Edge 18.12M" : "Checking..."}
            </div>
          </div>
        </nav>

        {/* Main Content Area */}
        <div className="relative flex min-w-0 flex-1 flex-col">
          <div className="flex items-center justify-between border-b border-white/[0.06] bg-[rgba(4,10,5,0.4)] px-5 py-4 backdrop-blur-xl sm:px-7">
            <div className="flex items-center gap-3">
              <h2 className="hidden text-[16px] font-bold tracking-tight text-white sm:block">
                {tabsConfig.find((n) => n.id === tab)?.label[langKey]}
              </h2>
              <span className="hidden text-[11px] text-zinc-500 sm:block">
                • {tabsConfig.find((n) => n.id === tab)?.desc[langKey]}
              </span>
              <select
                value={tab}
                onChange={(e) => onTab(e.target.value as SettingsTab)}
                className="rounded-full border border-white/[0.08] bg-black/30 px-3 py-1.5 text-[12px] font-semibold text-white backdrop-blur-xl sm:hidden"
              >
                {tabsConfig.map((n) => (
                  <option key={n.id} value={n.id} className="bg-zinc-900">
                    {n.label[langKey]}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="flex h-8 w-8 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-zinc-400 backdrop-blur-xl transition hover:border-white/[0.1] hover:bg-white/[0.08] hover:text-white"
            >
              ✕
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-5 py-6 scrollbar-thin sm:px-8 sm:py-8">
            {/* 1. GENERAL TAB */}
            {tab === "general" && (
              <Section
                title={langKey === "en" ? "General" : langKey === "hi" ? "सामान्य" : "सामान्य"}
                desc={langKey === "en" ? "Language and alert preferences" : langKey === "hi" ? "भाषा और अलर्ट प्राथमिकताएं" : "भाषा आणि सूचना प्राधान्ये"}
              >
                <SelectRow
                  label={langKey === "en" ? "Language" : langKey === "hi" ? "भाषा" : "भाषा"}
                  description={langKey === "en" ? "UI and preferred reply language" : langKey === "hi" ? "इंटरफ़ेस और उत्तर भाषा" : "UI आणि उत्तर प्राधान्य भाषा"}
                  value={settings.language}
                  options={[
                    { value: "mr", label: "मराठी (Marathi)" },
                    { value: "hi", label: "हिंदी (Hindi)" },
                    { value: "en", label: "English" },
                    { value: "auto", label: "Auto-detect (आपोआप)" },
                  ]}
                  onChange={(v) => onChange({ language: v as any })}
                />
                <Toggle
                  label={langKey === "en" ? "Notifications" : langKey === "hi" ? "सूचनाएं (Notifications)" : "सूचना (Notifications)"}
                  description={langKey === "en" ? "Browser alerts when answers finish (local only)" : langKey === "hi" ? "उत्तर पूरा होने पर अलर्ट (ब्राउज़र)" : "उत्तर पूर्ण झाल्यावर अलर्ट (ब्राउझर)"}
                  checked={settings.notifications}
                  onChange={(v) => onChange({ notifications: v })}
                />
              </Section>
            )}

            {/* 2. ACCOUNT TAB */}
            {tab === "account" && (
              <Section
                title={langKey === "en" ? "Account" : langKey === "hi" ? "खाता" : "खाते"}
                desc={langKey === "en" ? "Profile, quota and cloud sync" : langKey === "hi" ? "प्रोफाइल, कोटा और क्लाउड सिंक" : "प्रोफाइल, कोटा आणि क्लाउड सिंक"}
              >
                {user ? (
                  <div className="mb-6 flex items-center gap-4 rounded-[16px] border border-white/[0.08] bg-gradient-to-br from-white/[0.06] to-white/[0.02] p-5 backdrop-blur-xl">
                    {user.photoURL ? (
                      <img src={user.photoURL} alt="" className="h-14 w-14 rounded-full object-cover ring-1 ring-white/10" />
                    ) : (
                      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-[#D6FF3A] to-emerald-500 text-lg font-bold text-black shadow-[0_0_20px_-4px_rgba(214,255,58,0.5)]">
                        {(user.displayName || "?").slice(0, 2).toUpperCase()}
                      </div>
                    )}
                    <div className="min-w-0">
                      <div className="truncate text-[15px] font-bold tracking-tight text-white">{user.displayName}</div>
                      <div className="mt-1 flex items-center gap-1.5 truncate text-[12px] text-zinc-500">
                        <span className="h-1 w-1 rounded-full bg-emerald-400" />
                        {user.email || user.provider} • {user.verified ? "Verified Pro" : "Standard Account"}
                      </div>
                      {freeTier && (
                        <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-white/[0.06] bg-black/20 px-2.5 py-1 text-[10px] font-bold text-zinc-400">
                          {freeTier.remaining ?? "?"} chats left today
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="mb-6 rounded-[16px] border border-amber-500/15 bg-gradient-to-br from-amber-500/10 to-orange-500/5 p-4 text-[13px] text-amber-200/80 backdrop-blur-xl">
                    {langKey === "en"
                      ? "Sign in to sync your farm conversations across devices and unlock full daily quota."
                      : langKey === "hi"
                      ? "सभी उपकरणों पर अपने संवाद सिंक करने और पूरा कोटा पाने के लिए साइन इन करें।"
                      : "सर्व उपकरणांवर संवाद सिंक करण्यासाठी आणि दैनिक कोटा मिळवण्यासाठी साइन इन करा."}
                  </div>
                )}
                {isAdmin && onAdminObservability && (
                  <div className="mb-4 rounded-[16px] border border-emerald-500/40 bg-gradient-to-br from-emerald-950/60 to-emerald-900/30 p-4 shadow-[0_0_15px_rgba(16,185,129,0.15)]">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/40 bg-emerald-500/20 text-lg">🛡️</span>
                        <div>
                          <div className="text-[13px] font-bold text-emerald-300">Admin Observability & QA Suite</div>
                          <div className="text-[11px] text-emerald-400/80">Authorized admin: {user?.email}</div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          onClose();
                          onAdminObservability();
                        }}
                        className="rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-extrabold text-black hover:bg-emerald-400 shadow-lg shadow-emerald-500/25 transition"
                      >
                        डॅशबोर्ड उघडा (Open)
                      </button>
                    </div>
                  </div>
                )}
                {user ? (
                  <button
                    type="button"
                    onClick={onLogout}
                    className="w-full rounded-[12px] border border-red-500/20 bg-gradient-to-br from-red-500/10 to-red-600/5 py-3 text-[13px] font-semibold text-red-300 backdrop-blur-xl transition hover:border-red-400/30 hover:from-red-500/15 hover:to-red-600/10 hover:text-red-200"
                  >
                    {langKey === "en" ? "Log out" : langKey === "hi" ? "लॉग आउट करें" : "लॉग आउट करा"}
                  </button>
                ) : (
                  <button type="button" onClick={onLogin} className="btn-lime w-full rounded-[12px] py-3 text-[13px] font-bold">
                    {langKey === "en" ? "Sign in with Google" : langKey === "hi" ? "गूगल से साइन इन करें" : "Google द्वारे साइन इन करा"}
                  </button>
                )}
              </Section>
            )}

            {/* 3. APPEARANCE TAB - ULTRA MULTI THEME PICKER */}
            {tab === "appearance" && (
              <div className="space-y-6">
                <div>
                  <div className="mb-3">
                    <h3 className="text-[13px] font-bold uppercase tracking-[0.12em] text-zinc-300">
                      {langKey === "en" ? "Select Theme" : langKey === "hi" ? "थीम चुनें" : "थीम निवडा"}
                    </h3>
                    <p className="mt-1 text-[12px] text-zinc-500">
                      {langKey === "en"
                        ? "Choose your visual style — dark agricultural, deep forest emerald, daylight paper, or high-contrast OLED stealth"
                        : langKey === "hi"
                        ? "अपनी पसंदीदा थीम चुनें — कृषि डार्क, डीप एमराल्ड, डेलाइट पेपर या OLED स्टील्थ"
                        : "आपली आवडती थीम निवडा — कृषी डार्क, डीप एमराल्ड, डेलाइट पेपर किंवा OLED स्टील्थ"}
                    </p>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {THEME_OPTIONS.map((themeOpt) => {
                      const isSelected = settings.theme === themeOpt.id;
                      return (
                        <button
                          key={themeOpt.id}
                          type="button"
                          onClick={() => onChange({ theme: themeOpt.id })}
                          className={cn(
                            "group relative flex flex-col rounded-[16px] border p-4 text-left transition-all duration-300",
                            isSelected
                              ? "border-[#D6FF3A] bg-gradient-to-br from-[#D6FF3A]/15 via-white/[0.04] to-transparent shadow-[0_0_24px_rgba(214,255,58,0.25)]"
                              : "border-white/[0.08] bg-black/25 hover:border-white/20 hover:bg-white/[0.04]"
                          )}
                        >
                          {/* Mini Swatch Mock */}
                          <div
                            className="mb-3.5 flex h-16 w-full items-center justify-between rounded-xl border p-2.5 shadow-inner"
                            style={{
                              backgroundColor: themeOpt.canvas,
                              borderColor: themeOpt.border,
                            }}
                          >
                            <div
                              className="flex h-10 w-24 flex-col justify-center rounded-lg border px-2 shadow-sm"
                              style={{
                                backgroundColor: themeOpt.surface,
                                borderColor: themeOpt.border,
                              }}
                            >
                              <div className="h-1.5 w-12 rounded-full" style={{ backgroundColor: themeOpt.accent }} />
                              <div className="mt-1 h-1 w-8 rounded-full bg-white/30" />
                            </div>
                            <div
                              className="h-6 w-6 rounded-full shadow-md"
                              style={{ backgroundColor: themeOpt.accent }}
                            />
                          </div>

                          <div className="flex items-center justify-between">
                            <div className="text-[13.5px] font-bold tracking-tight text-white">
                              {themeOpt.name[langKey]}
                            </div>
                            {isSelected && (
                              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#D6FF3A] text-[11px] font-black text-black shadow-[0_0_8px_rgba(214,255,58,0.7)]">
                                ✓
                              </span>
                            )}
                          </div>
                          <p className="mt-1 text-[11px] leading-relaxed text-zinc-400 group-hover:text-zinc-300">
                            {themeOpt.desc[langKey]}
                          </p>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <Section
                  title={langKey === "en" ? "Layout Density" : langKey === "hi" ? "लेआउट घनता" : "लेआउट घनता"}
                  desc={langKey === "en" ? "Spacing of chat messages and lists" : langKey === "hi" ? "संवाद संदेशों और सूचियों का आकार" : "संवाद संदेश आणि याद्यांचे अंतर"}
                >
                  <SelectRow
                    label={langKey === "en" ? "Density" : langKey === "hi" ? "घनता (Density)" : "घनता (Density)"}
                    description={langKey === "en" ? "Adjust touch target size and spacing" : langKey === "hi" ? "स्पेसिंग और टच क्षेत्र आकार" : "अंतर आणि टच क्षेत्र आकार"}
                    value={settings.density}
                    options={[
                      { value: "comfortable", label: langKey === "en" ? "Comfortable (विशाल)" : langKey === "hi" ? "आरामदायक (Comfortable)" : "आरामदायी (Comfortable)" },
                      { value: "compact", label: langKey === "en" ? "Compact (संक्षिप्त)" : langKey === "hi" ? "सघन (Compact)" : "संक्षिप्त (Compact)" },
                    ]}
                    onChange={(v) => onChange({ density: v as any })}
                  />
                </Section>
              </div>
            )}

            {/* 4. CHAT TAB */}
            {tab === "chat" && (
              <Section
                title={langKey === "en" ? "Chat Behavior" : langKey === "hi" ? "चैट व्यवहार" : "संवाद वर्तन"}
                desc={langKey === "en" ? "Composer and reasoning controls" : langKey === "hi" ? "टाइपिंग और AI उत्तर सेटिंग्स" : "टायपिंग आणि AI उत्तर सेटिंग्ज"}
              >
                <Toggle
                  label={langKey === "en" ? "Enter to send" : langKey === "hi" ? "Enter दबाकर भेजें" : "Enter दाबून पाठवा"}
                  description={langKey === "en" ? "Shift+Enter inserts a new line" : langKey === "hi" ? "Shift+Enter से नई पंक्ति बनेगी" : "Shift+Enter ने नवीन ओळ तयार होईल"}
                  checked={settings.enterToSend}
                  onChange={(v) => onChange({ enterToSend: v })}
                />
                <Toggle
                  label={langKey === "en" ? "Crop Pest Animation (अळी)" : langKey === "hi" ? "फसल इल्ली एनीमेशन (अळी)" : "पिकावरील अळी ॲनिमेशन"}
                  description={langKey === "en" ? "Waving biological caterpillar animation while AI reasons" : langKey === "hi" ? "AI सोचते समय जीवित इल्ली एनीमेशन" : "AI विचार करताना सजीव अळीचे आकर्षक ॲनिमेशन"}
                  checked={settings.cropPestAnimation ?? true}
                  onChange={(v) => onChange({ cropPestAnimation: v })}
                />
                <Toggle
                  label={langKey === "en" ? "Show follow-up chips" : langKey === "hi" ? "सुझाए गए प्रश्न दिखाएं" : "पुढील संभाव्य प्रश्न दाखवा"}
                  description={langKey === "en" ? "Contextual next questions under completed answers" : langKey === "hi" ? "उत्तर के नीचे संदर्भ-आधारित सुझाव" : "उत्तराखाली संदर्भ-आधारित सुचवलेले प्रश्न"}
                  checked={settings.showFollowUps}
                  onChange={(v) => onChange({ showFollowUps: v })}
                />
                <Toggle
                  label={langKey === "en" ? "Show execution details" : langKey === "hi" ? "निष्पादन विवरण दिखाएं" : "कार्यवाही तपशील दाखवा"}
                  description={langKey === "en" ? "Route, model, search status, latency and cache metadata" : langKey === "hi" ? "रूट, मॉडल, सर्च स्थिति, लेटेंसी और कैश" : "रूट, मॉडेल, सर्च स्थिती, लेटन्सी आणि कॅश"}
                  checked={settings.showReasoning}
                  onChange={(v) => onChange({ showReasoning: v })}
                />
                <Toggle
                  label={langKey === "en" ? "Typing / thinking indicator" : langKey === "hi" ? "टाइपिंग इंडिकेटर" : "टायपिंग / विचार दर्शक"}
                  description={langKey === "en" ? "Subtle pulse animation while waiting for response" : langKey === "hi" ? "उत्तर की प्रतीक्षा करते समय पल्स प्रभाव" : "उत्तराची वाट पाहताना सूक्ष्म ॲनिमेशन"}
                  checked={settings.streamStyle}
                  onChange={(v) => onChange({ streamStyle: v })}
                />
              </Section>
            )}

            {/* 5. DATA TAB */}
            {tab === "data" && (
              <Section
                title={langKey === "en" ? "Data Controls" : langKey === "hi" ? "डेटा नियंत्रण" : "माहिती नियंत्रण"}
                desc={langKey === "en" ? "Privacy, storage and export" : langKey === "hi" ? "गोपनीयता, स्टोरेज और निर्यात" : "गोपनीयता, साठवणूक आणि एक्सपोर्ट"}
              >
                <Toggle
                  label={langKey === "en" ? "Save chat history on this device" : langKey === "hi" ? "इस डिवाइस पर चैट सहेजें" : "या डिव्हाइसवर संवाद साठवा"}
                  description={langKey === "en" ? "Stored safely in browser localStorage (v3)" : langKey === "hi" ? "ब्राउज़र में सुरक्षित रूप से सहेजा जाता है" : "ब्राउझरमध्ये सुरक्षितपणे साठवले जाते"}
                  checked={settings.saveHistory}
                  onChange={(v) => onChange({ saveHistory: v })}
                />
                <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                  <button
                    type="button"
                    onClick={onExport}
                    className="rounded-[12px] border border-white/[0.08] bg-white/[0.04] py-3 text-[13px] font-semibold text-zinc-200 backdrop-blur-xl transition hover:border-white/[0.12] hover:bg-white/[0.06] hover:text-white"
                  >
                    {langKey === "en" ? "Export chats (JSON)" : langKey === "hi" ? "संवाद निर्यात करें (JSON)" : "संवाद एक्सपोर्ट करा (JSON)"}
                  </button>
                  <button
                    type="button"
                    onClick={onClearHistory}
                    className="rounded-[12px] border border-red-500/20 bg-red-500/10 py-3 text-[13px] font-semibold text-red-300 backdrop-blur-xl transition hover:border-red-400/30 hover:bg-red-500/15"
                  >
                    {langKey === "en" ? "Delete all chats" : langKey === "hi" ? "सभी संवाद हटाएं" : "सर्व संवाद हटवा"}
                  </button>
                </div>
                <p className="mt-4 rounded-[12px] border border-white/[0.04] bg-black/20 p-3 text-[11px] leading-relaxed text-zinc-500 backdrop-blur-xl">
                  {langKey === "en"
                    ? "Cloud sync uses Firebase Auth + backend /api/sessions when signed in. Local review mode keeps data strictly in this browser."
                    : langKey === "hi"
                    ? "लॉग इन होने पर क्लाउड सिंक सुरक्षित रूप से काम करता है। स्थानीय मोड में डेटा केवल आपके ब्राउज़र में रहता है।"
                    : "लॉग इन असल्यास क्लाउड सिंक सुरक्षितपणे काम करतो. स्थानिक मोडमध्ये डेटा केवळ आपल्या ब्राउझरमध्ये राहतो."}
                </p>
              </Section>
            )}

            {/* 6. ABOUT TAB */}
            {tab === "about" && (
              <Section
                title={langKey === "en" ? "About AI Krushi Mitra" : langKey === "hi" ? "AI Krushi Mitra के बारे में" : "AI Krushi Mitra विषयी"}
                desc={langKey === "en" ? "Version, system specifications and company info" : langKey === "hi" ? "संस्करण और तकनीकी विवरण" : "आवृत्ती आणि तांत्रिक तपशील"}
              >
                <div className="space-y-4 text-[13px] text-zinc-300">
                  <p>
                    <span className="font-bold text-white">AI Krushi Mitra</span> — agricultural assistant by DipTech AI Pune.
                  </p>
                  <ul className="space-y-1.5 text-[12px] text-zinc-400">
                    <li className="flex items-center gap-2">
                      <span className="h-1 w-1 rounded-full bg-[#D6FF3A]" /> Product: Multi-agent farmer intelligence & vernacular SLM
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="h-1 w-1 rounded-full bg-emerald-400" /> Company: DipTech AI, Pimpri-Chinchwad, Pune 411003
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="h-1 w-1 rounded-full bg-sky-400" /> Founder & CEO: Dipak Harane
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="h-1 w-1 rounded-full bg-amber-400" /> UI: Multi-theme responsive glassmorphism
                    </li>
                  </ul>
                  {(() => {
                    const rt = getRuntimeInfo();
                    return (
                      <div className="rounded-[14px] border border-white/[0.06] bg-black/30 p-4 font-mono text-[11px] leading-relaxed text-zinc-400 backdrop-blur-xl">
                        <div className="grid grid-cols-2 gap-2">
                          <span>Firebase:</span>
                          <span className="text-zinc-200">{rt.projectId}</span>
                          <span>API:</span>
                          <span className="text-zinc-200">{rt.apiBase}</span>
                          <span>Mode:</span>
                          <span className="text-zinc-200">{rt.mode}</span>
                          <span>Version:</span>
                          <span className="text-[var(--theme-primary)]">{rt.version}</span>
                          <span>Active Theme:</span>
                          <span className="text-emerald-300 font-bold">{settings.theme}</span>
                          <span>Language:</span>
                          <span className="text-zinc-200">{settings.language}</span>
                        </div>
                      </div>
                    );
                  })()}
                  <p className="rounded-[12px] border border-amber-500/10 bg-amber-500/5 p-3 text-[11px] leading-relaxed text-zinc-500">
                    {langKey === "en"
                      ? "Guidance only — not a medical or agricultural prescription. Follow label rates and local agronomy experts. Use PPE."
                      : langKey === "hi"
                      ? "केवल मार्गदर्शन के लिए — यह कानूनी या चिकित्सा नुस्खा नहीं है। लेबल दरें और स्थानीय कृषि विशेषज्ञों की सलाह लें।"
                      : "केवळ मार्गदर्शनासाठी — ही कायदेशीर किंवा वैद्यकीय शिफारस नाही. कीटकनाशक लेबल आणि स्थानिक कृषी तज्ञांचे मार्गदर्शन घ्या."}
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

function Section({
  title,
  desc,
  children,
}: {
  title: string;
  desc?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="mb-4">
        <h3 className="text-[12px] font-bold uppercase tracking-[0.12em] text-zinc-400">{title}</h3>
        {desc && <p className="mt-1 text-[11px] text-zinc-500">{desc}</p>}
      </div>
      <div className="divide-y divide-white/[0.04] overflow-hidden rounded-[16px] border border-white/[0.06] bg-[rgba(0,0,0,0.2)] backdrop-blur-xl [&>*]:px-1">
        {children}
      </div>
    </div>
  );
}
