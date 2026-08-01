import { useCallback, useEffect, useMemo, useState } from "react";
import type { ChatMessage, FreeTierInfo, Session, UserInfo } from "./types";
import {
  deleteSession,
  fetchHealth,
  fetchSessions,
  loadLocalSessions,
  postChat,
  saveLocalSessions,
  saveSession,
  sessionsFromCloud,
} from "./lib/api";
import { isLocalReviewMode, getRuntimeInfo } from "./lib/config";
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
import { Composer } from "./components/Composer";
import { SettingsModal } from "./components/settings/SettingsModal";
import { LoginPage } from "./components/LoginPage";
import { ThinkingBar } from "./components/ThinkingBar";
import { QueryTicker } from "./components/QueryTicker";
import { cn } from "./lib/cn";

function newSessionId() {
  return `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

function createEmptySession(): Session {
  return { id: newSessionId(), title: "New chat", messages: [], updatedAt: Date.now() };
}

export default function App() {
  const [sessions, setSessions] = useState<Record<string, Session>>(() => loadLocalSessions());
  const [cur, setCur] = useState<string>("");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [search, setSearch] = useState("");
  const [user, setUser] = useState<UserInfo | null>(null);
  const [healthOk, setHealthOk] = useState<boolean | null>(null);
  const [freeTier, setFreeTier] = useState<FreeTierInfo | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("general");
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings());
  const [showLoginGate, setShowLoginGate] = useState(false);
  const [localGuest, setLocalGuest] = useState(false);

  // Ensure session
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
  }, [settings]);

  useEffect(() => {
    let unsub = () => {};
    (async () => {
      if (isLocalReviewMode()) {
        setUser({
          uid: "local-review-user",
          displayName: "Local Reviewer",
          email: "review@localhost",
          photoURL: "",
          provider: "local-review",
          isDemo: true,
          verified: false,
        });
        setLocalGuest(true);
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
          const cloud = await fetchSessions();
          const mapped = sessionsFromCloud(cloud);
          if (Object.keys(mapped).length) {
            setSessions((prev) => {
              const merged = { ...prev, ...mapped };
              if (settings.saveHistory) saveLocalSessions(merged);
              return merged;
            });
            setCur(Object.keys(mapped)[0]!);
          }
        } else {
          setUser(null);
          localStorage.removeItem("krushi_user");
          setShowLoginGate(true);
        }
      });
    })();
    return () => unsub();
  }, [settings.saveHistory]);

  const persist = useCallback(
    (next: Record<string, Session>, sessionId?: string) => {
      if (settings.saveHistory) saveLocalSessions(next);
      const id = sessionId || cur;
      if (id && next[id]) void saveSession(id, next[id].messages);
    },
    [cur, settings.saveHistory]
  );

  const current = sessions[cur];
  const messages = current?.messages || [];
  const showOverview = messages.length === 0 && !loading;

  const filtered = useMemo(() => {
    const list = Object.values(sessions).sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
    if (!search.trim()) return list;
    const q = search.toLowerCase();
    return list.filter((s) => (s.title || "").toLowerCase().includes(q));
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
    if (!confirm("Delete all chats on this device?")) return;
    const ids = Object.keys(sessions);
    for (const id of ids) await deleteSession(id);
    const s = createEmptySession();
    setSessions({ [s.id]: s });
    setCur(s.id);
    if (settings.saveHistory) saveLocalSessions({ [s.id]: s });
  };

  const exportChats = () => {
    const blob = new Blob([JSON.stringify(sessions, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `krushi-chats-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const send = async (forced?: string) => {
    const q = (forced ?? input).trim();
    if (!q || loading || !cur) return;

    if (!isLocalReviewMode() && !localGuest) {
      try {
        const authUser = getFirebaseAuth().currentUser;
        if (!authUser) {
          setShowLoginGate(true);
          setError("Please sign in with Google to chat.");
          return;
        }
      } catch {
        setShowLoginGate(true);
        return;
      }
    }

    const userMsg: ChatMessage = { role: "user", content: q };
    const sess = sessions[cur] || createEmptySession();
    const prior = sess.messages || [];
    const updatedMsgs = [...prior, userMsg];
    const title = prior.length === 0 ? (q.length > 36 ? q.slice(0, 36) + "…" : q) : sess.title;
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
    setLoading(true);
    setError(null);

    try {
      const data = await postChat(q, prior);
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
        setError("Unauthorized — please sign in again.");
      } else if (status === 429) {
        setError("Daily limit or rate limit reached. Try again later.");
      } else {
        setError(msg);
      }
      const fallback: ChatMessage = {
        role: "assistant",
        content: "Something went wrong. Please try again.",
        data: {
          answer: msg,
          premium: {
            title: "Couldn't complete request",
            direct_answer: msg,
            type: "general",
            meta: { neural: false, model_name: "client-error", mode: "error" },
          },
        },
      };
      setSessions((prev) => {
        const base = prev[cur] || updatedSess;
        const next = {
          ...prev,
          [cur]: { ...base, messages: [...(base.messages || []), fallback] },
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
      if (isLocalHost() && new URLSearchParams(location.search).get("demo") === "1") {
        setError("Demo query param cannot use fake Google login. Use Continue without account, or real Google.");
        return;
      }
      await loginWithGoogle();
      setShowLoginGate(false);
      setError(null);
    } catch (e: any) {
      setError(e?.message || "Login failed");
    }
  };

  const handleLogout = async () => {
    if (isLocalReviewMode() || localGuest) {
      setUser(null);
      setLocalGuest(false);
      setShowLoginGate(true);
      return;
    }
    await logoutGoogle();
    setUser(null);
    setShowLoginGate(true);
  };

  // Full-screen login (ChatGPT style) when not authenticated and not local review
  if (showLoginGate && !isLocalReviewMode() && !localGuest && !user) {
    return (
      <LoginPage
        onGoogle={() => void handleLogin()}
        onContinueLocal={() => {
          setLocalGuest(true);
          setShowLoginGate(false);
          setUser({
            uid: "guest-local",
            displayName: "Guest",
            email: "",
            photoURL: "",
            provider: "guest",
            isDemo: true,
            verified: false,
          });
        }}
        error={error}
      />
    );
  }

  return (
    <div
      className={cn(
        "app-ultra flex h-full text-slate-100",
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
        onSelect={(id) => {
          setCur(id);
          setSidebarOpen(false);
        }}
        onNew={handleNew}
        search={search}
        onSearch={setSearch}
        user={user}
        onLogin={() => setShowLoginGate(true)}
        onLogout={() => void handleLogout()}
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

      <main className="relative flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-emerald-500/15 bg-[#070d08]/80 px-3 backdrop-blur-xl sm:px-4">
          <div className="flex items-center gap-2">
            <button
              type="button"
              className="rounded-xl border border-emerald-500/20 p-2 text-emerald-400 hover:bg-emerald-950/50 md:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
            >
              ☰
            </button>
            <button
              type="button"
              className="hidden rounded-xl border border-emerald-500/15 p-2 text-zinc-500 hover:bg-emerald-950/40 md:inline-flex"
              onClick={() => setSidebarCollapsed((c) => !c)}
              title="Toggle sidebar"
            >
              ☰
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="truncate text-sm font-bold text-slate-100">
                  {showOverview ? "AI Krushi Mitra" : current?.title || "Chat"}
                </span>
                <span className="chip-pro hidden sm:inline-flex">
                  <span className="live-dot h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  ऑनलाईन
                </span>
              </div>
              <div className="font-mono text-[10px] text-zinc-500">
                Ultra Pro · edge + multi-agent · kv-agri-18m
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            {freeTier && !freeTier.unlimited && (
              <span className="hidden rounded-full border border-emerald-500/20 bg-emerald-950/40 px-2.5 py-1 font-mono text-[10px] text-emerald-400/90 sm:inline">
                {freeTier.remaining ?? "?"} left
              </span>
            )}
            <button
              type="button"
              onClick={() => {
                setSettingsTab("general");
                setSettingsOpen(true);
              }}
              className="rounded-xl border border-emerald-500/20 px-3 py-1.5 text-xs font-bold text-emerald-400 transition hover:bg-emerald-950/50"
              title="Settings"
            >
              ⚙️ Settings
            </button>
          </div>
        </header>

        <ThinkingBar active={loading && settings.streamStyle} />

        {error && (
          <div className="mx-auto w-full max-w-3xl px-3 pt-3 sm:px-4">
            <div className="flex items-start justify-between gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-50">
              <span>{error}</span>
              <button type="button" className="text-amber-200/80" onClick={() => setError(null)}>
                ✕
              </button>
            </div>
          </div>
        )}

        <div className="min-h-0 flex-1 overflow-y-auto scrollbar-thin">
          {showOverview ? (
            <Overview
              onPrompt={(q) => void send(q)}
              userName={user?.displayName}
            />
          ) : (
            <MessageList
              messages={messages}
              loading={loading && settings.streamStyle}
              onSend={(q) => void send(q)}
              showFollowUps={settings.showFollowUps}
              showReasoning={settings.showReasoning}
              compact={settings.density === "compact"}
            />
          )}
        </div>

        {showOverview && <QueryTicker onSend={(q) => void send(q)} />}

        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send()}
          loading={loading}
          enterToSend={settings.enterToSend}
          placeholder={
            settings.language === "en"
              ? "Message Krushi Mitra…"
              : "कृषी मित्राला विचारा… (मराठी / English)"
          }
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
