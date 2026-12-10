
import type { ChatMessage, ChatResponse, Session, VisionFeaturesTelemetry } from "../types";
import { getAuthHeaders, getAppCheckToken } from "./firebase";
import { apiUrl, isLocalReviewMode, getApiBase } from "./config";
import { loadSettings } from "./settings";
import { resolveResponseLanguage } from "./responseLanguage";
import { ensureUserLocation, getProfileCity } from "./location";
import { performClientVisionAnalysisAsync } from "./client_vision";

// === Hyper Premium Constants ===
const MAX_CONTENT_LEN = 4000;
const MAX_HISTORY_TURNS = 6;
const MAX_TITLE_LEN = 42;
// The gateway allows the cold neural path up to 55s; the browser must wait
// slightly longer so the gateway can return its controlled fallback/error.
const REQUEST_TIMEOUT_MS = 65000;
const HEALTH_TIMEOUT_MS = 5000;
const SESSIONS_TIMEOUT_MS = 8000;

function safeText(s: any, cap = MAX_CONTENT_LEN): string {
  if (!s) return "";
  return String(s).slice(0, cap).trim();
}

function newId() {
  return typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2,9);
}

function makeError(message: string, status?: number): Error & { status?: number } {
  const err = new Error(message) as Error & { status?: number };
  if (status !== undefined) err.status = status;
  return err;
}

async function request<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const url = apiUrl(path);
  const timeout = init?.timeoutMs ?? REQUEST_TIMEOUT_MS;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  // --- Ensure X-Firebase-AppCheck propagation ---
  let appCheckHeaders: Record<string, string> = {};
  try {
    const token = await getAppCheckToken();
    if (token) appCheckHeaders["X-Firebase-AppCheck"] = token;
  } catch {}
  // Normalize headers and inject AppCheck if not already present
  let mergedHeaders: Record<string, string> = {};
  if (init?.headers) {
    if (init.headers instanceof Headers) {
      init.headers.forEach((v, k) => { mergedHeaders[k] = v; });
    } else if (Array.isArray(init.headers)) {
      for (const [k, v] of init.headers as Array<[string, string]>) mergedHeaders[k] = v;
    } else {
      mergedHeaders = { ...(init.headers as Record<string, string>) };
    }
  }
  if (appCheckHeaders["X-Firebase-AppCheck"] && !mergedHeaders["X-Firebase-AppCheck"] && !mergedHeaders["x-firebase-appcheck"]) {
    mergedHeaders["X-Firebase-AppCheck"] = appCheckHeaders["X-Firebase-AppCheck"];
  }
  const fetchInit: RequestInit = {
    ...init,
    headers: Object.keys(mergedHeaders).length ? mergedHeaders : init?.headers,
    signal: init?.signal || controller.signal,
  };
  try {
    const res = await fetch(url, fetchInit);
    clearTimeout(timer);
    if (!res.ok) {
      const text = await res.text().catch(() => res.statusText);
      let parsedMsg = "";
      try {
        const json = JSON.parse(text);
        parsedMsg = json.error || json.message || "";
      } catch {
        // raw text
      }
      // Hyper premium error mapping with preserved status
      if (res.status === 401) throw makeError("Unauthorized (401) - Google लॉगिन पुन्हा करा", 401);
      if (res.status === 429) throw makeError(parsedMsg || "Too many requests (429) - थोडा वेळ थांबा", 429);
      if (res.status >= 500) throw makeError(parsedMsg || `Server busy (${res.status}) - पुन्हा प्रयत्न करा`, res.status);
      throw makeError(parsedMsg || `${res.status}: ${text.slice(0, 320)}`, res.status);
    }
    const ct = res.headers.get("content-type") || "";
    if (!ct.includes("application/json")) {
      const text = await res.text();
      try { return JSON.parse(text) as T; } catch { throw new Error(`Non-JSON response from ${url}`); }
    }
    return res.json() as Promise<T>;
  } catch (e: any) {
    clearTimeout(timer);
    if (e?.name === "AbortError") throw makeError(`Request timeout (${timeout}ms) - नेटवर्क तपासा`, 408);
    throw e;
  }
}

