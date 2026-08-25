/**
 * Production Node.js API Gateway & Security Firewall
 * DipTech AI, Pune | Founder & CEO: Dipak Harane
 *
 * Features:
 * 1. Rate Limiting (60 requests/min per IP address - anti DDoS)
 * 2. Security Headers (Helmet, CORS, NoSniff, Anti-Clickjacking)
 * 3. Cost-Saving Token Cache (LRU cache for repeated queries - 0 GPU cost, <2ms response)
 * 4. Input Injection & Payload Size Protection
 * 5. Serves Streamlit chat_ui_v3 UI & Vite React UI on Port 3000
 * 6. Proxies /api/* requests to Python backend (http://localhost:8000)
 */

const express = require('express');
const helmet = require('helmet');
const cors = require('cors');
const rateLimit = require('express-rate-limit');
const { LRUCache } = require('lru-cache');
const http = require('http');
const path = require('path');
const { createProxyMiddleware } = require('http-proxy-middleware');

const PORT = process.env.PORT || 3000;
// Read per-request so tests/ops can retarget the backend without a reload.
const backendUrl = () => process.env.PYTHON_BACKEND_URL || 'http://localhost:8000';
const STREAMLIT_UI_URL = process.env.STREAMLIT_UI_URL || 'http://localhost:8501';
// Phase C: require a verified Firebase ID token on expensive routes (chat/inference).
// Local/dev defaults to false; set GATEWAY_REQUIRE_AUTH=true in production.
const REQUIRE_AUTH = String(process.env.GATEWAY_REQUIRE_AUTH || '').toLowerCase() === 'true';
// Phase C: proxy timeouts so a hung Python backend cannot pile up sockets (S4).
// Read from env per-request so ops can tune without redeploy and tests can shrink them.
const chatTimeoutMs = () => Number(process.env.GATEWAY_CHAT_TIMEOUT_MS || 120000);
const proxyTimeoutMs = () => Number(process.env.GATEWAY_PROXY_TIMEOUT_MS || 60000);

// Lazy firebase-admin init (Cloud Run provides default credentials; local dev may not).
let admin = null;
let adminReady = false;
function ensureAdmin() {
  if (adminReady) return true;
  try {
    admin = require('firebase-admin');
    admin.initializeApp(); // uses GOOGLE_APPLICATION_CREDENTIALS / ADC
    adminReady = true;
  } catch (e) {
    console.warn('[gateway] firebase-admin unavailable, auth verification disabled:', e.message);
    adminReady = false;
  }
  return adminReady;
}

async function verifyIdToken(authorizationHeader) {
  if (!authorizationHeader || !authorizationHeader.startsWith('Bearer ')) return null;
  const token = authorizationHeader.slice(7).trim();
  // Documented local-review principal (web isLocalReviewMode) — accepted ONLY
  // when auth enforcement is off (dev). Production (REQUIRE_AUTH=true) rejects.
  if (!REQUIRE_AUTH && token === 'local-review') {
    return { uid: 'local-review', local_review: true };
  }
  if (!ensureAdmin()) throw new Error('admin_sdk_unavailable');
  const decoded = await admin.auth().verifyIdToken(token);
  return decoded; // { uid, ... }
}

const app = express();

// 1. Security Headers
// CSP stays disabled for now: the deployed public-chat shell uses inline bootstrap
// scripts; enabling requires a nonce/hash rollout. All other helmet defaults
// (noSniff, frameguard, HSTS, referrer-policy) are active.
app.use(
  helmet({
    contentSecurityPolicy: false,
    crossOriginEmbedderPolicy: false,
  })
);

// 2. CORS Policy — Phase C: explicit allowlist instead of '*'.
const CORS_ORIGINS = String(process.env.GATEWAY_CORS_ORIGINS || '')
  .split(',')
  .map((s) => s.trim())
  .filter(Boolean);
app.use(
  cors({
    origin(origin, cb) {
      if (!origin) return cb(null, true); // curl / same-origin / server-to-server
      if (CORS_ORIGINS.length === 0 || CORS_ORIGINS.includes(origin)) return cb(null, true);
      return cb(null, false); // no CORS headers -> browser blocks
    },
    methods: ['GET', 'POST', 'OPTIONS', 'DELETE'],
    allowedHeaders: ['Content-Type', 'Authorization', 'X-Request-ID', 'X-Firebase-AppCheck'],
  })
);

