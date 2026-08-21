/**
 * Local review gateway — no Firebase / no GPU.
 * Serves enough of /health, /api/chat, /api/sessions for UI review.
 *
 *   node apps/krushiverse_chat_app/scripts/dev_local_gateway.mjs
 *   PORT=3000
 */
import http from "node:http";
import { URL } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { refineChatResponse } = require("../lib/response_schema.js");
const { skillChatPayload } = require("../lib/p4_anchors.js");

const PORT = parseInt(process.env.PORT || "3000", 10);
const sessions = new Map(); // uid -> { sessionId -> messages[] }

function json(res, status, body) {
  const data = JSON.stringify(body);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Firebase-AppCheck, X-Request-ID",
    "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
  });
  res.end(data);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      const raw = Buffer.concat(chunks).toString("utf8");
      if (!raw) return resolve({});
      try {
        resolve(JSON.parse(raw));
      } catch (e) {
        reject(e);
      }
    });
    req.on("error", reject);
  });
}

function uidFrom(req) {
  const auth = req.headers.authorization || "";
  if (auth.startsWith("Bearer ")) return "local-review-user";
  return "anon-local";
}

function classify(q) {
  const s = (q || "").toLowerCase();
  if (/hello|hi|namaste|नमस्कार/.test(s)) return "greeting";
  if (/weather|हवामान|पाऊस|rain/.test(s)) return "weather_weekly";
  if (/भाव|market|apmc|mandi|बाजार/.test(s)) return "market_price";
  if (/योजना|scheme|pm kisan|नमो/.test(s)) return "scheme";
  if (/who|founder|dipak|diptech/.test(s)) return "identity";
  return "agri_advisory";
}

function mockChat(query, opts = {}) {
  const skill = skillChatPayload(query, opts);
  if (skill) {
    return refineChatResponse(skill, {
      query,
      requestId: `local-${Date.now().toString(36)}`,
      language: /[\u0900-\u097F]/.test(query) ? "mr" : "en",
      intent: "agri_advisory",
    });
  }
  const intent = classify(query);
  const answers = {
    greeting: {
      title: "💬 नमस्कार",
      direct: "नमस्कार! मी AI Krushi Mitra आहे. पिक, रोग, हवामान किंवा योजना विचारा.",
      mode: "greeting_cache",
      neural: false,
    },
    weather_weekly: {
      title: "🌤 हवामान (demo)",
      direct: "पुणे — साप्ताहिक अंदाज (local mock): उष्ण, पावसाची शक्यता मध्यम. खरीद Open-Meteo live path prod मध्ये.",
      mode: "weather_cache",
      neural: false,
    },
    market_price: {
      title: "📈 बाजारभाव (demo)",
      direct: "कापूस / सोयाबीन — demo rates. Prod मध्ये FARMER_API_URL → /api/live/market.",
      mode: "market_guidance",
      neural: false,
    },
    scheme: {
      title: "🏛 योजना (demo)",
      direct: "नमो शेतकरी / PM-Kisan — e-KYC व mahadbt.maharashtra.gov.in वर अर्ज (static knowledge mock).",
      mode: "scheme_fast_path",
      neural: false,
    },
    identity: {
      title: "🏢 Identity",
      direct: "AI Krushi Mitra — DipTech AI Pune, Founder & CEO Dipak Harane.",
      mode: "identity_cache",
      neural: false,
    },
    agri_advisory: {
      title: "🌿 कृषी सल्ला (demo)",
      direct:
        `प्रश्न: ${query}\n\n` +
        "सामान्य मार्गदर्शन (local mock — GPU/farmer off):\n" +
        "• लक्षणे स्पष्ट करा (पान/शेंगा/बोंड)\n" +
        "• निंबोळी अर्क ५% + PPE\n" +
        "• लेबल दर व स्थानिक कृषी तज्ञ सल्ला पाळा\n\n" +
        "Prod: FARMER_API_URL multi-agent किंवा /infer neural.",
      mode: "local_mock",
      neural: false,
    },
  };
  const a = answers[intent] || answers.agri_advisory;
  return refineChatResponse({
    answer: a.direct,
    answer_clean: a.direct,
    premium: {
      title: a.title,
      direct_answer: a.direct,
      type: intent,
      sections: [
        {
          title: "📋 Local review mode",
          content: "Firebase Auth / GPU not required. This gateway is for UI review only.",
          color: "amber",
          icon: "🧪",
        },
      ],
      reference: "dev_local_gateway.mjs",
      meta: {
        intent,
        latency_ms: 12,
        neural: a.neural,
        model_name: "node-fast-path",
        mode: a.mode,
        cache_hit: true,
        source: "local_mock",
      },
    },
    latency_ms: 12,
    mode: a.mode,
    free_tier: { unlimited: false, usage: 1, limit: 30, remaining: 29, backend: "memory" },
  }, {
    query,
    requestId: `local-${Date.now().toString(36)}`,
    language: /[\u0900-\u097F]/.test(query) ? "mr" : "en",
    intent,
  });
}

const server = http.createServer(async (req, res) => {
  if (req.method === "OPTIONS") {
    return json(res, 204, {});
  }

  const url = new URL(req.url || "/", `http://127.0.0.1:${PORT}`);
  const path = url.pathname;

  try {
    if (req.method === "GET" && (path === "/health" || path === "/ready")) {
      return json(res, 200, {
        ok: true,
        service: "krushi-api-node-local-mock",
        version: "dev-review",
        note: "UI review gateway — not production",
      });
    }

    if (req.method === "POST" && path === "/api/chat") {
      const body = await readBody(req);
      const query = String(body.query || "").trim();
      if (!query) return json(res, 400, { error: "Query required" });
      // Accept missing auth in local review. Thread photo/crop context so the
      // with-photo chemical path is reachable (e.g. from a vision-enabled client).
      const opts = {
        hasPhoto: Boolean(body.hasPhoto),
        cropId: body.cropId || null,
        lastCropId: body.cropId || body.lastCropId || null,
        hasHistory: Boolean(body.hasHistory),
      };
      // Accept missing auth in local review
      return json(res, 200, mockChat(query, opts));
    }

    if (req.method === "GET" && path === "/api/sessions") {
      const uid = uidFrom(req);
      const userSessions = sessions.get(uid) || {};
      return json(res, 200, userSessions);
    }

    if (req.method === "POST" && path === "/api/sessions") {
      const uid = uidFrom(req);
      const body = await readBody(req);
      const { sessionId, messages } = body;
      if (!sessionId || !Array.isArray(messages)) {
        return json(res, 400, { error: "sessionId and messages required" });
      }
      if (!sessions.has(uid)) sessions.set(uid, {});
      sessions.get(uid)[sessionId] = messages.slice(-100);
      return json(res, 200, { status: "ok" });
    }

    if (req.method === "DELETE" && path.startsWith("/api/sessions/")) {
      const uid = uidFrom(req);
      const sid = path.split("/").pop();
      const u = sessions.get(uid);
      if (u) delete u[sid];
      return json(res, 200, { status: "deleted" });
    }

    return json(res, 404, { error: "Not found", path });
  } catch (e) {
    return json(res, 500, { error: String(e.message || e) });
  }
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(
    JSON.stringify({
      ok: true,
      message: `Local review gateway on http://127.0.0.1:${PORT}`,
      health: `http://127.0.0.1:${PORT}/health`,
      mode: "dev_local_gateway",
    })
  );
});