export async function fetchHealth(): Promise<{ ok?: boolean; service?: string } | null> {
  try { return await request("/health", { timeoutMs: HEALTH_TIMEOUT_MS }); }
  catch {
    try { return await request("/api/health", { timeoutMs: HEALTH_TIMEOUT_MS }); }
    catch { return null; }
  }
}

export { isLocalReviewMode };

export async function postChat(
  query: string,
  history: ChatMessage[],
  imageBase64?: string | null,
  conversation?: { sessionId: string; resume?: string; cropId?: string; clientScan?: VisionFeaturesTelemetry }
): Promise<ChatResponse> {
  const settings = loadSettings();
  let q = safeText(query, 2000);
  if (!q && !imageBase64) throw new Error("Empty query");
  if (!q && imageBase64) {
    q = settings.language === "hi" ? "फसल की तस्वीर का विश्लेषण करें" : settings.language === "mr" ? "पिकाच्या फोटोचे विश्लेषण करा" : "Analyze the crop photo";
  }
  if (q.length > 2000) throw new Error("प्रश्न खूप लांब (max 2000 chars)");

  const authHeaders = isLocalReviewMode() ? { Authorization: "Bearer local-review" } : await getAuthHeaders();
  if (!authHeaders.Authorization) throw new Error("Missing Firebase ID token — please sign in");

  const recent = history.slice(-MAX_HISTORY_TURNS).map(m => ({
    role: m.role,
    content: safeText(m.content, 500),
    ...(m.imageUrl ? { imageUrl: m.imageUrl } : {})
  })).filter(m => m.content);

  const previousAnswer = [...history].reverse().find(message => message.role === "assistant")?.data;
  const language = resolveResponseLanguage(q, settings.language, previousAnswer?.language, Boolean(conversation?.resume));
  const profileCity = getProfileCity();
  const looksWeather = /हवामान|पाऊस|weather|rain|forecast|तापमान|आर्द्रता/i.test(q);
  const loc = looksWeather ? await ensureUserLocation(5000) : await ensureUserLocation(1500).catch(() => null);

  try {
    const res = await request<ChatResponse>("/api/chat", {
      method: "POST",
      timeoutMs: REQUEST_TIMEOUT_MS,
      headers: {
        ...authHeaders,
        "Content-Type": "application/json",
        "X-Request-ID": `web-${Date.now().toString(36)}-${newId().slice(0,6)}`,
        "X-Client-Lang": language,
        "X-Client-Version": "hyper-premium-ultra",
      },
      body: JSON.stringify({
        query: q,
        history: recent,
        session_id: conversation?.sessionId,
        resume: conversation?.resume,
        language,
        enable_web: settings.webSearchDefault,
        use_local_llm: settings.localLlmDefault,
        force_neural: settings.localLlmDefault,
        has_photo: Boolean(imageBase64),
        image_base64: imageBase64 || undefined,
        ...(conversation?.cropId ? { crop_id: conversation.cropId } : {}),
        ...(loc ? { lat: loc.lat, lon: loc.lon, accuracy: loc.accuracy } : {}),
        ...(profileCity ? { city: profileCity, profile_city: profileCity } : {}),
      }),
    });

    // If photo was uploaded but server returned a generic greeting/identity, use offline fallback (low-confidence illustration, not field_photo)
    // Server is now prod-ready and will return a vision diagnosis for valid images, so this path is rare (server down).
    if (imageBase64) {
      const isGenericGreeting = res?.kind === "greeting" || res?.kind === "identity" ||
        (res?.answer && (
          res.answer.includes("Welcome to AI Krushi Mitra") ||
          res.answer.includes("AI Krushi Mitra मध्ये आपले स्वागत आहे") ||
          res.answer.includes("AI Krushi Mitra में आपका स्वागत है") ||
          res.answer.includes("कृपया प्रश्न स्पष्ट लिहा")
        ));
      if (isGenericGreeting) {
        return await performClientVisionAnalysisAsync(imageBase64, q, language, conversation?.clientScan);
      }
    }

    return res;
  } catch (err: any) {
    // F15: distinct error states — validation (400), auth (401/403) and rate
    // limits (429) must surface as what they are. Only network/server/timeout
    // failures with an image fall back to offline analysis, and the fallback
    // result is explicitly marked so it can never display as server analysis.
    if (err?.status === 400 || err?.status === 401 || err?.status === 403 || err?.status === 429) throw err;
    if (imageBase64) {
      const fb = await performClientVisionAnalysisAsync(imageBase64, q, language, conversation?.clientScan);
      return { ...fb, offline_fallback: true } as ChatResponse;
    }
    throw err;
  }
}

