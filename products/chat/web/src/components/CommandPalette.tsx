import { useEffect, useMemo, useRef, useState } from "react";
import { cn } from "../lib/cn";
import { useA11yDialog } from "../lib/useA11yDialog";
import type { LanguagePref, ThemeMode } from "../lib/settings";

interface CommandItem {
  id: string;
  group: string;
  icon: string;
  title: string;
  subtitle?: string;
  shortcut?: string;
  active?: boolean;
  action: () => void;
}

export function CommandPalette({
  open,
  onClose,
  language,
  theme,
  canNew,
  onNewChat,
  onOpenSettings,
  onToggleSidebar,
  onExportChats,
  onChangeLanguage,
  onChangeTheme,
  onPrompt,
}: {
  open: boolean;
  onClose: () => void;
  language: LanguagePref;
  theme: ThemeMode;
  canNew: boolean;
  onNewChat: () => void;
  onOpenSettings: () => void;
  onToggleSidebar: () => void;
  onExportChats: () => void;
  onChangeLanguage: (lang: LanguagePref) => void;
  onChangeTheme: (theme: ThemeMode) => void;
  onPrompt: (q: string) => void;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const dialogProps = useA11yDialog(open, onClose, panelRef);
  const [query, setQuery] = useState("");
  const [selectedIdx, setSelectedIdx] = useState(0);

  const langKey = language === "hi" ? "hi" : language === "en" ? "en" : "mr";

  useEffect(() => {
    if (open) {
      setQuery("");
      setSelectedIdx(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [open]);

  const items: CommandItem[] = useMemo(() => {
    const groups = {
      actions: langKey === "hi" ? "त्वरित क्रियाएँ" : langKey === "en" ? "Quick Actions" : "त्वरित कृती",
      prompts: langKey === "hi" ? "लोकप्रिय कृषि प्रश्न" : langKey === "en" ? "Quick Farm Prompts" : "लोकप्रिय कृषी प्रश्न",
      lang: langKey === "hi" ? "भाषा बदलें" : langKey === "en" ? "Language" : "भाषा निवडा",
      theme: langKey === "hi" ? "थीम बदलें" : langKey === "en" ? "Theme" : "थीम निवडा",
    };

    const list: CommandItem[] = [
      ...(canNew
        ? [
            {
              id: "new-chat",
              group: groups.actions,
              icon: "✨",
              title: langKey === "hi" ? "नया संवाद शुरू करें" : langKey === "en" ? "Start New Chat" : "नवीन संवाद सुरू करा",
              shortcut: "New",
              action: onNewChat,
            },
          ]
        : []),
      {
        id: "open-settings",
        group: groups.actions,
        icon: "⚙️",
        title: langKey === "hi" ? "सेटिंग्स खोलें" : langKey === "en" ? "Open Settings" : "सेटिंग्ज उघडा",
        action: onOpenSettings,
      },
      {
        id: "toggle-sidebar",
        group: groups.actions,
        icon: "◧",
        title: langKey === "hi" ? "साइडबार टॉगल करें" : langKey === "en" ? "Toggle Sidebar" : "साइडबार लपवा / दाखवा",
        action: onToggleSidebar,
      },
      {
        id: "export-chats",
        group: groups.actions,
        icon: "📥",
        title: langKey === "hi" ? "संवाद एक्सपोर्ट करें (JSON)" : langKey === "en" ? "Export Chats (JSON)" : "संवाद एक्सपोर्ट करा (JSON)",
        action: onExportChats,
      },
      {
        id: "prompt-cotton",
        group: groups.prompts,
        icon: "🐛",
        title: langKey === "hi" ? "कपास गुलाबी इल्ली स्प्रे सलाह" : langKey === "en" ? "Cotton Pink Bollworm Spray Advisory" : "कापूस बोंड अळी फवारणी सल्ला",
        action: () =>
          onPrompt(
            langKey === "hi"
              ? "कपास में गुलाबी इल्ली नियंत्रण के लिए सबसे अच्छा स्प्रे कौन सा है?"
              : langKey === "en"
              ? "What is the best spray dose for cotton pink bollworm control?"
              : "कापूस बोंड अळी नियंत्रणासाठी सर्वोत्तम फवारणी डोस कोणता?",
          ),
      },
      {
        id: "prompt-weather",
        group: groups.prompts,
        icon: "🌤️",
        title: langKey === "hi" ? "७ दिनों का मौसम पूर्वानुमान" : langKey === "en" ? "7-Day Weather & Rain Forecast" : "७ दिवसांचा हवामान व पाऊस अंदाज",
        action: () =>
          onPrompt(
            langKey === "hi"
              ? "मेरे क्षेत्र में इस सप्ताह मौसम और बारिश का पूर्वानुमान क्या है?"
              : langKey === "en"
              ? "What is the 7-day weather and rainfall forecast for my area?"
              : "माझ्या परिसरातील या आठवड्याचा हवामान व पावसाचा अंदाज काय आहे?",
          ),
      },
      {
        id: "prompt-mandi",
        group: groups.prompts,
        icon: "📈",
        title: langKey === "hi" ? "आज के ताजा APMC मंडी भाव" : langKey === "en" ? "Today's APMC Mandi Rates" : "आजचे ताजे APMC बाजार भाव",
        action: () =>
          onPrompt(
            langKey === "hi"
              ? "महाराष्ट्र की प्रमुख मंडियों में आज के सोयाबीन और कपास के भाव बताएं"
              : langKey === "en"
              ? "Show today's latest APMC market prices for soybean and cotton"
              : "महाराष्ट्रातील आजचे ताजे APMC सोयाबीन आणि कापूस बाजार भाव दाखवा",
          ),
      },
      {
        id: "lang-mr",
        group: groups.lang,
        icon: "🌐",
        title: "मराठी (Marathi)",
        active: language === "mr" || language === "auto",
        action: () => onChangeLanguage("mr"),
      },
      {
        id: "lang-hi",
        group: groups.lang,
        icon: "🌐",
        title: "हिंदी (Hindi)",
        active: language === "hi",
        action: () => onChangeLanguage("hi"),
      },
      {
        id: "lang-en",
        group: groups.lang,
        icon: "🌐",
        title: "English",
        active: language === "en",
        action: () => onChangeLanguage("en"),
      },
      {
        id: "theme-dark",
        group: groups.theme,
        icon: "🌑",
        title: "Krushi Dark",
        active: theme === "dark",
        action: () => onChangeTheme("dark"),
      },
      {
        id: "theme-emerald",
        group: groups.theme,
        icon: "🌿",
        title: "Deep Emerald",
        active: theme === "emerald",
        action: () => onChangeTheme("emerald"),
      },
      {
        id: "theme-light",
        group: groups.theme,
        icon: "☀️",
        title: "Daylight Paper (Light)",
        active: theme === "light",
        action: () => onChangeTheme("light"),
      },
      {
        id: "theme-oled",
        group: groups.theme,
        icon: "⚡",
        title: "OLED Stealth",
        active: theme === "oled",
        action: () => onChangeTheme("oled"),
      },
    ];
    return list;
  }, [langKey, language, theme, canNew, onNewChat, onOpenSettings, onToggleSidebar, onExportChats, onChangeLanguage, onChangeTheme, onPrompt]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (it) =>
        it.title.toLowerCase().includes(q) ||
        it.group.toLowerCase().includes(q) ||
        (it.subtitle && it.subtitle.toLowerCase().includes(q)),
    );
  }, [items, query]);

  useEffect(() => {
    if (selectedIdx >= filtered.length) setSelectedIdx(0);
  }, [filtered.length, selectedIdx]);

  if (!open) return null;

  const runItem = (item: CommandItem) => {
    onClose();
    item.action();
  };

  return (
    <div className="fixed inset-0 z-[90] flex items-start justify-center px-3 pt-[12vh] sm:px-6">
      <button
        type="button"
        className="absolute inset-0 bg-[#0F1714]/45 backdrop-blur-md"
        onClick={onClose}
        aria-label="Close command palette"
      />
      <div
        {...dialogProps}
        ref={panelRef}
        aria-label="Command Palette"
        className="glass-strong relative w-full max-w-xl overflow-hidden rounded-[22px] border border-[var(--theme-line)] shadow-2xl animate-[msg-in_0.2s_cubic-bezier(0.22,1,0.36,1)]"
      >
        <div className="flex items-center gap-3 border-b border-[var(--kv-menu-border)] px-4 py-3.5">
          <span className="text-[15px] text-[var(--theme-primary)]">⌕</span>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIdx(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setSelectedIdx((i) => (filtered.length ? (i + 1) % filtered.length : 0));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setSelectedIdx((i) => (filtered.length ? (i - 1 + filtered.length) % filtered.length : 0));
              } else if (e.key === "Enter" && filtered[selectedIdx]) {
                e.preventDefault();
                runItem(filtered[selectedIdx]!);
              }
            }}
            placeholder={
              langKey === "hi"
                ? "क्रिया, भाषा, थीम या प्रश्न खोजें…"
                : langKey === "en"
                ? "Search actions, themes, languages, or prompts…"
                : "कृती, भाषा, थीम किंवा प्रश्न शोधा…"
            }
            className="min-w-0 flex-1 bg-transparent text-[14px] text-[var(--kv-ink)] outline-none placeholder:text-[var(--kv-ink-dim)]"
          />
          <button
            type="button"
            onClick={onClose}
            className="kbd-premium text-[10px] hover:opacity-80"
          >
            ESC
          </button>
        </div>

        <div className="max-h-[55vh] overflow-y-auto p-2 scrollbar-premium">
          {filtered.length === 0 ? (
            <div className="py-10 text-center text-[13px] text-[var(--kv-ink-dim)]">
              {langKey === "hi" ? "कोई परिणाम नहीं मिला" : langKey === "en" ? "No matching commands" : "कोणतेही परिणाम आढळले नाहीत"}
            </div>
          ) : (
            filtered.map((item, idx) => {
              const showHeader = idx === 0 || filtered[idx - 1]?.group !== item.group;
              const isSelected = idx === selectedIdx;
              return (
                <div key={item.id}>
                  {showHeader && (
                    <div className="px-3 pb-1 pt-2.5 text-[10px] font-bold uppercase tracking-wider text-[var(--kv-ink-dim)]">
                      {item.group}
                    </div>
                  )}
                  <button
                    type="button"
                    onMouseEnter={() => setSelectedIdx(idx)}
                    onClick={() => runItem(item)}
                    className={cn(
                      "flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left text-[13.5px] transition",
                      isSelected
                        ? "bg-[var(--theme-primary)]/12 text-[var(--kv-ink)] ring-1 ring-[var(--theme-primary)]/40"
                        : "text-[var(--kv-ink-soft)] hover:bg-[var(--kv-chip-bg)]",
                    )}
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[var(--kv-menu-border)] bg-[var(--kv-panel-bg)] text-[14px]">
                        {item.icon}
                      </span>
                      <span className="truncate font-medium">{item.title}</span>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {item.active && (
                        <span className="rounded-full bg-[var(--theme-primary)] px-2 py-0.5 text-[9.5px] font-bold text-[var(--theme-primary-fg)]">
                          ACTIVE
                        </span>
                      )}
                      {item.shortcut && <span className="kbd-premium text-[10px]">{item.shortcut}</span>}
                    </div>
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
