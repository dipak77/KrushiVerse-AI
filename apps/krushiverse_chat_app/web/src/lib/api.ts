import type { ChatMessage, ChatResponse, Session } from "../types";
import { getAuthHeaders } from "./firebase";
import { apiUrl, isLocalReviewMode } from "./config";
import { loadSettings } from "./settings";
import { ensureUserLocation, getProfileCity } from "./location";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = apiUrl(path);
  const res = await fetch(url, init);
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    const err = new Error(`${res.status}: ${text.slice(0, 280)}`) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  // Some misconfigured hosts return HTML for /health
  const ct = res.headers.get("content-type") || "";
  if (!ct.includes("application/json")) {
    const text = await res.text();
    try {
      return JSON.parse(text) as T;
    } catch {
      throw new Error(`Non-JSON response from ${url} (${ct || "unknown type"})`);
    }
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<{ ok?: boolean; service?: string } | null> {
  try {
    return await request("/health");
  } catch {
    // Hosting may only expose /api/* — try gateway readiness under /api if needed
    try {
      return await request("/api/health");
    } catch {
      return null;
    }
  }
}

export { isLocalReviewMode };

export async function postChat(query: string, history: ChatMessage[]): Promise<ChatResponse> {
  const authHeaders = isLocalReviewMode()
    ? { Authorization: "Bearer local-review" }
    : await getAuthHeaders();
  if (!authHeaders.Authorization) {
    throw new Error("Missing Firebase ID token — please sign in with Google");
  }

  const settings = loadSettings();
  const recent = history
    .slice(-6)
    .map((m) => ({ role: m.role, content: (m.content || "").slice(0, 500) }))
    .filter((m) => m.content);

  const language =
    settings.language === "auto" ? "mr" : settings.language === "en" ? "en" : "mr";

  // Prefer GPS / profile city for weather (default Pune on server if none)
  const profileCity = getProfileCity();
  const looksWeather =
    /हवामान|पाऊस|weather|rain|forecast|तापमान|अंदाज|आठवड/i.test(query);
  const loc = looksWeather ? await ensureUserLocation(5000) : null;

  return request<ChatResponse>("/api/chat", {
    method: "POST",
    headers: {
      ...authHeaders,
      "Content-Type": "application/json",
      "X-Request-ID": `web-${Date.now().toString(36)}`,
    },
    body: JSON.stringify({
      query,
      history: recent,
      language,
      // Real model path preferences (gateway / farmer may honor)
      enable_web: settings.webSearchDefault,
      use_local_llm: settings.localLlmDefault,
      force_neural: settings.localLlmDefault,
      // Location for live Open-Meteo weather
      ...(loc ? { lat: loc.lat, lon: loc.lon } : {}),
      ...(profileCity ? { city: profileCity, profile_city: profileCity } : {}),
    }),
  });
}

export async function fetchSessions(): Promise<Record<string, ChatMessage[]>> {
  const headers = await getAuthHeaders();
  if (!headers.Authorization) return {};
  try {
    return await request("/api/sessions", { headers });
  } catch {
    return {};
  }
}

export async function saveSession(sessionId: string, messages: ChatMessage[]) {
  const headers = await getAuthHeaders();
  if (!headers.Authorization) return;
  try {
    await request("/api/sessions", {
      method: "POST",
      headers: { ...headers, "Content-Type": "application/json" },
      body: JSON.stringify({ sessionId, messages: messages.slice(-100) }),
    });
  } catch (e) {
    console.warn("session save skipped", e);
  }
}

export async function deleteSession(sessionId: string) {
  const headers = await getAuthHeaders();
  if (!headers.Authorization) return;
  try {
    await request(`/api/sessions/${encodeURIComponent(sessionId)}`, {
      method: "DELETE",
      headers,
    });
  } catch {
    /* ignore */
  }
}

const DEFAULT_SESSION_TITLE = "नवीन संवाद";

/** First user message text for titles (never string "undefined"). */
export function titleFromMessages(messages: ChatMessage[] | undefined | null, max = 36): string {
  const list = Array.isArray(messages) ? messages : [];
  const userMsg = list.find((m) => m?.role === "user" && String(m?.content || "").trim());
  const raw = String(userMsg?.content || "").trim().replace(/\s+/g, " ");
  if (!raw) return DEFAULT_SESSION_TITLE;
  if (raw === "undefined" || raw === "null") return DEFAULT_SESSION_TITLE;
  return raw.length > max ? raw.slice(0, max) + "…" : raw;
}

function normalizeMessages(raw: unknown): ChatMessage[] {
  if (!Array.isArray(raw)) return [];
  return raw
    .filter((m) => m && typeof m === "object")
    .map((m: any) => ({
      role: m.role === "assistant" ? ("assistant" as const) : ("user" as const),
      content: String(m.content ?? m.text ?? "").trim(),
      ...(m.data ? { data: m.data } : {}),
    }))
    .filter((m) => m.content && m.content !== "undefined" && m.content !== "null");
}

/**
 * Repair broken titles/ids from older clients.
 * Keeps empty "new chat" shells so the user can still start a conversation.
 * Drops only clearly invalid entries (missing id, title literally "undefined" with no msgs).
 */
export function sanitizeSessions(
  input: Record<string, Session | null | undefined> | null | undefined
): Record<string, Session> {
  const out: Record<string, Session> = {};
  if (!input || typeof input !== "object") return out;

  for (const [rawId, sess] of Object.entries(input)) {
    if (!sess || typeof sess !== "object") continue;
    const id = String(rawId || sess.id || "").trim();
    if (!id || id === "undefined" || id === "null") continue;

    const messages = normalizeMessages(sess.messages);
    let title = String(sess.title ?? "").trim();

    // Old bug: `undefined + ""` produced the string "undefined"
    if (!title || title === "undefined" || title === "null") {
      title = titleFromMessages(messages);
    } else if (messages.length > 0 && (title === "New chat" || title === DEFAULT_SESSION_TITLE)) {
      // Upgrade default title once we have a first user message
      title = titleFromMessages(messages);
    }

    // Drop empty stubs that only exist as corrupted "undefined" rows
    if (messages.length === 0 && (title === "undefined" || title === "null")) {
      continue;
    }

    out[id] = {
      id,
      title: title || DEFAULT_SESSION_TITLE,
      messages,
      updatedAt: typeof sess.updatedAt === "number" ? sess.updatedAt : Date.now(),
    };
  }
  return out;
}

export function sessionsFromCloud(data: Record<string, unknown>): Record<string, Session> {
  const out: Record<string, Session> = {};
  Object.entries(data || {}).forEach(([id, msgs]) => {
    // Cloud may be { messages: [] } or plain array
    let messages: ChatMessage[] = [];
    let updatedAt = Date.now();
    if (Array.isArray(msgs)) {
      messages = normalizeMessages(msgs);
    } else if (msgs && typeof msgs === "object") {
      const o = msgs as { messages?: unknown; updatedAt?: number; title?: string };
      messages = normalizeMessages(o.messages);
      if (typeof o.updatedAt === "number") updatedAt = o.updatedAt;
    }
    // Skip empty sessions from cloud (they create "undefined" rows)
    if (!messages.length) return;

    const title = titleFromMessages(messages);
    out[id] = {
      id: String(id),
      title,
      messages,
      updatedAt,
    };
  });
  return sanitizeSessions(out);
}

export function loadLocalSessions(): Record<string, Session> {
  try {
    const raw = localStorage.getItem("krushi_sessions_v3");
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return sanitizeSessions(parsed);
  } catch {
    return {};
  }
}

export function saveLocalSessions(sessions: Record<string, Session>) {
  try {
    const clean = sanitizeSessions(sessions);
    localStorage.setItem("krushi_sessions_v3", JSON.stringify(clean));
  } catch {
    /* quota */
  }
}

export function displaySessionTitle(s: Session | null | undefined): string {
  if (!s) return DEFAULT_SESSION_TITLE;
  const t = String(s.title || "").trim();
  if (!t || t === "undefined" || t === "null") {
    return titleFromMessages(s.messages);
  }
  return t;
}