export async function fetchSessions(): Promise<Record<string, ChatMessage[]> | null> {
  const headers = await getAuthHeaders();
  if (!headers.Authorization) return null;
  try { return await request("/api/sessions", { headers, timeoutMs: SESSIONS_TIMEOUT_MS }); }
  catch { return null; }
}

// Debounced cloud save queue - prevents overwrite race
let saveQueue = new Map<string, NodeJS.Timeout>();

/** F14: drop a pending debounced save (called on session delete). */
export function cancelQueuedSave(sessionId: string) {
  const t = saveQueue.get(sessionId);
  if (t) {
    clearTimeout(t);
    saveQueue.delete(sessionId);
  }
}

/** F14: drop all pending saves (called on logout / clear-all). */
export function cancelAllQueuedSaves() {
  for (const t of saveQueue.values()) clearTimeout(t);
  saveQueue.clear();
}
export async function saveSession(sessionId: string, messages: ChatMessage[], opts?: { title?: string; revision?: number }) {
  if (!messages || messages.length === 0) return;
  const headers = await getAuthHeaders();
  if (!headers.Authorization) return;
  if (saveQueue.has(sessionId)) clearTimeout(saveQueue.get(sessionId)!);
  const timer = setTimeout(async () => {
    try {
      await request("/api/sessions", {
        method: "POST",
        timeoutMs: SESSIONS_TIMEOUT_MS,
        headers: { ...headers, "Content-Type": "application/json" },
        // Persist retry/photo metadata so history survives reload; cap inline base64
        // for the cloud copy (Firestore 1MB doc limit) — full data URI stays local.
        body: JSON.stringify({ sessionId, messages: messages.slice(-60).map(m => ({
          role: m.role,
          content: safeText(m.content),
          data: m.data,
          id: (m as any).id || newId(),
          ...(Number.isFinite(Number((m as any).timestamp)) ? { timestamp: Math.floor(Number((m as any).timestamp)) } : {}),
          ...(typeof (m as any).error === "boolean" ? { error: (m as any).error } : {}),
          ...((m as any).failedQuery ? { failedQuery: safeText((m as any).failedQuery) } : {}),
          ...((m as any).failedImage && String((m as any).failedImage).length <= 400_000 ? { failedImage: String((m as any).failedImage) } : {}),
          ...(m.imageUrl && m.imageUrl.length <= 400_000 ? { imageUrl: m.imageUrl } : {}),
        })), ...(opts?.title ? { title: opts.title.slice(0, 120) } : {}), ...(opts?.revision ? { revision: opts.revision } : {}) }),
      });
    } catch (e) { console.warn("session save skipped", e); }
    // Do not delete a newer timer that replaced this one while the request
    // was in flight; that would let stale saves bypass cancellation/debounce.
    if (saveQueue.get(sessionId) === timer) saveQueue.delete(sessionId);
  }, 400) as any;
  saveQueue.set(sessionId, timer);
}

