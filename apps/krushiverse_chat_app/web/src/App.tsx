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
import {
  getFirebaseAuth,
  initAppCheckIfConfigured,
  isLocalHost,
  loginWithGoogle,
  logoutGoogle,
  userFromFirebase,
  watchAuth,
} from "./lib/firebase";
import { Sidebar } from "./components/Sidebar";
import { Overview } from "./components/Overview";
import { MessageList } from "./components/MessageList";
import { Composer } from "./components/Composer";
import { AuthModal } from "./components/AuthModal";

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
  const [search, setSearch] = useState("");
  const [user, setUser] = useState<UserInfo | null>(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [healthOk, setHealthOk] = useState<boolean | null>(null);
  const [freeTier, setFreeTier] = useState<FreeTierInfo | null>(null);
  const [accountOpen, setAccountOpen] = useState(false);

  // Ensure at least one session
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
    initAppCheckIfConfigured();
    fetchHealth().then((h) => setHealthOk(Boolean(h?.ok)));
  }, []);

  useEffect(() => {
    try {
      getFirebaseAuth();
    } catch (e) {
      console.warn("Firebase auth init", e);
    }
    const unsub = watchAuth(async (u) => {
      if (u) {
        const info = userFromFirebase(u);
        setUser(info);
        localStorage.setItem("krushi_user", JSON.stringify(info));
        const cloud = await fetchSessions();
        const mapped = sessionsFromCloud(cloud);
        if (Object.keys(mapped).length) {
          setSessions((prev) => {
            const merged = { ...prev, ...mapped };
            saveLocalSessions(merged);
            return merged;
          });
          setCur(Object.keys(mapped)[0]!);
        }
      } else {
        setUser(null);
        localStorage.removeItem("krushi_user");
      }
    });
    return () => unsub();
  }, []);

  const persist = useCallback((next: Record<string, Session>, sessionId?: string) => {
    saveLocalSessions(next);
    const id = sessionId || cur;
    if (id && next[id]) {
      void saveSession(id, next[id].messages);
    }
  }, [cur]);

  const current = sessions[cur];
  const messages = current?.messages || [];
  const showOverview = messages.length === 0 && !loading;

  const filtered = useMemo(() => {
    const list = Object.values(sessions).sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
    if (!search.trim()) return list;
    const q = search.toLowerCase();
    return list.filter((s) => (s.title || "").toLowerCase().includes(q));
  }, [sessions, search]);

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

  const send = async (forced?: string) => {
    const q = (forced ?? input).trim();
    if (!q || loading || !cur) return;

    const authUser = getFirebaseAuth().currentUser;
    if (!authUser) {
      setAuthOpen(true);
      setError("कृपया Google लॉगिन करा — real Firebase token required.");
      return;
    }

    const userMsg: ChatMessage = { role: "user", content: q };
    const sess = sessions[cur] || createEmptySession();
    const prior = sess.messages || [];
    const updatedMsgs = [...prior, userMsg];
    const title = prior.length === 0 ? (q.length > 32 ? q.slice(0, 32) + "…" : q) : sess.title;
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
    } catch (e: any) {
      const status = e?.status;
      const msg = String(e?.message || e);
      if (status === 401) {
        setAuthOpen(true);
        setError("Unauthorized — please sign in again.");
      } else if (status === 429) {
        setError(msg.includes("free-tier") || msg.includes("Daily") ? msg : "Rate limit — try later.");
      } else {
        setError(msg);
      }
      const fallback: ChatMessage = {
        role: "assistant",
        content: "तात्पुरती त्रुटी. कृपया पुन्हा प्रयत्न करा.",
        data: {
          answer: "तात्पुरती त्रुटी. कृपया पुन्हा प्रयत्न करा.",
          premium: {
            title: "Error",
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
        setError("Demo UI cannot call API without Firebase. Use real Google login.");
        return;
      }
      await loginWithGoogle();
      setAuthOpen(false);
      setError(null);
    } catch (e: any) {
      setError(e?.message || "Login failed");
    }
  };

  const clearAll = async () => {
    if (!confirm("Clear all local chat history?")) return;
    const ids = Object.keys(sessions);
    for (const id of ids) await deleteSession(id);
    const s = createEmptySession();
    setSessions({ [s.id]: s });
    setCur(s.id);
    saveLocalSessions({ [s.id]: s });
  };

  return (
    <div className="app-shell flex h-full text-grok-ink">
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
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
        onLogin={() => setAuthOpen(true)}
        onAccount={() => setAccountOpen(true)}
        healthOk={healthOk}
      />

      <main className="relative flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-zinc-800/60 px-3 sm:px-4">
          <div className="flex items-center gap-2">
            <button
              type="button"
              className="rounded-lg border border-zinc-800 p-2 text-zinc-400 md:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              ☰
            </button>
            <div>
              <div className="text-sm font-semibold text-zinc-100">
                {showOverview ? "Overview" : current?.title || "Chat"}
              </div>
              <div className="font-mono text-[10px] text-zinc-600">
                {freeTier
                  ? freeTier.unlimited
                    ? "quota · unlimited"
                    : `quota · ${freeTier.remaining ?? "?"} left / ${freeTier.limit}`
                  : "AI Krushi Mitra"}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {!user && (
              <button
                type="button"
                onClick={() => setAuthOpen(true)}
                className="rounded-full bg-emerald-500 px-3 py-1.5 text-xs font-bold text-black hover:bg-emerald-400"
              >
                Login
              </button>
            )}
          </div>
        </header>

        {error && (
          <div className="mx-auto w-full max-w-3xl px-3 pt-3 sm:px-4">
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-100">
              {error}
            </div>
          </div>
        )}

        <div className="min-h-0 flex-1 overflow-y-auto scrollbar-thin">
          {showOverview ? (
            <Overview onPrompt={(q) => void send(q)} />
          ) : (
            <MessageList messages={messages} loading={loading} onSend={(q) => void send(q)} />
          )}
        </div>

        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send()}
          loading={loading}
          disabled={false}
        />
      </main>

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onLogin={() => void handleLogin()}
        error={error}
      />

      {accountOpen && user && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-3xl border border-zinc-800 bg-zinc-950 p-6">
            <h3 className="font-display text-lg font-bold">{user.displayName}</h3>
            <p className="mt-1 text-xs text-zinc-500">{user.email}</p>
            <p className="mt-2 font-mono text-[10px] text-zinc-600">UID: {user.uid}</p>
            <div className="mt-5 flex flex-col gap-2">
              <button
                type="button"
                onClick={() => void clearAll()}
                className="rounded-xl border border-zinc-700 py-2 text-xs text-zinc-300"
              >
                Clear history
              </button>
              <button
                type="button"
                onClick={async () => {
                  await logoutGoogle();
                  setAccountOpen(false);
                  window.location.reload();
                }}
                className="rounded-xl border border-red-900/50 bg-red-950/40 py-2 text-xs text-red-300"
              >
                Sign out
              </button>
              <button
                type="button"
                onClick={() => setAccountOpen(false)}
                className="rounded-xl bg-emerald-500 py-2 text-xs font-bold text-black"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
