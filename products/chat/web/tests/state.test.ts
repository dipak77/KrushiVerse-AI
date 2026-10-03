import { describe, it, expect } from "vitest";
import { sanitizeSessions, mergeSessionMaps, titleFromMessages, loadLocalSessions, saveLocalSessions, sessionsFromCloud, cancelQueuedSave, cancelAllQueuedSaves } from "../src/lib/api";
import { renderSafeInline as formatMessage } from "../src/lib/format";

// Node env has no localStorage — provide an in-memory shim BEFORE any call
const __store = new Map<string, string>();
(globalThis as any).localStorage = {
  getItem: (k: string) => __store.get(k) ?? null,
  setItem: (k: string, v: string) => void __store.set(k, String(v)),
  removeItem: (k: string) => void __store.delete(k),
};

describe("B1 normalizeMessages (via sanitizeSessions round-trip)", () => {
  it("preserves role:'error' instead of coercing to user", () => {
    saveLocalSessions(
      { s1: { id: "s1", title: "t", messages: [{ role: "error", content: "boom", failedQuery: "q", error: true, id: "e1" } as any] } },
      "u1",
    );
    const loaded = sanitizeSessions(loadLocalSessions("u1"));
    const m: any = Object.values(loaded)[0]?.messages?.[0];
    expect(m.role).toBe("error");
    expect(m.error).toBe(true);
    expect(m.failedQuery).toBe("q");
  });

  it("restores imageUrl that used to be stripped on reload", () => {
    const uri = "data:image/webp;base64,AAAA";
    saveLocalSessions(
      { s2: { id: "s2", title: "t", messages: [{ role: "user", content: "leaf", imageUrl: uri, id: "m1" }] } },
      "u2",
    );
    const loaded = sanitizeSessions(loadLocalSessions("u2"));
    expect((Object.values(loaded)[0]?.messages?.[0] as any)?.imageUrl).toBe(uri);
  });

  it("F13: preserves stored timestamps instead of stamping Date.now()", () => {
    saveLocalSessions(
      { s3: { id: "s3", title: "t", messages: [{ role: "user", content: "hi", id: "m1", timestamp: 1700000000000 } as any] } },
      "u3",
    );
    const loaded = sanitizeSessions(loadLocalSessions("u3"));
    expect((Object.values(loaded)[0]?.messages?.[0] as any)?.timestamp).toBe(1700000000000);
  });

  it("W9: preserves retry photo data through a local reload", () => {
    saveLocalSessions(
      { s4: { id: "s4", title: "t", messages: [{ role: "error", content: "retry", failedQuery: "leaf", failedImage: "data:image/webp;base64,AAAA", timestamp: 1700000000000 } as any] } },
      "u4",
    );
    const loaded = sanitizeSessions(loadLocalSessions("u4"));
    const m: any = Object.values(loaded)[0]?.messages?.[0];
    expect(m.failedImage).toBe("data:image/webp;base64,AAAA");
    expect(m.timestamp).toBe(1700000000000);
  });
});

describe("F13 sessionsFromCloud — versioned server shape", () => {
  it("reads schema sessions/v1 objects with title and real updatedAt", () => {
    const out = sessionsFromCloud({
      s1: { schema_version: "sessions/v1", id: "s1", title: "Kapus", revision: 3, messages: [{ role: "user", content: "hi", id: "m1", timestamp: 1700000000000 }], updatedAt: 1700000001000 },
    } as any);
    expect(out.s1.title).toBe("Kapus");
    expect(out.s1.updatedAt).toBe(1700000001000);
    expect((out.s1.messages[0] as any).timestamp).toBe(1700000000000);
  });
});

describe("F14 save-queue cancellation API", () => {
  it("cancel helpers are safe to call with an empty queue", () => {
    expect(() => cancelQueuedSave("nope")).not.toThrow();
    expect(() => cancelAllQueuedSaves()).not.toThrow();
  });
});

