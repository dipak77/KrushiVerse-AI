import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
  cancelQueuedSave,
  cancelAllQueuedSaves,
  sessionsFromCloud,
  sanitizeSessions,
  mergeSessionMaps,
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
import { AdminObservabilityModal } from "./components/admin/AdminObservabilityModal";
import { LoginPage } from "./components/LoginPage";
import { ThinkingBar } from "./components/ThinkingBar";
import { CommandPalette } from "./components/CommandPalette";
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
  const [adminObservabilityOpen, setAdminObservabilityOpen] = useState(false);
  // B3: monotonically increasing token; async chat handlers compare before writing state
  const sendSeqRef = useRef(0);
  // Account changes need their own epoch: uid alone is insufficient for an
  // A → B → A switch because an old A cloud fetch would otherwise look current.
  const authEpochRef = useRef(0);
  // D1: polite live-region announcements for async chat state changes
  const [liveMsg, setLiveMsg] = useState("");
  const announce = (m: string) => setLiveMsg(m);
  // D4: offline awareness for rural/low connectivity
  const [online, setOnline] = useState(typeof navigator === "undefined" ? true : navigator.onLine);
  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);
  // B2: mirror of sessions for pure transitions + stale-write detection
  const sessionsRef = useRef(sessions);
  // F14: auth-epoch mirror — async completions compare against the CURRENT
  // account, so a delayed response for A can never overwrite B's state.
  const userRef = useRef(user);
  useEffect(() => { userRef.current = user; }, [user]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [search, setSearch] = useState("");
  const [healthOk, setHealthOk] = useState<boolean | null>(null);
  const [freeTier, setFreeTier] = useState<FreeTierInfo | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("general");
  const [cmdOpen, setCmdOpen] = useState(false);
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings());
  const [showLoginGate, setShowLoginGate] = useState(false);
  const [localGuest, setLocalGuest] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);
  const [mobileLangOpen, setMobileLangOpen] = useState(false);
  const mobileLangRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (mobileLangRef.current && !mobileLangRef.current.contains(e.target as Node)) {
        setMobileLangOpen(false);
      }
    };
    if (mobileLangOpen) document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [mobileLangOpen]);


  // One-time sanitize of legacy "undefined" titles / corrupt sessions.
  // B2 fix: no side effects inside the updater — persistence happens below, outside.
  useEffect(() => {
    const prev = sessionsRef.current;
    const clean = sanitizeSessions(prev);
    // Prune redundant empty sessions so only non-empty sessions (or at most 1 empty session) survive
    const nonEmpty: Record<string, Session> = {};
    for (const [id, sess] of Object.entries(clean)) {
      if (sess && Array.isArray(sess.messages) && sess.messages.length > 0) {
        nonEmpty[id] = sess;
      }
    }
    let final = Object.keys(nonEmpty).length > 0 ? nonEmpty : clean;
    if (!Object.keys(final).length) {
      const s = createEmptySession();
      final = { [s.id]: s };
    } else {
      const emptyIds = Object.keys(final).filter((id) => !final[id]?.messages || final[id]!.messages.length === 0);
      if (emptyIds.length > 1) {
        const keepId = (cur && emptyIds.includes(cur)) ? cur : emptyIds[0]!;
        for (const eId of emptyIds) {
          if (eId !== keepId) {
            delete final[eId];
          }
        }
      }
      const pk = Object.keys(prev).sort().join(",");
      const ck = Object.keys(final).sort().join(",");
      if (pk === ck) {
        let same = true;
        for (const id of Object.keys(final)) {
          if (
            prev[id]?.title !== final[id]?.title ||
            (prev[id]?.messages?.length || 0) !== (final[id]?.messages?.length || 0)
          ) { same = false; break; }
        }
        if (same) return; // nothing changed - avoid render loop
      }
    }
    sessionsRef.current = final;
    setSessions(final);
    if (settings.saveHistory) saveLocalSessions(final, user?.uid);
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
    const applyTheme = () => {
      const resolved =
        settings.theme === "system"
          ? window.matchMedia?.("(prefers-color-scheme: light)")?.matches
            ? "light"
            : "dark"
          : settings.theme;
      document.documentElement.dataset.theme = resolved;
      const metaTheme = document.querySelector('meta[name="theme-color"]');
      if (metaTheme) {
        metaTheme.setAttribute(
          "content",
          resolved === "light" ? "#FAFBF8" : resolved === "emerald" ? "#040D07" : resolved === "oled" ? "#000000" : resolved === "dim" ? "#121517" : "#040805"
        );
      }
    };
    applyTheme();
    document.documentElement.dataset.density = settings.density;
    document.documentElement.lang = settings.language === "auto" ? "mr" : settings.language;

    if (settings.theme === "system" && window.matchMedia) {
      const mq = window.matchMedia("(prefers-color-scheme: light)");
      mq.addEventListener?.("change", applyTheme);
      return () => mq.removeEventListener?.("change", applyTheme);
    }
  }, [settings]);

  // Global ⌘K / Ctrl+K shortcut for Command Palette
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    let unsub: (() => void) | null = null;
    let cancelled = false; // B4 fix: late async assignment must not orphan the listener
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
        userRef.current = localUser;
        authEpochRef.current += 1;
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

      const off = watchAuth(async (u) => {
        if (cancelled) return; // torn down before first auth event
        const authEpoch = ++authEpochRef.current;
        // Make an account boundary synchronous.  Effects update refs after a
        // render, which leaves a window where an old async result can write a
        // newly selected user's state.
        sendSeqRef.current += 1;
        cancelAllQueuedSaves();
        setLoading(false);
        if (u) {
          const info = userFromFirebase(u);
          userRef.current = info;
          setUser(info);
          setShowLoginGate(false);
          setLocalGuest(false);
          localStorage.setItem("krushi_user", JSON.stringify(info));

          // 1. Immediately switch in-memory state to this specific user's local session cache
          const localClean = sanitizeSessions(loadLocalSessions(u.uid));
          const localNext =
            Object.keys(localClean).length > 0
              ? localClean
              : (() => {
                  const s = createEmptySession();
                  return { [s.id]: s };
                })();
          sessionsRef.current = localNext;
          setSessions(localNext);
          const localSavedCur = localStorage.getItem(`krushi_cur_${u.uid}`);
          setCur(localSavedCur && localNext[localSavedCur] ? localSavedCur : Object.keys(localNext)[0]!);

          // 2. Fetch cloud sessions for this authenticated user.
          // F02/F14: auth epoch — capture the uid before the await and drop
          // the merge if a different account is active when it resolves.
          const fetchUid = u.uid;
          const cloud = await fetchSessions();
          if (cancelled) return; // torn down before fetch completed
          if (authEpoch !== authEpochRef.current || userRef.current?.uid !== fetchUid) return;
          if (cloud !== null) {
            const mapped = sessionsFromCloud(cloud);
            // B1 fix: smarter than blind {...local, ...cloud} last-writer-wins —
            // keep whichever copy has MORE messages per session (photos/messages
            // no longer vanish when a stale cloud snapshot overwrites newer local).
            const merged = mergeSessionMaps(localClean, mapped);
            const final = sanitizeSessions(merged);
            const next =
              Object.keys(final).length > 0
                ? final
                : (() => {
                    const s = createEmptySession();
                    return { [s.id]: s };
                  })();
            // F02: apply the merged map, not just the cursor — previously the
            // success branch never called setSessions, hiding cloud history
            // and leaking the previous account's map across user switches.
            sessionsRef.current = next;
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
          userRef.current = null;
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
      unsub = off; // assign only after watchAuth returns (B4 leak fix)
    })();
    return () => {
      cancelled = true;
      if (unsub) unsub();
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps — B4 fix: auth wiring runs once

  const persist = useCallback(
    (next: Record<string, Session>, sessionId?: string) => {
      if (settings.saveHistory) saveLocalSessions(next, user?.uid);
      const id = sessionId || cur;
      if (id && next[id] && next[id].messages?.length > 0 && user?.uid && !user?.isDemo) {
        void saveSession(id, next[id].messages, {
          title: next[id].title,
          revision: next[id].updatedAt || Date.now(),
        });
      }
    },
    [cur, settings.saveHistory, user]
  );

  // B2/B3 fix: pure state transitions computed from a ref mirror, side effects
  // (persist) run OUTSIDE setState updaters — no double-fire under StrictMode,
  // no setCur-during-setSessions, and stale async writes are detectable via seq.
  useEffect(() => { sessionsRef.current = sessions; }, [sessions]);

  const commit = useCallback(
    (next: Record<string, Session>, sessionId?: string) => {
      sessionsRef.current = next;
      setSessions(next);
      persist(next, sessionId);
    },
    [persist]
  );

  const selectSession = useCallback((id: string) => {
    if (id === cur) {
      setSidebarOpen(false);
      return;
    }
    const prevMap = sessionsRef.current;
    const currentSess = prevMap[cur];
    let nextMap = prevMap;
    // If navigating away from an empty session with no activity/messages, remove the empty session
    if (currentSess && (!currentSess.messages || currentSess.messages.length === 0)) {
      const { [cur]: _empty, ...rest } = prevMap;
      nextMap = rest;
      cancelQueuedSave(cur);
    }
    if (nextMap !== prevMap) {
      commit(nextMap, id);
    }
    setCur(id);
    setSidebarOpen(false);
    try {
      const uidKey = user?.uid || "guest";
      localStorage.setItem(`krushi_cur_${uidKey}`, id);
    } catch {}
  }, [cur, user, commit]);

  const current = sessions[cur];
  const messages = current?.messages || [];
  const showOverview = messages.length === 0 && !loading;
  const isCurrentEmpty = Boolean(!current || !current.messages || current.messages.length === 0);

  const filtered = useMemo(() => {
    // Only sessions with at least one message/activity should be present in the sidebar list
    const list = Object.values(sanitizeSessions(sessions))
      .filter((s) => s.messages && s.messages.length > 0)
      .sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
    if (!search.trim()) return list;
    const q = search.toLowerCase();
    return list.filter((s) => displaySessionTitle(s).toLowerCase().includes(q));
  }, [sessions, search]);

  const patchSettings = (patch: Partial<AppSettings>) =>
    setSettings((s) => ({ ...s, ...patch }));

  const handleNew = () => {
    // Guard: A new session can only be created if current session is not empty
    if (isCurrentEmpty) {
      setSidebarOpen(false);
      setError(null);
      return;
    }

    const prevMap = sessionsRef.current;
    // Check if an empty session already exists
    const existingEmpty = Object.values(prevMap).find(
      (s) => !s.messages || s.messages.length === 0
    );
    if (existingEmpty) {
      setCur(existingEmpty.id);
      try {
        const uidKey = user?.uid || "guest";
        localStorage.setItem(`krushi_cur_${uidKey}`, existingEmpty.id);
      } catch {}
      setSidebarOpen(false);
      setError(null);
      return;
    }

    // Prune any legacy empty sessions and add exactly ONE new session
    const cleanPrev: Record<string, Session> = {};
    for (const [id, sess] of Object.entries(prevMap)) {
      if (sess && Array.isArray(sess.messages) && sess.messages.length > 0) {
        cleanPrev[id] = sess;
      }
    }

    const s = createEmptySession();
    commit({ [s.id]: s, ...cleanPrev }, s.id);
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
    const prevMap = sessionsRef.current;
    commit(
      { ...prevMap, [id]: { ...prevMap[id]!, title: title.trim(), updatedAt: Date.now() } },
      id,
    );
  };

  const deleteSessionLocal = async (id: string) => {
    if (!confirm("Delete this chat?")) return;
    // F14: invalidate in-flight sends first so a late answer cannot resurrect
    // the deleted session; drop any queued cloud save for it.
    sendSeqRef.current += 1;
    cancelQueuedSave(id);
    await deleteSession(id);
    const prevMap = sessionsRef.current;
    const next: Record<string, Session> = { ...prevMap };
    delete next[id];
    const remainingWithMsgs = Object.values(next).filter((s) => s.messages && s.messages.length > 0);
    if (!remainingWithMsgs.length) {
      const s = createEmptySession();
      next[s.id] = s;
      setCur(s.id);
    } else if (cur === id) {
      remainingWithMsgs.sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
      setCur(remainingWithMsgs[0]!.id);
    }
    commit(next);
  };

  const duplicateSession = (id: string) => {
    const s = sessions[id];
    if (!s || !s.messages || s.messages.length === 0) return;
    const copy: Session = {
      id: newSessionId(),
      title: `${s.title || "Chat"} (copy)`,
      messages: [...s.messages],
      updatedAt: Date.now(),
    };
    commit({ [copy.id]: copy, ...sessionsRef.current }, copy.id);
    setCur(copy.id);
  };

  const clearAll = async () => {
    if (!confirm("Delete all chats on this account?")) return;
    // F14: invalidate everything in flight before wiping state.
    sendSeqRef.current += 1;
    cancelAllQueuedSaves();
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
    const imgCropHint = !forcedImage ? attachedImage?.cropHint || null : null;
    const imgScan = !forcedImage ? attachedImage?.scan || null : null;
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
      timestamp: Date.now(),
      status: "sent",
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

    // B3 fix: generation token - stale handlers after session switch/logout are dropped
    const seq = ++sendSeqRef.current;
    commit({ ...sessionsRef.current, [cur]: updatedSess }, cur);
    if (!forced) setInput("");
    setAttachedImage(null);
    setLoading(true);
    announce(
      settings.language === "en" ? "Thinking…" : settings.language === "hi" ? "सोच रहा है…" : "विचार करत आहे…",
    );
    setError(null);

    try {
      const lastResponse = [...prior].reverse().find(message => message.role === "assistant")?.data;
      const data = await postChat(q, prior, imgBase64, {
        sessionId: cur,
        ...(imgCropHint ? { cropId: imgCropHint } : {}),
        ...(imgScan ? { clientScan: imgScan } : {}),
        ...(lastResponse?.outcome === "INTERRUPTED" ? { resume: q } : {}),
      });
      if (seq !== sendSeqRef.current) return; // superseded - discard silently
      if (data.free_tier) setFreeTier(data.free_tier);
      const bot: ChatMessage = {
        role: "assistant",
        content: data.answer || data.answer_clean || "",
        data,
        id: data.id || `ast_${Date.now()}`,
        timestamp: Date.now(),
        status: "delivered",
      };
      const base = sessionsRef.current[cur] || updatedSess;
      const nextSess = {
        ...base,
        messages: [...(base.messages || []), bot],
        updatedAt: Date.now(),
      };
      commit({ ...sessionsRef.current, [cur]: nextSess }, cur);
      announce(
        settings.language === "en" ? "Answer ready" : settings.language === "hi" ? "उत्तर तैयार" : "उत्तर तयार",
      );
      if (settings.notifications && "Notification" in window && Notification.permission === "granted") {
        new Notification("Krushi Mitra", { body: "Answer ready" });
      }
    } catch (e: any) {
      const status = e?.status;
      const msg = String(e?.message || e);
      announce(msg || "Error");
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
        timestamp: Date.now(),
      } as any;

      if (seq !== sendSeqRef.current) return; // superseded - do not record stale error
      const base = sessionsRef.current[cur] || updatedSess;
      const next = {
        ...sessionsRef.current,
        [cur]: { ...base, messages: [...(base.messages || []), errorMsg], updatedAt: Date.now() },
      };
      commit(next, cur);
    } finally {
      if (seq === sendSeqRef.current) setLoading(false);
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
    // F14: invalidate in-flight sends and drop the account mirror FIRST, so a
    // late answer for the old account can neither commit nor resurrect state.
    sendSeqRef.current += 1;
    cancelAllQueuedSaves();
    if (isLocalReviewMode() || localGuest) {
      setUser(null);
      setLocalGuest(false);
      const s = createEmptySession();
      sessionsRef.current = { [s.id]: s };
      setSessions({ [s.id]: s });
      setCur(s.id);
      setShowLoginGate(true);
      return;
    }
    await logoutGoogle();
    setUser(null);
    const s = createEmptySession();
    sessionsRef.current = { [s.id]: s };
    setSessions({ [s.id]: s });
    setCur(s.id);
    setShowLoginGate(true);
  };

  // Full-screen login (ChatGPT style) when not authenticated and not local review
  if (showLoginGate && !isLocalReviewMode() && !localGuest && !user) {
    return (
      <LoginPage
        onGoogle={() => void handleLogin()}
        onLanguageChange={(lang) => patchSettings({ language: lang })}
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
        language={settings.language}
      />
    );
  }

  return (
    <div
      className={cn(
        "app-ultra flex h-dvh w-screen overflow-hidden text-slate-100",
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
        canNew={!isCurrentEmpty}
        search={search}
        onSearch={setSearch}
        user={user}
        language={settings.language}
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
        onAdminObservability={() => setAdminObservabilityOpen(true)}
      />

      <main className="relative flex h-full min-w-0 flex-1 flex-col overflow-hidden">
        {/* Sticky glass header — KrushiVerse wordmark + mesh gradient + command palette hint */}
        <header className="sticky top-0 z-30 flex h-[58px] shrink-0 items-center justify-between border-b border-[var(--theme-line)] bg-[var(--kv-veil)] px-3 pt-[env(safe-area-inset-top)] backdrop-blur-[28px] backdrop-saturate-[160%] sm:h-[66px] sm:px-5">
          {/* subtle mesh glow & animated gradient hairlines behind header */}
          <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
            <div className="kv-hairline-shimmer absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r from-[#0B6B45]/75 via-[#059669]/85 via-[#0D9488]/80 to-[#D97706]/60" />
            <div className="absolute -top-10 left-[18%] h-28 w-[420px] rounded-full bg-[radial-gradient(ellipse_at_center,var(--theme-mesh-1),transparent_68%)] blur-[20px]" />
            <div className="absolute -top-8 right-[12%] h-20 w-64 rounded-full bg-[radial-gradient(ellipse_at_center,var(--theme-mesh-2),transparent_70%)] blur-[16px]" />
            <div className="kv-hairline-shimmer absolute inset-x-0 bottom-0 h-[1.5px] bg-gradient-to-r from-transparent via-[#0B6B45]/45 via-[#0D9488]/45 to-transparent" />
          </div>
          <div className="flex min-w-0 items-center gap-2 sm:gap-3.5">
            <button
              type="button"
              className="rounded-2xl p-2.5 text-[var(--kv-ink-soft)] transition hover:bg-[var(--kv-chip-bg)] hover:text-[var(--kv-ink)] md:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
              </svg>
            </button>
            <button
              type="button"
              className="hidden rounded-xl p-2 text-[var(--kv-ink-dim)] transition hover:bg-[var(--kv-chip-bg)] hover:text-[var(--kv-ink)] md:inline-flex"
              onClick={() => setSidebarCollapsed((c) => !c)}
              title="Toggle sidebar"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden>
                <path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
              </svg>
            </button>
            {/* KrushiVerse wordmark */}
            <button type="button" onClick={handleNew} className="group flex min-w-0 items-center gap-2.5 text-left" title="नवीन संवाद — Studio Overview">
              <span className="relative hidden h-9 w-9 shrink-0 items-center justify-center rounded-2xl border border-[#0B6B45]/25 bg-gradient-to-br from-[#0B6B45]/12 via-[#10B981]/10 to-[#D97706]/12 shadow-[0_2px_10px_-3px_rgba(11,107,69,0.24)] transition-all duration-300 group-hover:scale-[1.06] group-hover:border-[#059669]/45 group-hover:shadow-[0_6px_16px_-4px_rgba(11,107,69,0.32)] sm:inline-flex">
                <span className="text-[18px]">🌿</span>
              </span>
              <span className="min-w-0 pl-0.5">
                <span className="flex items-center gap-1.5">
                  <span className="wordmark-premium truncate font-display text-[15px] font-extrabold tracking-tight sm:text-[16.5px]">{showOverview ? "KrushiVerse" : displaySessionTitle(current) || "Chat"}</span>
                  {showOverview && <span className="hidden items-center rounded-full border border-[#0B6B45]/30 bg-gradient-to-r from-[#0B6B45] via-[#059669] to-[#0D9488] px-2 py-0.5 font-mono text-[9px] font-bold uppercase tracking-widest text-white shadow-[0_2px_8px_-2px_rgba(11,107,69,0.38)] sm:inline-flex">Studio 2026</span>}
                </span>
                {showOverview ? (
                  <span className="hidden items-center gap-1.5 text-[11px] leading-none sm:flex">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 status-ripple" />
                    <span className="font-mono text-[var(--kv-ink-soft)]">aikrushimitra.in</span>
                    <span className="text-[var(--kv-ink-dim)]">·</span>
                    <span className="text-[var(--kv-ink-dim)]">18.12M Edge SLM</span>
                  </span>
                ) : (
                  <span className="hidden text-[10.5px] font-medium text-[var(--kv-ink-soft)] sm:block">AI Krushi Mitra — {displaySessionTitle(current) ? "Active session" : "New chat"}</span>
                )}
              </span>
            </button>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            {Boolean(user?.email && user.email.toLowerCase().includes("haranedipak")) && (
              <button
                type="button"
                onClick={() => setAdminObservabilityOpen(true)}
                className="flex items-center gap-1.5 rounded-xl border border-emerald-600/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-extrabold text-emerald-700 transition hover:border-emerald-600/50 hover:bg-emerald-500/20"
                title="Admin Observability & QA Suite"
              >
                <span className="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500/20 text-[11px]">🛡️</span>
                <span className="hidden sm:inline">Admin Observability & QA</span>
                <span className="sm:hidden">Admin QA</span>
                <span className="rounded bg-emerald-600 px-1.5 py-0.5 font-mono text-[9px] text-white">LIVE</span>
              </button>
            )}
            {/* Desktop Language Segment Switcher */}
            <div className="hidden sm:flex items-center rounded-full border border-[var(--kv-panel-border)] bg-[var(--kv-menu-bg)] p-0.5 shadow-sm backdrop-blur-xl">
              {(["mr", "hi", "en"] as const).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => patchSettings({ language: lang })}
                  className={cn(
                    "rounded-full px-2.5 py-0.5 text-[11px] font-bold transition-all",
                    settings.language === lang
                      ? "bg-gradient-to-r from-[#0B6B45] via-[#059669] to-[#0D9488] text-white shadow-[0_2px_8px_-2px_rgba(11,107,69,0.38)]"
                      : "text-[var(--kv-ink-soft)] hover:text-[var(--kv-ink)]"
                  )}
                >
                  {lang === "mr" ? "मराठी" : lang === "hi" ? "हिंदी" : "EN"}
                </button>
              ))}
            </div>

            {/* Mobile Language Icon Box Dropdown */}
            <div className="relative sm:hidden" ref={mobileLangRef}>
              <button
                type="button"
                onClick={() => setMobileLangOpen((v) => !v)}
                className={cn(
                  "flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[12px] font-bold backdrop-blur-xl transition-all shadow-sm",
                  mobileLangOpen
                    ? "border-[var(--theme-primary)] bg-[var(--theme-primary)]/10 text-[var(--theme-primary)]"
                    : "border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] text-[var(--kv-ink-soft)] hover:border-[var(--theme-primary)]/40"
                )}
                aria-label="Change language"
              >
                <span>🌐</span>
                <span>{settings.language === "hi" ? "हिं" : settings.language === "en" ? "EN" : "म"}</span>
                <span className="text-[10px] text-[var(--kv-ink-dim)]">▾</span>
              </button>

              {mobileLangOpen && (
                <div className="absolute right-0 top-11 z-50 w-44 rounded-2xl border border-[var(--kv-menu-border)] bg-[var(--kv-menu-bg)] p-1.5 shadow-[0_16px_40px_rgba(15,23,20,0.16)] backdrop-blur-3xl animate-[fade-in_0.15s_ease]">
                  {[
                    { id: "mr" as const, label: "मराठी", sub: "Marathi" },
                    { id: "hi" as const, label: "हिंदी", sub: "Hindi" },
                    { id: "en" as const, label: "English", sub: "English" },
                  ].map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        patchSettings({ language: item.id });
                        setMobileLangOpen(false);
                      }}
                      className={cn(
                        "w-full flex items-center justify-between rounded-xl px-3 py-2 text-left text-[13px] font-bold transition",
                        settings.language === item.id
                          ? "bg-gradient-to-r from-[#0B6B45] via-[#059669] to-[#0D9488] text-white shadow-[0_2px_8px_-2px_rgba(11,107,69,0.35)]"
                          : "text-[var(--kv-ink-soft)] hover:bg-[var(--kv-chip-bg)] hover:text-[var(--kv-ink)]"
                      )}
                    >
                      <div>
                        <div>{item.label}</div>
                        <div className={cn("text-[10px] font-normal", settings.language === item.id ? "opacity-80" : "text-[var(--kv-ink-dim)]")}>
                          {item.sub}
                        </div>
                      </div>
                      {settings.language === item.id && <span className="font-bold">✓</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>


            {/* Command palette trigger — interactive ⌘K */}
            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              className="hidden items-center gap-1.5 rounded-xl border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] px-2.5 py-1.5 backdrop-blur-xl transition hover:border-[var(--theme-primary)]/40 sm:inline-flex"
              title="Press ⌘K / Ctrl+K for quick actions"
            >
              <span className="kbd-premium hidden lg:inline-flex">⌘ K</span>
              <span className="hidden text-[11px] font-medium text-[var(--kv-ink-soft)] lg:inline">Quick</span>
            </button>
            {freeTier && !freeTier.unlimited && (
              <span className="kv-chip--amber hidden items-center gap-1 rounded-full border px-2.5 py-1 font-mono text-[10px] font-bold backdrop-blur-xl sm:inline-flex">
                <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
                {freeTier.remaining ?? "?"} left
              </span>
            )}
            <button
              type="button"
              onClick={() => {
                setSettingsTab("general");
                setSettingsOpen(true);
              }}
              className="rounded-2xl border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] p-2 text-[var(--kv-ink-soft)] backdrop-blur-xl transition hover:border-[var(--theme-primary)]/40 hover:text-[var(--kv-ink)]"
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
            <div className="flex items-start justify-between gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-[var(--kv-ink)]">
              <span className="min-w-0 break-words leading-relaxed">{error}</span>
              <button
                type="button"
                aria-label="Dismiss error"
                className="shrink-0 rounded-lg p-2 -m-1 text-[var(--kv-ink-soft)] hover:bg-amber-500/20"
                onClick={() => setError(null)}
              >
                ✕
              </button>
            </div>
          </div>
        )}

        {!online && (
          <div className="mx-auto w-full max-w-[720px] px-3 pt-2.5 sm:px-5" role="status">
            <div className="flex items-center gap-2.5 rounded-2xl border border-[var(--theme-line)] bg-[var(--kv-panel-bg)] px-3.5 py-2.5 text-xs text-[var(--kv-ink-soft)]">
              <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-zinc-400" />
              <span className="min-w-0 break-words leading-relaxed">
                {settings.language === "en"
                  ? "You are offline — your draft is saved. Answers need a connection."
                  : settings.language === "hi"
                  ? "आप ऑफ़लाइन हैं — आपका ड्राफ़्ट सुरक्षित है। उत्तरों के लिए कनेक्शन चाहिए।"
                  : "तुम्ही ऑफलाइन आहात — मसुदा जतन झाला आहे. उत्तरांसाठी नेटवर्क लागेल."}
              </span>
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
              // F15: forward the retry image — dropping it made photo retries
              // resend text-only and lose the diagnosis context.
              onSend={(q, img) => void send(q, img ?? undefined)}
              showFollowUps={settings.showFollowUps}
              showReasoning={settings.showReasoning}
              compact={settings.density === "compact"}
              language={settings.language}
              cropPestAnimation={settings.cropPestAnimation ?? true}
              sessionId={cur}
            />
          )}
        </div>

        {(() => {
          const curMsgs = current?.messages || [];
          const lastMsg = curMsgs[curMsgs.length - 1];
          const isInterrupted =
            lastMsg?.role === "assistant" &&
            (lastMsg.data?.outcome === "INTERRUPTED" ||
              lastMsg.data?.status === "needs_context" ||
              Boolean((lastMsg.data as any)?.interrupt) ||
              Boolean((lastMsg.data as any)?.clarification_prompt));
          const clarificationPlaceholder = isInterrupted
            ? settings.language === "hi"
              ? "अपना जिला या फसल लिखें (उदा. सोलापुर)…"
              : settings.language === "en"
              ? "Type your district or crop (e.g. Solapur)…"
              : "आपला जिल्हा किंवा पीक लिहा (उदा. सोलापूर)…"
            : undefined;

          return (
            <Composer
              value={input}
              onChange={setInput}
              onSend={() => void send()}
              attachedImage={attachedImage}
              onAttachImage={setAttachedImage}
              loading={loading}
              enterToSend={settings.enterToSend}
              language={settings.language}
              placeholder={clarificationPlaceholder}
            />
          );
        })()}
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
        onAdminObservability={() => setAdminObservabilityOpen(true)}
      />

      <AdminObservabilityModal
        open={adminObservabilityOpen}
        onClose={() => setAdminObservabilityOpen(false)}
        user={user}
      />

      <CommandPalette
        open={cmdOpen}
        onClose={() => setCmdOpen(false)}
        language={settings.language}
        theme={settings.theme}
        canNew={!isCurrentEmpty}
        onNewChat={handleNew}
        onOpenSettings={() => {
          setSettingsTab("general");
          setSettingsOpen(true);
        }}
        onToggleSidebar={() => setSidebarCollapsed((c) => !c)}
        onExportChats={exportChats}
        onChangeLanguage={(lang) => patchSettings({ language: lang })}
        onChangeTheme={(theme) => patchSettings({ theme })}
        onPrompt={(q) => void send(q)}
      />

      {/* D1: screen-reader live region - loading/answer/error are now announced */}
      <div aria-live="polite" role="status" className="sr-only">
        {liveMsg}
      </div>
    </div>
  );
}
