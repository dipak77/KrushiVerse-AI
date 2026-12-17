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
        className="absolute inset-0 bg-[#0F1714]/45 backdrop-blur-md"
        onClick={onClose}
        aria-label="Close settings"
      />
      <div
        {...dialogProps}
        ref={panelRef}
        className="glass-strong relative flex h-[min(740px,94vh)] w-full max-w-5xl overflow-hidden rounded-[24px] border border-[var(--theme-line)] bg-[var(--theme-surface)] text-[var(--kv-ink)] shadow-[0_24px_64px_-16px_rgba(15,23,20,0.22)] animate-[msg-in_0.32s_cubic-bezier(0.22,1,0.36,1)]"
        aria-label="Settings"
      >
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[var(--theme-primary)]/[0.03] via-transparent to-emerald-500/[0.02]" />

        {/* Sidebar Tabs (Desktop) */}
        <nav className="relative hidden w-64 shrink-0 flex-col border-r border-[var(--theme-line)] bg-[var(--theme-sidebar)] sm:flex">
          <div className="border-b border-[var(--theme-line)] px-5 py-5">
            <div className="brand-text text-[15px] font-bold tracking-tight">
              {langKey === "en" ? "Settings" : langKey === "hi" ? "सेटिंग्स" : "सेटिंग्ज"}
            </div>
            <div className="mt-1 flex items-center gap-1.5 text-[11px] text-[var(--kv-ink-dim)]">
              <div className="h-1.5 w-1.5 rounded-full bg-[var(--theme-primary)] live-dot" />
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
                    ? "border-[var(--theme-primary)]/25 bg-[var(--kv-tab-active-bg)] text-[var(--kv-tab-active-fg)] shadow-sm"
                    : "border-transparent text-[var(--kv-ink-soft)] hover:border-[var(--theme-line)] hover:bg-[var(--theme-surface)]/80 hover:text-[var(--kv-ink)]"
                )}
              >
                <span
                  className={cn(
                    "flex h-8 w-8 items-center justify-center rounded-full border text-[14px] transition-all",
                    tab === item.id
                      ? "border-[var(--theme-primary)]/25 bg-[var(--theme-primary)]/15 text-[var(--theme-primary)]"
                      : "border-[var(--theme-line)] bg-[var(--theme-surface)] group-hover:border-[var(--theme-primary)]/30"
                  )}
                >
                  {item.icon}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="text-[13px] font-semibold tracking-tight">
                    {item.label[langKey]}
                  </div>
                  <div className="text-[10px] text-[var(--kv-ink-dim)] group-hover:text-[var(--kv-ink-soft)]">
                    {item.desc[langKey]}
                  </div>
                </div>
                {tab === item.id && (
                  <div className="h-1.5 w-1.5 rounded-full bg-[var(--theme-primary)]" />
                )}
              </button>
            ))}
          </div>
          {isAdmin && onAdminObservability && (
            <div className="border-t border-[var(--theme-line)] p-3">
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onAdminObservability();
                }}
                className="flex w-full items-center justify-between rounded-xl border border-emerald-600/35 bg-emerald-500/12 px-3 py-2 text-left text-xs font-bold text-[var(--theme-primary)] shadow-sm transition hover:border-emerald-600/50 hover:bg-emerald-500/20"
              >
                <div className="flex items-center gap-2">
                  <span>🛡️</span>
                  <span>Admin QA Suite</span>
                </div>
                <span className="rounded bg-emerald-600/15 px-1.5 py-0.5 font-mono text-[9px] text-[var(--theme-primary)]">OPEN</span>
              </button>
            </div>
          )}
          <div className="border-t border-[var(--theme-line)] p-3">
            <div className="flex items-center gap-2 rounded-full border border-[var(--theme-line)] bg-[var(--theme-surface)] px-3 py-1.5 text-[10px] font-medium text-[var(--kv-ink-dim)]">
              <span className={cn("h-1.5 w-1.5 rounded-full", healthOk ? "bg-[var(--theme-primary)] live-dot" : "bg-amber-500")} />
              {healthOk ? "API Online • Edge 18.12M" : "Checking..."}
            </div>
          </div>
        </nav>

        {/* Main Content Area */}
        <div className="relative flex min-w-0 flex-1 flex-col bg-[var(--theme-surface)]">
          <div className="flex items-center justify-between border-b border-[var(--theme-line)] bg-[var(--theme-surface)] px-5 py-4 sm:px-7">
            <div className="flex items-center gap-3">
              <h2 className="hidden text-[16px] font-bold tracking-tight text-[var(--kv-ink)] sm:block">
                {tabsConfig.find((n) => n.id === tab)?.label[langKey]}
              </h2>
              <span className="hidden text-[11px] text-[var(--kv-ink-dim)] sm:block">
                • {tabsConfig.find((n) => n.id === tab)?.desc[langKey]}
              </span>
              <select
                value={tab}
                onChange={(e) => onTab(e.target.value as SettingsTab)}
                className="rounded-full border border-[var(--theme-line)] bg-[var(--kv-menu-bg)] px-3 py-1.5 text-[12px] font-semibold text-[var(--kv-ink)] shadow-sm sm:hidden"
              >
                {tabsConfig.map((n) => (
                  <option key={n.id} value={n.id} className="bg-[var(--theme-surface)] text-[var(--kv-ink)]">
                    {n.label[langKey]}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--theme-line)] bg-[var(--theme-raised)] text-[var(--kv-ink-soft)] transition hover:border-[var(--theme-primary)]/40 hover:bg-[var(--theme-surface)] hover:text-[var(--kv-ink)]"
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
                  <div className="mb-6 flex items-center gap-4 rounded-[16px] border border-[var(--theme-line)] bg-[var(--theme-raised)]/50 p-5">
                    {user.photoURL ? (
                      <img src={user.photoURL} alt="" className="h-14 w-14 rounded-full object-cover ring-1 ring-[var(--theme-line)]" />
                    ) : (
                      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-[var(--theme-primary)] text-lg font-bold text-[var(--theme-primary-fg)] shadow-sm">
                        {(user.displayName || "?").slice(0, 2).toUpperCase()}
                      </div>
                    )}
                    <div className="min-w-0">
                      <div className="truncate text-[15px] font-bold tracking-tight text-[var(--kv-ink)]">{user.displayName}</div>
                      <div className="mt-1 flex items-center gap-1.5 truncate text-[12px] text-[var(--kv-ink-dim)]">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                        {user.email || user.provider} • {user.verified ? "Verified Pro" : "Standard Account"}
                      </div>
                      {freeTier && (
                        <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-[var(--theme-line)] bg-[var(--theme-surface)] px-2.5 py-1 text-[10px] font-bold text-[var(--kv-ink-soft)]">
                          {freeTier.remaining ?? "?"} chats left today
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="mb-6 rounded-[16px] border border-amber-500/30 bg-amber-500/10 p-4 text-[13px] text-[var(--kv-ink)]">
                    {langKey === "en"
                      ? "Sign in to sync your farm conversations across devices and unlock full daily quota."
                      : langKey === "hi"
                      ? "सभी उपकरणों पर अपने संवाद सिंक करने और पूरा कोटा पाने के लिए साइन इन करें।"
                      : "सर्व उपकरणांवर संवाद सिंक करण्यासाठी आणि दैनिक कोटा मिळवण्यासाठी साइन इन करा."}
                  </div>
                )}
                {isAdmin && onAdminObservability && (
                  <div className="mb-4 rounded-[16px] border border-emerald-600/35 bg-emerald-500/10 p-4 shadow-sm">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-600/35 bg-emerald-500/15 text-lg">🛡️</span>
                        <div>
                          <div className="text-[13px] font-bold text-[var(--theme-primary)]">Admin Observability & QA Suite</div>
                          <div className="text-[11px] text-[var(--kv-ink-soft)]">Authorized admin: {user?.email}</div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          onClose();
                          onAdminObservability();
                        }}
                        className="btn-lime rounded-xl px-3.5 py-2 text-xs font-extrabold transition"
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
                    className="w-full rounded-[12px] border border-rose-500/30 bg-rose-500/10 py-3 text-[13px] font-semibold text-rose-600 transition hover:border-rose-500/50 hover:bg-rose-500/15"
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
                    <h3 className="text-[13px] font-bold uppercase tracking-[0.12em] text-[var(--kv-ink-soft)]">
                      {langKey === "en" ? "Select Theme" : langKey === "hi" ? "थीम चुनें" : "थीम निवडा"}
                    </h3>
                    <p className="mt-1 text-[12px] text-[var(--kv-ink-dim)]">
                      {langKey === "en"
                        ? "Choose your visual style — Milk Bright White, dark agricultural, deep forest emerald, or high-contrast OLED stealth"
                        : langKey === "hi"
                        ? "अपनी पसंदीदा थीम चुनें — मिल्क व्हाइट, कृषि डार्क, डीप एमराल्ड या OLED स्टील्थ"
                        : "आपली आवडती थीम निवडा — मिल्क व्हाईट, कृषी डार्क, डीप एमराल्ड किंवा OLED स्टील्थ"}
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
                              ? "border-[var(--theme-primary)] bg-[var(--theme-primary)]/[0.07] shadow-[0_4px_20px_-6px_var(--theme-primary-glow)]"
                              : "border-[var(--theme-line)] bg-[var(--theme-surface)] hover:border-[var(--theme-primary)]/40 hover:bg-[var(--theme-raised)]/60"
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
                              <div className="mt-1 h-1 w-8 rounded-full opacity-30" style={{ backgroundColor: themeOpt.accent }} />
                            </div>
                            <div
                              className="h-6 w-6 rounded-full shadow-md"
                              style={{ backgroundColor: themeOpt.accent }}
                            />
                          </div>

                          <div className="flex items-center justify-between">
                            <div className="text-[13.5px] font-bold tracking-tight text-[var(--kv-ink)]">
                              {themeOpt.name[langKey]}
                            </div>
                            {isSelected && (
                              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[var(--theme-primary)] text-[11px] font-black text-[var(--theme-primary-fg)] shadow-sm">
                                ✓
                              </span>
                            )}
                          </div>
                          <p className="mt-1 text-[11px] leading-relaxed text-[var(--kv-ink-dim)] group-hover:text-[var(--kv-ink-soft)]">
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
                    className="rounded-[12px] border border-[var(--theme-line)] bg-[var(--theme-surface)] py-3 text-[13px] font-semibold text-[var(--kv-ink)] transition hover:border-[var(--theme-primary)]/40 hover:bg-[var(--theme-raised)]"
                  >
                    {langKey === "en" ? "Export chats (JSON)" : langKey === "hi" ? "संवाद निर्यात करें (JSON)" : "संवाद एक्सपोर्ट करा (JSON)"}
                  </button>
                  <button
                    type="button"
                    onClick={onClearHistory}
                    className="rounded-[12px] border border-rose-500/30 bg-rose-500/10 py-3 text-[13px] font-semibold text-rose-600 transition hover:border-rose-500/50 hover:bg-rose-500/15"
                  >
                    {langKey === "en" ? "Delete all chats" : langKey === "hi" ? "सभी संवाद हटाएं" : "सर्व संवाद हटवा"}
                  </button>
                </div>
                <p className="mt-4 rounded-[12px] border border-[var(--theme-line)] bg-[var(--theme-raised)]/60 p-3 text-[11px] leading-relaxed text-[var(--kv-ink-dim)]">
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
                <div className="space-y-4 text-[13px] text-[var(--kv-ink-soft)]">
                  <p>
                    <span className="font-bold text-[var(--kv-ink)]">AI Krushi Mitra</span> — agricultural assistant by DipTech AI Pune.
                  </p>
                  <ul className="space-y-1.5 text-[12px] text-[var(--kv-ink-soft)]">
                    <li className="flex items-center gap-2">
                      <span className="h-1.5 w-1.5 rounded-full bg-[var(--theme-primary)]" /> Product: Multi-agent farmer intelligence & vernacular SLM
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> Company: DipTech AI, Pimpri-Chinchwad, Pune 411003
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="h-1.5 w-1.5 rounded-full bg-sky-500" /> Founder & CEO: Dipak Harane
                    </li>
                    <li className="flex items-center gap-2">
                      <span className="h-1.5 w-1.5 rounded-full bg-amber-500" /> UI: Multi-theme responsive studio
                    </li>
                  </ul>
                  {(() => {
                    const rt = getRuntimeInfo();
                    return (
                      <div className="rounded-[14px] border border-[var(--theme-line)] bg-[var(--theme-raised)]/60 p-4 font-mono text-[11px] leading-relaxed text-[var(--kv-ink-dim)]">
                        <div className="grid grid-cols-2 gap-2">
                          <span>Firebase:</span>
                          <span className="text-[var(--kv-ink)]">{rt.projectId}</span>
                          <span>API:</span>
                          <span className="text-[var(--kv-ink)]">{rt.apiBase}</span>
                          <span>Mode:</span>
                          <span className="text-[var(--kv-ink)]">{rt.mode}</span>
                          <span>Version:</span>
                          <span className="font-semibold text-[var(--theme-primary)]">{rt.version}</span>
                          <span>Model:</span>
                          <span className="text-[var(--kv-ink)]">{rt.modelVariant}</span>
                          <span>Active Theme:</span>
                          <span className="font-bold text-[var(--theme-primary)]">{settings.theme}</span>
                          <span>Language:</span>
                          <span className="text-[var(--kv-ink)]">{settings.language}</span>
                        </div>
                      </div>
                    );
                  })()}
                  <p className="rounded-[12px] border border-amber-500/25 bg-amber-500/[0.07] p-3 text-[11px] leading-relaxed text-[var(--kv-ink-soft)]">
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
        <h3 className="text-[12px] font-bold uppercase tracking-[0.12em] text-[var(--kv-ink-soft)]">{title}</h3>
        {desc && <p className="mt-1 text-[11px] text-[var(--kv-ink-dim)]">{desc}</p>}
      </div>
      <div className="divide-y divide-[var(--theme-line)] overflow-hidden rounded-[16px] border border-[var(--theme-line)] bg-[var(--kv-chip-bg)] [&>*]:px-1">
        {children}
      </div>
    </div>
  );
}
