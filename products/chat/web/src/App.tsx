import { useCallback, useEffect, useMemo, useState } from "react";
import type { ChatMessage, FreeTierInfo, Session, UserInfo } from "./types";
import {
  deleteSession,
  fetchHealth,
  fetchSessions,
  loadLocalSessions,
  postChat,
  saveLocalSessions,
  clearLocalSessions,
  saveSession,
  sessionsFromCloud,
  sanitizeSessions,
  displaySessionTitle,
  titleFromMessages,
} from "./lib/api";
import { isLocalReviewMode, getSiteUrl } from "./lib/config";
import {
  getFirebaseAuth,
  initFirebase,
  isLocalHost,
  loginWithGoogle,
  logoutGoogle,
  userFromFirebase,
  watchAuth,
} from "./lib/firebase";
import {
  loadSettings,
  saveSettings,
  type AppSettings,
  type SettingsTab,
} from "./lib/settings";
import { Sidebar } from "./components/Sidebar";
import { Overview } from "./components/Overview";
import { MessageList } from "./components/MessageList";
import { Composer, type AttachedImageData } from "./components/Composer";
import { SettingsModal } from "./components/settings/SettingsModal";
import { LoginPage } from "./components/LoginPage";
import { ThinkingBar } from "./components/ThinkingBar";
import { cn } from "./lib/cn";