export async function deleteSession(sessionId: string) {
  const headers = await getAuthHeaders();
  if (!headers.Authorization) return;
  try { await request(`/api/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE", headers, timeoutMs: SESSIONS_TIMEOUT_MS }); }
  catch {}
}

const DEFAULT_SESSION_TITLE = "नवीन संवाद";

export async function postFeedback(input: {
  sessionId: string;
  messageId: string;
  verdict: "up" | "down";
  language?: string;
  traceId?: string;
}): Promise<boolean> {
  try {
    await request<{ status?: string }>("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
      timeoutMs: 8000,
    });
    return true;
  } catch {
    return false;
  }
}

export function titleFromMessages(messages: ChatMessage[] | undefined | null, max = 36): string {
  const list = Array.isArray(messages) ? messages : [];
  const userMsg = list.find(m => m?.role === "user" && String(m?.content || "").trim());
  const raw = String(userMsg?.content || "").trim().replace(/\s+/g, " ");
  if (!raw || raw === "undefined" || raw === "null") return DEFAULT_SESSION_TITLE;
  return raw.length > max ? raw.slice(0, max) + "…" : raw;
}

function normalizeMessages(raw: unknown): ChatMessage[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter(m => m && typeof m === "object").map((m: any) => ({
    // Preserve role "error" — coercing it to "user" made past failures render as farmer's words
    role: m.role === "assistant" || m.role === "error" ? m.role : "user",
    content: safeText(m.content ?? m.text ?? ""),
    ...(m.data ? { data: m.data } : {}),
    ...(typeof m.error === "boolean" ? { error: m.error } : {}),
    ...(m.failedQuery ? { failedQuery: safeText(m.failedQuery) } : {}),
    ...(m.failedImage ? { failedImage: String(m.failedImage) } : {}),
    // Restore image previews + retry payload that were previously stripped on every reload
    ...(m.imageUrl ? { imageUrl: String(m.imageUrl) } : {}),
    ...(m.imageBase64 ? { imageBase64: String(m.imageBase64) } : {}),
    // F13: keep the stored timestamp — every cloud read previously received
    // an artificial Date.now(), destroying real ordering across devices.
    ...(Number.isFinite(Number(m.timestamp)) && Number(m.timestamp) > 0 ? { timestamp: Math.floor(Number(m.timestamp)) } : {}),
    id: m.id || newId(),
  })).filter(m => m.content && m.content !== "undefined" && m.content !== "null");
}

/**
 * Merge local and cloud copies per session WITHOUT blind last-writer-wins:
 * keep whichever copy has more messages (cloud wins ties). Prevents stale cloud
 * snapshots from erasing newer local photos/messages after refresh.
 */
export function mergeSessionMaps(
  local: Record<string, Session>,
  cloud: Record<string, Session>,
): Record<string, Session> {
  const out: Record<string, Session> = { ...local };
  for (const [id, csess] of Object.entries(cloud)) {
    const lsess = out[id];
    if (!lsess) { out[id] = csess; continue; }
    const lLen = lsess.messages?.length || 0;
    const cLen = csess.messages?.length || 0;
    if (cLen > lLen) out[id] = csess;
    else if (cLen === lLen && (csess.updatedAt || 0) > (lsess.updatedAt || 0)) out[id] = csess;
  }
  return out;
}

export function sanitizeSessions(input: Record<string, Session | null | undefined> | null | undefined): Record<string, Session> {
  const out: Record<string, Session> = {};
  if (!input || typeof input !== "object") return out;
  for (const [rawId, sess] of Object.entries(input)) {
    if (!sess || typeof sess !== "object") continue;
    const id = String(rawId || (sess as any).id || "").trim();
    if (!id || id === "undefined" || id === "null") continue;
    const messages = normalizeMessages((sess as any).messages);
    let title = safeText((sess as any).title || "", MAX_TITLE_LEN);
    if (!title || title === "undefined" || title === "null") title = titleFromMessages(messages);
    else if (messages.length > 0 && (title === "New chat" || title === DEFAULT_SESSION_TITLE)) title = titleFromMessages(messages);
    if (messages.length === 0 && (title === "undefined" || title === "null")) continue;
    out[id] = { id, title: title || DEFAULT_SESSION_TITLE, messages, updatedAt: typeof (sess as any).updatedAt === "number" ? (sess as any).updatedAt : Date.now() };
  }
  return out;
}

export function sessionsFromCloud(data: Record<string, unknown>): Record<string, Session> {
  const out: Record<string, Session> = {};
  Object.entries(data || {}).forEach(([id, msgs]) => {
    let messages: ChatMessage[] = [];
    let updatedAt = Date.now();
    // F13: preserve the server-stored title instead of recomputing it.
    let serverTitle = "";
    if (Array.isArray(msgs)) messages = normalizeMessages(msgs);
    else if (msgs && typeof msgs === "object") {
      const o = msgs as any;
      messages = normalizeMessages(o.messages);
      if (typeof o.updatedAt === "number") updatedAt = o.updatedAt;
      if (typeof o.title === "string" && o.title.trim()) serverTitle = o.title.trim().slice(0, MAX_TITLE_LEN);
    }
    if (!messages.length) return;
    out[id] = { id: String(id), title: serverTitle || titleFromMessages(messages), messages, updatedAt };
  });
  return sanitizeSessions(out);
}

function getStorageKey(uid?: string | null): string {
  const cleanUid = String(uid || "").trim();
  return cleanUid ? `krushi_sessions_u_${cleanUid}` : "krushi_sessions_guest";
}

export function loadLocalSessions(uid?: string | null): Record<string, Session> {
  try {
    const key = getStorageKey(uid);
    const raw = localStorage.getItem(key);
    if (!raw) return {};
    const clean = sanitizeSessions(JSON.parse(raw));
    const valid: Record<string, Session> = {};
    for (const [id, sess] of Object.entries(clean)) {
      if (sess && Array.isArray(sess.messages) && sess.messages.length > 0) {
        valid[id] = sess;
      }
    }
    return valid;
  } catch { return {}; }
}

export function saveLocalSessions(sessions: Record<string, Session>, uid?: string | null) {
  try {
    const key = getStorageKey(uid);
    const clean = sanitizeSessions(sessions);
    const toSave: Record<string, Session> = {};
    for (const [id, sess] of Object.entries(clean)) {
      if (sess && Array.isArray(sess.messages) && sess.messages.length > 0) {
        toSave[id] = sess;
      }
    }
    localStorage.setItem(key, JSON.stringify(toSave));
  } catch (e: any) {
    // QuotaExceeded - prune oldest 30%
    if (e?.name === "QuotaExceededError" || e?.code === 22) {
      const key = getStorageKey(uid);
      const sorted = Object.values(sanitizeSessions(sessions))
        .filter((s) => s && Array.isArray(s.messages) && s.messages.length > 0)
        .sort((a,b)=>(a.updatedAt||0)-(b.updatedAt||0));
      const keep = Math.ceil(sorted.length * 0.7);
      const map: Record<string, Session> = {};
      sorted.slice(-keep).forEach(s => map[s.id]=s);
      try { localStorage.setItem(key, JSON.stringify(map)); } catch {}
    }
  }
}

export function clearLocalSessions(uid?: string | null) {
  try {
    localStorage.removeItem(getStorageKey(uid));
  } catch {}
}

export function displaySessionTitle(s: Session | null | undefined): string {
  if (!s) return DEFAULT_SESSION_TITLE;
  const t = safeText(s.title || "", MAX_TITLE_LEN);
  if (!t || t === "undefined" || t === "null") return titleFromMessages(s.messages);
  return t;
}

export function exportChats(sessions: Record<string, Session>) {
  const blob = new Blob([JSON.stringify(sessions, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `ai_krushi_mitra_${new Date().toISOString().slice(0,10)}.json`;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { document.body.removeChild(a); URL.revokeObjectURL(url); }, 1000);
}

export async function fetchAdminObservability(opts?: { signal?: AbortSignal }): Promise<any> {
  const authHeaders = await getAuthHeaders();
  return request<any>("/api/admin/observability", {
    method: "GET",
    headers: {
      ...authHeaders,
      "Content-Type": "application/json",
    },
    timeoutMs: 15000,
    ...(opts?.signal ? { signal: opts.signal } : {}),
  });
}