// Firebase Local Development Mock Route for /__/firebase/init.js
app.get('/__/firebase/init.js', (req, res) => {
  res.type('application/javascript').send(`
    if (typeof firebase !== 'undefined') {
      try {
        if (!firebase.apps.length) {
          firebase.initializeApp({
            apiKey: "AIzaSyDemoKrushiVerseKeyForLocalDev",
            authDomain: "krushiverse-ai.firebaseapp.com",
            projectId: "krushiverse-ai",
            storageBucket: "krushiverse-ai.appspot.com",
            messagingSenderId: "109823471092",
            appId: "1:109823471092:web:a1b2c3d4e5f6"
          });
        }
      } catch(e) { console.warn("Firebase local init fallback:", e); }
    }
  `);
});

// 3. Body Parser with Size Cap (Max 2MB payload to prevent buffer overflow attack)
app.use(express.json({ limit: '2mb' }));

// 4. Rate Limiting (Anti DDoS & Bot Abuse: Max 60 requests per minute per IP)
const limiter = rateLimit({
  windowMs: 1 * 60 * 1000,
  max: 60,
  standardHeaders: true,
  legacyHeaders: false,
  message: {
    error: 'Too Many Requests',
    message: 'Rate limit exceeded (max 60 requests/min). Please slow down.',
    retry_after_seconds: 60,
  },
});

app.use('/api/', limiter);

// 4b. Phase C: Firebase ID-token verification on expensive routes.
// When REQUIRE_AUTH=true, these paths demand a valid Bearer token; invalid
// tokens get 401 even when REQUIRE_AUTH=false (never silently trust bad creds).
const AUTH_REQUIRED_PATHS = new Set(['/api/chat', '/api/v3/chat', '/api/query', '/api/tools']);
app.use('/api/', async (req, res, next) => {
  const auth = req.headers.authorization;
  if (!auth) {
    if (REQUIRE_AUTH && AUTH_REQUIRED_PATHS.has(req.path)) {
      return res.status(401).json({ error: 'auth_required', hint: 'Send Authorization: Bearer <Firebase ID token>' });
    }
    req.user = null;
    return next();
  }
  try {
    req.user = await verifyIdToken(auth);
    if (!req.user && REQUIRE_AUTH && AUTH_REQUIRED_PATHS.has(req.path)) {
      return res.status(401).json({ error: 'auth_required' });
    }
    return next();
  } catch (e) {
    // Malformed/expired/replayed tokens are ALWAYS rejected.
    return res.status(401).json({ error: 'invalid_token', detail: String(e.message || e) });
  }
});

// 5. Cost Saving LRU Cache (Memory Cache for Frequent Queries - 500 slots, 10 min TTL)
const queryCache = new LRUCache({
  max: 500,
  ttl: 10 * 60 * 1000, // 10 minutes
});

// Phase C (S3): cache keys are per-user — a premium/personalized answer for user A
// must never be served to user B as cached:true.
function buildCacheKey(language, sanitizedQuery, uid) {
  return `v3_${language}_${uid || 'anon'}_${sanitizedQuery.toLowerCase()}`;
}