describe("mergeSessionMaps â€” no more blind last-writer-wins", () => {
  const local = {
    a: { id: "a", title: "A", updatedAt: 200, messages: new Array(5).fill({ role: "user", content: "x" }) },
  };
  it("keeps local when it has MORE messages (stale cloud must not erase photos)", () => {
    const cloud = { a: { id: "a", title: "A-cloud", updatedAt: 100, messages: [{ role: "assistant", content: "old" }] } };
    const merged = mergeSessionMaps(local as any, cloud as any);
    expect(merged.a.messages.length).toBe(5);
    expect(merged.a.title).toBe("A");
  });

  it("takes cloud when strictly richer", () => {
    const cloud = { a: { id: "a", title: "A2", updatedAt: 300, messages: new Array(9).fill({ role: "user", content: "y" }) } };
    const merged = mergeSessionMaps(local as any, cloud as any);
    expect(merged.a.messages.length).toBe(9);
  });

  it("cloud wins ties only by newer updatedAt; union keeps local-only + cloud-only sessions", () => {
    const cloud = {
      a: { id: "a", title: "tie-newer", updatedAt: 500, messages: new Array(5).fill({ role: "user", content: "z" }) },
      c: { id: "c", title: "C", updatedAt: 1, messages: [] },
    };
    const merged = mergeSessionMaps(local as any, cloud as any);
    expect(merged.a.title).toBe("tie-newer");
    expect(merged.c).toBeDefined();
  });
});

describe("formatMessage markdown safety + iOS regex fix", () => {
  it("bold/italic/link render without lookbehind (Safari<=16.3 safe)", () => {
    const out = formatMessage("**Bold** and *ital* and [x](https://a.b)");
    expect(out).toContain("<strong");
    expect(out).toContain("<em");
    expect(out).toContain("https://a.b");
    expect(out).toContain("<a ");
  });

  it("italic works mid-string without eating the preceding char", () => {
    const out = formatMessage("x *y* z");
    expect(out).toMatch(/x <em[^>]*>y<\/em> z/);
  });

  it("escapes html before formatting", () => {
    const out = formatMessage("<img src=x onerror=1>");
    expect(out).not.toContain("<img");
  });
});

describe("titleFromMessages regression guards", () => {
  it("never returns 'undefined' titles", () => {
    expect(titleFromMessages([{ role: "user", content: undefined } as any])).not.toBe("undefined");
    expect(titleFromMessages([])).toBeTruthy();
  });
});

describe("Empty session handling guards", () => {
  it("saveLocalSessions excludes empty sessions with no messages", () => {
    saveLocalSessions(
      {
        empty1: { id: "empty1", title: "नवीन संवाद", messages: [] },
        active1: { id: "active1", title: "कापूस कीड", messages: [{ role: "user", content: "कापूस फवारणी", id: "m1" }] },
      },
      "u_test_empty",
    );
    const loaded = loadLocalSessions("u_test_empty");
    expect(loaded.empty1).toBeUndefined();
    expect(loaded.active1).toBeDefined();
    expect(loaded.active1.messages.length).toBe(1);
  });

  it("loadLocalSessions filters out empty sessions even if present in raw storage", () => {
    const rawStorage = {
      emptyLegacy: { id: "emptyLegacy", title: "नवीन संवाद", messages: [] },
      hasMessages: { id: "hasMessages", title: "हवामान", messages: [{ role: "user", content: "पाऊस कधी?", id: "m2" }] },
    };
    (globalThis as any).localStorage.setItem("krushi_sessions_u_legacy_raw", JSON.stringify(rawStorage));
    const loaded = loadLocalSessions("legacy_raw");
    expect(loaded.emptyLegacy).toBeUndefined();
    expect(loaded.hasMessages).toBeDefined();
    expect(loaded.hasMessages.messages.length).toBe(1);
  });
});