function newSessionId() {
  return `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

function createEmptySession(): Session {
  return { id: newSessionId(), title: "नवीन संवाद", messages: [], updatedAt: Date.now() };
}

export default function App() {
  const [user, setUser] = useState<UserInfo | null>(() => {
    try {
      const saved = localStorage.getItem("krushi_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [sessions, setSessions] = useState<Record<string, Session>>(() => {
    try {
      const savedUser = localStorage.getItem("krushi_user");
      const u = savedUser ? JSON.parse(savedUser) : null;
      const initial = loadLocalSessions(u?.uid);
      if (Object.keys(initial).length) return initial;
    } catch {}
    const s = createEmptySession();
    return { [s.id]: s };
  });
  const [cur, setCur] = useState<string>("");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [search, setSearch] = useState("");
  const [healthOk, setHealthOk] = useState<boolean | null>(null);
  const [freeTier, setFreeTier] = useState<FreeTierInfo | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("general");
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings());
  const [showLoginGate, setShowLoginGate] = useState(false);
  const [localGuest, setLocalGuest] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);

  // Ensure session + one-time sanitize of bad "undefined" titles from older clients
  useEffect(() => {
    setSessions((prev) => {
      const clean = sanitizeSessions(prev);
      // If sanitize dropped everything, keep a single empty session
      if (!Object.keys(clean).length) {
        const s = createEmptySession();
        return { [s.id]: s };
      }
      // If shapes identical, avoid loop: compare keys + titles
      const pk = Object.keys(prev).sort().join(",");
      const ck = Object.keys(clean).sort().join(",");
      if (pk === ck) {
        let same = true;
        for (const id of Object.keys(clean)) {
          if (
            prev[id]?.title !== clean[id]?.title ||
            (prev[id]?.messages?.length || 0) !== (clean[id]?.messages?.length || 0)
          ) {
            same = false;
            break;
          }
        }
        if (same) return prev;
      }
      if (settings.saveHistory) saveLocalSessions(clean, user?.uid);
      return clean;
    });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps — run once on mount

  // Ensure at least one session exists
  useEffect(() => {
    const keys = Object.keys(sessions);
    if (!keys.length) {
      const s = createEmptySession();
      setSessions({ [s.id]: s });
      setCur(s.id);
    } else if (!cur || !sessions[cur]) {
      setCur(keys[0]!);
    }
  }, [sessions, cur]);

  useEffect(() => {
    saveSettings(settings);
    document.documentElement.dataset.theme = settings.theme;
    document.documentElement.dataset.density = settings.density;
    document.documentElement.lang = settings.language === "auto" ? "mr" : settings.language;
  }, [settings]);

  useEffect(() => {
    let unsub = () => {};
    (async () => {
      if (isLocalReviewMode()) {
        const localUser: UserInfo = {
          uid: "local-review-user",
          displayName: "Local Reviewer",
          email: "review@localhost",
          photoURL: "",
          provider: "local-review",
          isDemo: true,
          verified: false,
        };
        setUser(localUser);
        setLocalGuest(true);
        const localClean = sanitizeSessions(loadLocalSessions("local-review-user"));
        if (Object.keys(localClean).length > 0) {
          setSessions(localClean);
          setCur(Object.keys(localClean)[0]!);
        }
        fetchHealth().then((h) => setHealthOk(Boolean(h?.ok)));
        return;
      }

      try {
        await initFirebase();
      } catch (e) {
        console.error("Firebase init failed", e);
        setError("Firebase failed to initialize. Check VITE_FIREBASE_* env.");
      }

      fetchHealth().then((h) => setHealthOk(Boolean(h?.ok)));

      unsub = watchAuth(async (u) => {
        if (u) {
          const info = userFromFirebase(u);
          setUser(info);
          setShowLoginGate(false);
          setLocalGuest(false);
          localStorage.setItem("krushi_user", JSON.stringify(info));

          // 1. Immediately switch in-memory state to this specific user's local session cache
          const localClean = sanitizeSessions(loadLocalSessions(u.uid));

          // 2. Fetch cloud sessions for this authenticated user
          const cloud = await fetchSessions();
          if (cloud !== null) {
            const mapped = sessionsFromCloud(cloud);
            // Merge only THIS user's local cache with THIS user's cloud sessions
            const merged = { ...localClean, ...mapped };
            const final = sanitizeSessions(merged);
            const next =
              Object.keys(final).length > 0
                ? final
                : (() => {
                    const s = createEmptySession();
                    return { [s.id]: s };
                  })();
            const savedCur = localStorage.getItem(`krushi_cur_${u.uid}`);
            if (savedCur && next[savedCur]) {
              setCur(savedCur);
            } else {
              const sorted = Object.values(next).sort(
                (a, b) => (b.updatedAt || 0) - (a.updatedAt || 0)
              );
              setCur(sorted[0]!.id);
            }
          } else {
            // Cloud unavailable or offline - use this user's local cache
            const next =
              Object.keys(localClean).length > 0
                ? localClean
                : (() => {
                    const s = createEmptySession();
                    return { [s.id]: s };
                  })();
            setSessions(next);
            const savedCur = localStorage.getItem(`krushi_cur_${u.uid}`);
            if (savedCur && next[savedCur]) {
              setCur(savedCur);
            } else {
              const sorted = Object.values(next).sort(
                (a, b) => (b.updatedAt || 0) - (a.updatedAt || 0)
              );
              setCur(sorted[0]!.id);
            }
          }
        } else {
          // Logged out / unauthenticated
          setUser(null);
          localStorage.removeItem("krushi_user");
          const guestLocal = sanitizeSessions(loadLocalSessions(null));
          const next =
            Object.keys(guestLocal).length > 0
              ? guestLocal
              : (() => {
                  const s = createEmptySession();
                  return { [s.id]: s };
                })();
          setSessions(next);
          setCur(Object.keys(next)[0]!);
          setShowLoginGate(true);
        }
      });
    })();
    return () => unsub();
  }, [settings.saveHistory]);

  const persist = useCallback(
    (next: Record<string, Session>, sessionId?: string) => {
      if (settings.saveHistory) saveLocalSessions(next, user?.uid);
      const id = sessionId || cur;
      if (id && next[id] && user?.uid && !user?.isDemo) {
        void saveSession(id, next[id].messages);
      }
    },
    [cur, settings.saveHistory, user]
  );

  const selectSession = useCallback((id: string) => {
    setCur(id);
    setSidebarOpen(false);
    try {
      const uidKey = user?.uid || "guest";
      localStorage.setItem(`krushi_cur_${uidKey}`, id);
    } catch {}
  }, [user]);

  const current = sessions[cur];
  const messages = current?.messages || [];
  const showOverview = messages.length === 0 && !loading;

  const filtered = useMemo(() => {
    const list = Object.values(sanitizeSessions(sessions)).sort(
      (a, b) => (b.updatedAt || 0) - (a.updatedAt || 0)
    );
    if (!search.trim()) return list;
    const q = search.toLowerCase();
    return list.filter((s) => displaySessionTitle(s).toLowerCase().includes(q));
  }, [sessions, search]);

  const patchSettings = (patch: Partial<AppSettings>) =>
    setSettings((s) => ({ ...s, ...patch }));

  const handleNew = () => {
    const s = createEmptySession();
    setSessions((prev) => {
      const next = { [s.id]: s, ...prev };
      persist(next, s.id);
      return next;
    });
    setCur(s.id);
    try {
      const uidKey = user?.uid || "guest";
      localStorage.setItem(`krushi_cur_${uidKey}`, s.id);
    } catch {}
    setSidebarOpen(false);
    setError(null);
  };

  const renameSession = (id: string) => {
    const s = sessions[id];
    if (!s) return;
    const title = window.prompt("Rename chat", s.title || "New chat");
    if (title == null || !title.trim()) return;
    setSessions((prev) => {
      const next = { ...prev, [id]: { ...prev[id]!, title: title.trim(), updatedAt: Date.now() } };
      persist(next, id);
      return next;
    });
  };

  const deleteSessionLocal = async (id: string) => {
    if (!confirm("Delete this chat?")) return;
    await deleteSession(id);
    setSessions((prev) => {
      const next = { ...prev };
      delete next[id];
      if (!Object.keys(next).length) {
        const s = createEmptySession();
        next[s.id] = s;
        setCur(s.id);
      } else if (cur === id) {
        setCur(Object.keys(next)[0]!);
      }
      persist(next);
      return next;
    });
  };

  const duplicateSession = (id: string) => {
    const s = sessions[id];
    if (!s) return;
    const copy: Session = {
      id: newSessionId(),
      title: `${s.title || "Chat"} (copy)`,
      messages: [...s.messages],
      updatedAt: Date.now(),
    };
    setSessions((prev) => {
      const next = { [copy.id]: copy, ...prev };
      persist(next, copy.id);
      return next;
    });
    setCur(copy.id);
  };

  const clearAll = async () => {
    if (!confirm("Delete all chats on this account?")) return;
    const ids = Object.keys(sessions);
    for (const id of ids) await deleteSession(id);
    clearLocalSessions(user?.uid);
    const s = createEmptySession();
    const fresh = { [s.id]: s };
    setSessions(fresh);
    setCur(s.id);
    if (settings.saveHistory) saveLocalSessions(fresh, user?.uid);
  };

  const [attachedImage, setAttachedImage] = useState<AttachedImageData | null>(null);

  const exportChats = () => {
    const blob = new Blob([JSON.stringify(sessions, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `krushi-chats-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const send = async (forced?: string, forcedImage?: string) => {
    const q = (forced ?? input).trim();
    const imgBase64 = forcedImage ?? attachedImage?.base64 ?? null;
    const imgPreview = attachedImage?.preview ?? null;
    if ((!q && !imgBase64) || loading || !cur) return;

    if (!isLocalReviewMode() && !localGuest) {
      try {
        const authUser = getFirebaseAuth().currentUser;
        if (!authUser) {
          setShowLoginGate(true);
          setError("कृपया चॅट सुरू करण्यासाठी आधी Google ने लॉगिन करा.");
          return;
        }
      } catch {
        setShowLoginGate(true);
        return;
      }
    }

    const userMsg: ChatMessage = {
      role: "user",
      content: q || (imgBase64 ? "📷 [पिकाचा फोटो] या पानावरील रोग व कीड लक्षणे तपासा व उपाय सांगा." : ""),
      // Store data URI (base64) so chat preview survives blob URL revoke; fallback to preview for non-base64
      imageUrl: imgBase64 || imgPreview || undefined,
      // Keep base64 for retry after failures (P1.7)
      ...(imgBase64 ? { imageBase64: imgBase64 } as any : {}),
      id: `usr_${Date.now()}`,
    };
    const sess = sessions[cur] || createEmptySession();
    const prior = sess.messages || [];
    const updatedMsgs = [...prior, userMsg];
    const title =
      prior.length === 0
        ? titleFromMessages([{ role: "user", content: q || "पिकाचा फोटो" }])
        : displaySessionTitle(sess);
    const updatedSess: Session = {
      ...sess,
      id: cur,
      title,
      messages: updatedMsgs,
      updatedAt: Date.now(),
    };

    setSessions((prev) => {
      const next = { ...prev, [cur]: updatedSess };
      persist(next, cur);
      return next;
    });
    if (!forced) setInput("");
    setAttachedImage(null);
    setLoading(true);
    setError(null);

    try {
      const data = await postChat(q, prior, imgBase64);
      if (data.free_tier) setFreeTier(data.free_tier);
      const bot: ChatMessage = {
        role: "assistant",
        content: data.answer || data.answer_clean || "",
        data,
      };
      setSessions((prev) => {
        const base = prev[cur] || updatedSess;
        const nextSess = {
          ...base,
          messages: [...(base.messages || []), bot],
          updatedAt: Date.now(),
        };
        const next = { ...prev, [cur]: nextSess };
        persist(next, cur);
        return next;
      });
      if (settings.notifications && "Notification" in window && Notification.permission === "granted") {
        new Notification("Krushi Mitra", { body: "Answer ready" });
      }
    } catch (e: any) {
      const status = e?.status;
      const msg = String(e?.message || e);
      if (status === 401) {
        setShowLoginGate(true);
        setError("Unauthorized (401) — कृपया Google ने पुन्हा लॉगिन करा.");
      } else if (status === 429) {
        setError("Daily limit or rate limit reached. थोडा वेळ थांबा.");
      } else {
        setError(msg);
      }
      const errorMsg: ChatMessage = {
        role: "error",
        content: msg || "काही अडचण आली. कृपया पुन्हा प्रयत्न करा.",
        failedQuery: q,
        failedImage: (imgBase64 as any) || undefined,
        error: true,
        id: `err-${Date.now().toString(36)}`,
      } as any;
      setSessions((prev) => {
        const base = prev[cur] || updatedSess;
        const next = {
          ...prev,
          [cur]: { ...base, messages: [...(base.messages || []), errorMsg] },
        };
        persist(next, cur);
        return next;
      });
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = async () => {
    try {
      setAuthLoading(true);
      setError(null);
      if (isLocalHost() && new URLSearchParams(location.search).get("demo") === "1") {
        setError("Demo query param cannot use fake Google login. Use real Google login.");
        setAuthLoading(false);
        return;
      }
      const u = await loginWithGoogle();
      if (u) {
        setShowLoginGate(false);
        setError(null);
      }
    } catch (e: any) {
      console.error("Login handler error:", e);
      const code = e?.code || "";
      if (code === "auth/unauthorized-domain") {
        setError("हा डोमेन Firebase Auth मध्ये अधिकृत नाही (chat.aikrushimitra.in).");
      } else if (code === "auth/popup-closed-by-user") {
        setError("गूगल लॉगिन विंडो बंद झाली. कृपया पुन्हा प्रयत्न करा.");
      } else if (code === "auth/popup-blocked") {
        setError("ब्राउझरने लॉगिन पॉपअप ब्लॉक केले. कृपया पॉपअपला परवानगी द्या किंवा पुन्हा क्लिक करा.");
      } else {
        setError(e?.message || "Google लॉगिन अयशस्वी. कृपया पुन्हा प्रयत्न करा.");
      }
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = async () => {
    if (isLocalReviewMode() || localGuest) {
      setUser(null);
      setLocalGuest(false);
      const s = createEmptySession();
      setSessions({ [s.id]: s });
      setCur(s.id);
      setShowLoginGate(true);
      return;
    }
    await logoutGoogle();
    setUser(null);
    const s = createEmptySession();
    setSessions({ [s.id]: s });
    setCur(s.id);
    setShowLoginGate(true);
  };

  // Full-screen login (ChatGPT style) when not authenticated and not local review
  if (showLoginGate && !isLocalReviewMode() && !localGuest && !user) {
    return (
      <LoginPage
        onGoogle={() => void handleLogin()}
        onContinueLocal={
          isLocalReviewMode()
            ? () => {
                setLocalGuest(true);
                setShowLoginGate(false);
                setUser({
                  uid: "guest-local",
                  displayName: "Guest (Local Test)",
                  email: "",
                  photoURL: "",
                  provider: "guest",
                  isDemo: true,
                  verified: false,
                });
              }
            : undefined
        }
        loading={authLoading}
        error={error}
      />
    );
  }

  return (
    <div
      className={cn(
        "app-ultra flex h-screen w-screen overflow-hidden text-slate-100",
        settings.density === "compact" && "density-compact"
      )}
    >
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        sessions={filtered}
        currentId={cur}
        onSelect={selectSession}
        onNew={handleNew}
        search={search}
        onSearch={setSearch}
        user={user}
        onLogin={() => setShowLoginGate(true)}
        onLogout={() => void handleLogout()}
        onSwitchAccount={() => void handleLogin()}
        onSettings={() => {
          setSettingsTab("general");
          setSettingsOpen(true);
        }}
        onHelp={() => {
          setSettingsTab("about");
          setSettingsOpen(true);
        }}
        onRenameSession={renameSession}
        onDeleteSession={(id) => void deleteSessionLocal(id)}
        onDuplicateSession={duplicateSession}
        healthOk={healthOk}
      />

      <main className="relative flex h-full min-w-0 flex-1 flex-col overflow-hidden">
        <header className="sticky top-0 z-20 flex h-12 shrink-0 items-center justify-between border-b border-white/[0.05] bg-[#050a07]/90 px-2.5 backdrop-blur-2xl sm:h-14 sm:px-4">
          <div className="flex min-w-0 items-center gap-1 sm:gap-2">
            <button
              type="button"
              className="rounded-xl p-2.5 text-zinc-400 transition hover:bg-white/5 hover:text-zinc-200 md:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
              </svg>
            </button>
            <button
              type="button"
              className="hidden rounded-xl p-2 text-zinc-500 transition hover:bg-white/5 hover:text-zinc-300 md:inline-flex"
              onClick={() => setSidebarCollapsed((c) => !c)}
              title="Toggle sidebar"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
              </svg>
            </button>
            <div className="min-w-0 pl-0.5">
              <button
                type="button"
                onClick={handleNew}
                className="truncate text-left text-[13.5px] font-semibold tracking-tight text-zinc-100 transition hover:text-white sm:text-[14.5px]"
                title="नवीन संवाद (New Chat / Overview)"
              >
                {showOverview ? "AI Krushi Mitra" : displaySessionTitle(current) || "Chat"}
              </button>
              {showOverview && (
                <div className="hidden text-[10px] text-zinc-600 sm:block">
                  Chat product ·{" "}
                  <a
                    href={getSiteUrl()}
                    className="text-emerald-500/80 hover:text-emerald-400"
                    target="_blank"
                    rel="noreferrer"
                  >
                    aikrushimitra.in
                  </a>
                </div>
              )}
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {/* Header Language Segment Switcher */}
            <div className="flex items-center rounded-full border border-white/[0.08] bg-black/40 p-0.5 backdrop-blur-xl">
              {(["mr", "hi", "en"] as const).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => patchSettings({ language: lang })}
                  className={cn(
                    "rounded-full px-2 py-0.5 text-[10.5px] font-bold transition-all sm:px-2.5 sm:text-[11px]",
                    settings.language === lang
                      ? "bg-[#D6FF3A] text-black shadow-[0_0_12px_rgba(214,255,58,0.4)]"
                      : "text-zinc-400 hover:text-white"
                  )}
                >
                  {lang === "mr" ? "मराठी" : lang === "hi" ? "हिंदी" : "EN"}
                </button>
              ))}
            </div>

            {freeTier && !freeTier.unlimited && (
              <span className="hidden rounded-full border border-white/[0.06] bg-white/[0.03] px-2 py-1 font-mono text-[10px] text-zinc-500 sm:inline-block sm:px-2.5">
                {freeTier.remaining ?? "?"} left
              </span>
            )}
            <button
              type="button"
              onClick={() => {
                setSettingsTab("general");
                setSettingsOpen(true);
              }}
              className="rounded-xl p-2 text-zinc-400 transition hover:bg-white/5 hover:text-zinc-200"
              title="Settings"
              aria-label="Settings"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path
                  d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z"
                  stroke="currentColor"
                  strokeWidth="1.6"
                />
                <path
                  d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1.08V21a2 2 0 1 1-4 0v-.09A1.7 1.7 0 0 0 9 19.4a1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1.08-.4H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1.08V3a2 2 0 1 1 4 0v.09A1.7 1.7 0 0 0 15 4.6a1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9c.24.3.4.66.4 1.05v.1c0 .4.16.77.4 1.05.24.28.58.45.95.45H21a2 2 0 1 1 0 4h-.09c-.37 0-.71.17-.95.45-.24.28-.4.65-.4 1.05v.1c0 .39-.16.75-.4 1.05Z"
                  stroke="currentColor"
                  strokeWidth="1.35"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
          </div>
        </header>

        {loading && !showOverview && (
          <ThinkingBar
            active
            cropPestAnimation={settings.cropPestAnimation ?? true}
            language={settings.language}
          />
        )}

        {error && (
          <div className="mx-auto w-full max-w-[720px] px-3 pt-2.5 sm:px-5">
            <div className="flex items-start justify-between gap-3 rounded-2xl border border-amber-500/25 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-50">
              <span className="min-w-0 break-words leading-relaxed">{error}</span>
              <button
                type="button"
                className="shrink-0 rounded-lg px-1.5 py-0.5 text-amber-200/80 hover:bg-amber-500/20"
                onClick={() => setError(null)}
              >
                ✕
              </button>
            </div>
          </div>
        )}

        <div className="chat-scroll min-h-0 flex-1 overflow-y-auto scrollbar-thin">
          {showOverview ? (
            <Overview onPrompt={(q) => void send(q)} disabled={loading} userName={user?.displayName} language={settings.language} />
          ) : (
            <MessageList
              messages={messages}
              loading={loading}
              onSend={(q) => void send(q)}
              showFollowUps={settings.showFollowUps}
              showReasoning={settings.showReasoning}
              compact={settings.density === "compact"}
              language={settings.language}
              cropPestAnimation={settings.cropPestAnimation ?? true}
            />
          )}
        </div>

        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send()}
          attachedImage={attachedImage}
          onAttachImage={setAttachedImage}
          loading={loading}
          enterToSend={settings.enterToSend}
          language={settings.language}
        />
      </main>

      <SettingsModal
        open={settingsOpen}
        tab={settingsTab}
        onTab={setSettingsTab}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        onChange={patchSettings}
        user={user}
        freeTier={freeTier}
        healthOk={healthOk}
        onLogin={() => {
          setSettingsOpen(false);
          setShowLoginGate(true);
        }}
        onLogout={() => void handleLogout()}
        onClearHistory={() => void clearAll()}
        onExport={exportChats}
      />
    </div>
  );
}