// Cache Middleware & Forwarder for /api/chat, /api/v3/chat and /api/query
app.post(['/api/chat', '/api/v3/chat', '/api/query'], async (req, res) => {
  const query = (req.body || {}).query || (req.body || {}).q || '';
  const language = (req.body || {}).language || 'mr';

  if (!query || typeof query !== 'string') {
    return res.status(400).json({ error: 'Query parameter string required' });
  }

  const sanitizedQuery = query.replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, '').trim();
  const cacheKey = buildCacheKey(language, sanitizedQuery, req.user?.uid);

  if (queryCache.has(cacheKey)) {
    const cachedResponse = queryCache.get(cacheKey);
    return res.json({
      ...cachedResponse,
      cached: true,
      cost_saved: '100% (0 GPU cycles used)',
      latency_ms: 2,
    });
  }

  try {
    const targetEndpoint = req.path;
    const backendReq = http.request(
      `${backendUrl()}${targetEndpoint}`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        timeout: chatTimeoutMs(), // Phase C (S4)
      },
      backendRes => {
        let data = '';
        backendRes.on('data', chunk => (data += chunk));
        backendRes.on('end', () => {
          try {
            const parsed = JSON.parse(data);
            if (backendRes.statusCode === 200) {
              queryCache.set(cacheKey, parsed);
            }
            res.status(backendRes.statusCode).json(parsed);
          } catch (e) {
            res.status(500).json({ error: 'Invalid JSON from Python backend' });
          }
        });
      }
    );

    let backendTimedOut = false;
    backendReq.on('timeout', () => {
      backendTimedOut = true;
      backendReq.destroy();
    });
    backendReq.on('error', err => {
      if (res.headersSent) return;
      if (backendTimedOut) {
        return res.status(504).json({ error: 'Backend timeout', timeout_ms: chatTimeoutMs() });
      }
      res.status(503).json({
        error: 'Python Backend Offline',
        message: err.message,
        fallback: true,
      });
    });

    backendReq.write(JSON.stringify({ ...req.body, query: sanitizedQuery }));
    backendReq.end();
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Proxy /api/* to Python FastAPI Backend (http://localhost:8000)
app.all('/api/*', (req, res) => {
  const targetUrl = `${backendUrl()}${req.originalUrl}`;

  const proxyReq = http.request(
    targetUrl,
    {
      method: req.method,
      headers: {
        ...req.headers,
        host: 'localhost:8000',
      },
      timeout: proxyTimeoutMs(), // Phase C (S4)
    },
    proxyRes => {
      res.writeHead(proxyRes.statusCode, proxyRes.headers);
      proxyRes.pipe(res, { end: true });
    }
  );

    let proxyTimedOut = false;
    proxyReq.on('timeout', () => {
      proxyTimedOut = true;
      proxyReq.destroy();
    });
    proxyReq.on('error', err => {
      if (res.headersSent) return;
      if (proxyTimedOut) {
        return res.status(504).json({ error: 'Gateway proxy timeout', timeout_ms: proxyTimeoutMs() });
      }
    res.status(502).json({ error: 'Gateway Proxy Error', details: err.message });
  });

  if (['POST', 'PUT', 'PATCH'].includes(req.method)) {
    proxyReq.write(JSON.stringify(req.body));
  }
  proxyReq.end();
});

// 6. Proxy Streamlit chat_ui_v3.py UI (http://localhost:8501) on /streamlit
app.use(
  '/_stcore',
  createProxyMiddleware({
    target: STREAMLIT_UI_URL,
    changeOrigin: true,
    ws: true,
  })
);

app.use(
  '/stream',
  createProxyMiddleware({
    target: STREAMLIT_UI_URL,
    changeOrigin: true,
    ws: true,
  })
);

// Serve Production UI (public/index.html - matching aikrushimitra.in)
const PUBLIC_PATH = path.resolve(__dirname, '..', 'public');
app.use(express.static(PUBLIC_PATH));

app.get('*', (req, res) => {
  res.sendFile(path.join(PUBLIC_PATH, 'index.html'));
});

// Start Node Gateway Server (only when run directly — tests import the app)
if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`=======================================================`);
    console.log(`🚀 KrushiVerse-AI Node Gateway running on http://localhost:${PORT}`);
    console.log(`🔒 Security: Rate Limiting (60 req/min), Helmet, Auth=${REQUIRE_AUTH ? 'REQUIRED' : 'optional'}`);
    console.log(`⚡ Cost Saving: LRU Memory Cache Active (500 items, 10 min TTL, per-user keys)`);
    console.log(`🌿 Streamlit UI: Active on http://localhost:8501`);
    console.log(`🌐 Static UI: Serving Vite React App from ui/web/dist`);
console.log(`🐍 Proxy: Forwarding /api/* -> ${backendUrl()} (chat/proxy timeouts via env)`);
    console.log(`=======================================================`);
  });
}

module.exports = { app, buildCacheKey, verifyIdToken, __setAdminForTests: (fakeAdmin, ready) => { admin = fakeAdmin; adminReady = ready; } };

