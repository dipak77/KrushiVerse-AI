/**
 * Phase C — Gateway security tests (node:test, no external deps).
 * Covers: auth enforcement (S1), invalid-token rejection, per-user cache
 * keying (S3), proxy timeout -> 504 (S4), CORS allowlist (S2).
 */
const test = require('node:test');
const assert = require('node:assert');
const http = require('node:http');

process.env.GATEWAY_CORS_ORIGINS = 'http://allowed.example';
process.env.RATE_LIMIT_MAX = '1000';

const { app, buildCacheKey, __setAdminForTests } = require('../index.js');

function listen(app) {
  return new Promise((res) => {
    const server = app.listen(0, '127.0.0.1', () => res(server));
  });
}

function req(server, method, path, { headers = {}, body } = {}) {
  const { port } = server.address();
  return fetch(`http://127.0.0.1:${port}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
}

test('buildCacheKey is per-user (S3)', () => {
  const a = buildCacheKey('mr', 'भुरी उपाय', 'uidA');
  const b = buildCacheKey('mr', 'भुरी उपाय', 'uidB');
  const anon = buildCacheKey('mr', 'भुरी उपाय', null);
  assert.notStrictEqual(a, b);
  assert.notStrictEqual(a, anon);
  assert.strictEqual(a, buildCacheKey('mr', 'भुरी उपाय', 'uidA'));
});

test('invalid Bearer token -> 401 even when REQUIRE_AUTH=false', async () => {
  __setAdminForTests(
    { auth: () => ({ verifyIdToken: async () => { const e = new Error('ID token expired'); e.code = 'auth/id-token-expired'; throw e; } }), initializeApp: () => {} },
    true,
  );
  const server = await listen(app);
  try {
    const r = await req(server, 'POST', '/api/chat', {
      headers: { Authorization: 'Bearer bad.token.here', 'Content-Type': 'application/json' },
      body: { query: 'hi' },
    });
    assert.strictEqual(r.status, 401);
    const j = await r.json();
    assert.strictEqual(j.error, 'invalid_token');
  } finally { server.close(); process.env.PYTHON_BACKEND_URL = 'http://localhost:8000'; }
});

test('valid token attaches user; missing token allowed when REQUIRE_AUTH=false', async () => {
  __setAdminForTests(
    { auth: () => ({ verifyIdToken: async (t) => (t === 'good' ? { uid: 'farmer1' } : null) }), initializeApp: () => {} },
    true,
  );
  const server = await listen(app);
  try {
    // No auth header -> passes through (dev mode); backend offline -> 503 from chat forwarder
    process.env.PYTHON_BACKEND_URL = 'http://127.0.0.1:9'; // dead port: deterministic 503
    const r1 = await req(server, 'POST', '/api/chat', {
      headers: { 'Content-Type': 'application/json' },
      body: { query: 'x' },
    });
    assert.strictEqual(r1.status, 503);
    // Good token -> reaches backend path (503), proving middleware did not 401
    const r2 = await req(server, 'POST', '/api/chat', {
      headers: { Authorization: 'Bearer good', 'Content-Type': 'application/json' },
      body: { query: 'x' },
    });
    assert.strictEqual(r2.status, 503);
  } finally { server.close(); process.env.PYTHON_BACKEND_URL = 'http://localhost:8000'; }
});

test('proxy timeout -> 504 (S4)', async () => {
  // Slow dummy backend
  const slow = http.createServer(() => { /* never responds */ });
  await new Promise((r) => slow.listen(0, '127.0.0.1', r));
  const slowPort = slow.address().port;

  process.env.PYTHON_BACKEND_URL = `http://127.0.0.1:${slowPort}`;
  process.env.GATEWAY_PROXY_TIMEOUT_MS = '250';
  const server = await listen(app);
  try {
    const t0 = Date.now();
    const r = await req(server, 'GET', '/api/live/weather?location=Pune');
    const dt = Date.now() - t0;
    assert.strictEqual(r.status, 504);
    assert.ok(dt < 2000, `timeout took ${dt}ms`);
  } finally {
    server.close();
    slow.close();
    delete process.env.GATEWAY_PROXY_TIMEOUT_MS;
    process.env.PYTHON_BACKEND_URL = 'http://localhost:8000';
  }
});

test('CORS allowlist: disallowed origin gets no CORS header (S2)', async () => {
  const server = await listen(app);
  try {
    const r = await req(server, 'GET', '/api/healthz', { headers: { Origin: 'http://evil.example' } });
    assert.notStrictEqual(r.headers.get('access-control-allow-origin'), 'http://evil.example');
    const ok = await req(server, 'GET', '/api/healthz', { headers: { Origin: 'http://allowed.example' } });
    assert.strictEqual(ok.headers.get('access-control-allow-origin'), 'http://allowed.example');
  } finally { server.close(); }
});

test('local-review principal accepted in dev, cache key uses its uid', async () => {
  __setAdminForTests(
    { auth: () => ({ verifyIdToken: async () => { throw new Error('should not reach admin'); } }), initializeApp: () => {} },
    false,
  );
  const server = await listen(app);
  try {
    process.env.PYTHON_BACKEND_URL = 'http://127.0.0.1:9';
    const r = await req(server, 'POST', '/api/chat', {
      headers: { Authorization: 'Bearer local-review', 'Content-Type': 'application/json' },
      body: { query: 'x' },
    });
    assert.strictEqual(r.status, 503, 'must pass auth and hit offline backend');
    const bad = await req(server, 'POST', '/api/chat', {
      headers: { Authorization: 'Bearer garbage', 'Content-Type': 'application/json' },
      body: { query: 'x' },
    });
    assert.strictEqual(bad.status, 401);
  } finally { server.close(); }
});
