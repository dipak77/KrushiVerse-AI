import type { ChatMessage, ChatResponse, Session } from "../types";
import { getAuthHeaders } from "./firebase";
import { apiUrl, isLocalReviewMode } from "./config";
import { loadSettings } from "./settings";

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

export function sessionsFromCloud(data: Record<string, ChatMessage[]>): Record<string, Session> {
  const out: Record<string, Session> = {};
  Object.entries(data || {}).forEach(([id, msgs]) => {
    const messages = Array.isArray(msgs) ? msgs : [];
    out[id] = {
      id,
      title:
        messages[0]?.content?.slice(0, 28) +
          ((messages[0]?.content?.length || 0) > 28 ? "…" : "") ||
        "नवीन संवाद",
      messages,
      updatedAt: Date.now(),
    };
  });
  return out;
}

export function loadLocalSessions(): Record<string, Session> {
  try {
    const raw = localStorage.getItem("krushi_sessions_v3");
    if (!raw) return {};
    return JSON.parse(raw);
  } catch {
    return {};
  }
}

export function saveLocalSessions(sessions: Record<string, Session>) {
  try {
    localStorage.setItem("krushi_sessions_v3", JSON.stringify(sessions));
  } catch {
    /* quota */
  }
}
