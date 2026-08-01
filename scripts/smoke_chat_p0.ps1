# KrushiVerse Chat App — Phase P0 smoke (auth honesty / secret guard / fast-path labels)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Root) { $Root = Get-Location }
Set-Location $Root

Write-Host "=== P0 pure guards (no Firebase) ===" -ForegroundColor Cyan
node --test apps/krushiverse_chat_app/test/test_p0_guards.mjs
if ($LASTEXITCODE -ne 0) { throw "P0 guard tests failed" }

Write-Host "=== P0: production boot would refuse placeholder secrets ===" -ForegroundColor Cyan
# Invoke pure function only (do not start Express / Firebase)
node -e @"
const { assertProductionSecrets, fastPathMeta } = require('./apps/krushiverse_chat_app/lib/p0_guards.js');
const bad = assertProductionSecrets({
  nodeEnv: 'production',
  internalKey: 'changeme-internal-key-production',
  adminSecret: 'changeme-admin-secret-production',
  allowInsecure: false,
});
if (bad.ok) { console.error('expected refuse'); process.exit(1); }
console.log('refuse ok', bad.secrets.join(','));
const good = assertProductionSecrets({
  nodeEnv: 'production',
  internalKey: 'x'.repeat(32),
  adminSecret: 'y'.repeat(32),
  allowInsecure: false,
});
if (!good.ok) { console.error('expected allow'); process.exit(1); }
const m = fastPathMeta({ intent: 'scheme', mode: 'scheme_fast_path' });
if (m.neural !== false || m.checkpoint !== null || m.model_name !== 'node-fast-path') {
  console.error('bad meta', m);
  process.exit(1);
}
console.log('fastPathMeta ok', m.model_name, 'neural=', m.neural);
"@
if ($LASTEXITCODE -ne 0) { throw "P0 node checks failed" }

Write-Host "=== P0: frontend auth markers present ===" -ForegroundColor Cyan
# P2: production shell is prebuilt; auth logic lives in source HTML and/or chat-app.js
$srcHtml = "apps/krushiverse_chat_app/web/index.source.html"
if (-not (Test-Path $srcHtml)) { $srcHtml = "deploy/firebase/public/index.html" }
$html = Get-Content -Raw $srcHtml
$bundlePath = "deploy/firebase/public/chat-app.js"
$bundle = if (Test-Path $bundlePath) { Get-Content -Raw $bundlePath } else { "" }
$needles = @(
  "LOCAL_DEMO_UI",
  "sanitizeCachedUser",
  "getFirebaseUser",
  "Missing Firebase ID token",
  "Coming soon",
  "formatSourceLabel",
  "node-fast-path"
)
foreach ($n in $needles) {
  if (($html -notmatch [regex]::Escape($n)) -and ($bundle -notmatch [regex]::Escape($n))) {
    throw "Missing marker in chat UI source/bundle: $n"
  }
}
# Must NOT invent founder as Google on failed auth (except reject-list)
if ($html -match 'uid:\s*"google_user_9832749812"') {
  throw "Legacy fake admin UID still present in frontend"
}
if ($html -match 'Uptime:\s*99\.9%') {
  throw "Fake 99.9% uptime still present"
}
Write-Host "frontend markers ok"

Write-Host "=== P0: gateway index uses p0_guards ===" -ForegroundColor Cyan
$gw = Get-Content -Raw "apps/krushiverse_chat_app/index.js"
if ($gw -notmatch 'p0_guards') { throw "index.js missing p0_guards require" }
if ($gw -notmatch 'fastPathMeta') { throw "index.js missing fastPathMeta" }
if ($gw -match 'checkpoint:\s*"checkpoint_sft_final\.pt"') {
  throw "Fast-path still claims checkpoint_sft_final.pt"
}
Write-Host "gateway markers ok"

Write-Host "=== P1 pure helpers ===" -ForegroundColor Cyan
node --test apps/krushiverse_chat_app/test/test_p1_chat.mjs
if ($LASTEXITCODE -ne 0) { throw "P1 chat tests failed" }

node -e @"
const p1 = require('./apps/krushiverse_chat_app/lib/p1_chat.js');
const q = p1.buildQueryWithHistory('dose?', [{role:'user',content:'cotton'},{role:'assistant',content:'ok'}]);
if (!q.includes('Previous conversation') || !q.includes('Current question')) process.exit(1);
if (p1.maxTokensForIntent('agri_advisory') < 300) process.exit(2);
const blocked = p1.evaluateFreeTier('u', 30, 30);
if (blocked.allowed) process.exit(3);
console.log('p1 helpers ok', p1.maxTokensForIntent('agri_advisory'));
"@
if ($LASTEXITCODE -ne 0) { throw "P1 helper check failed" }

$gw = Get-Content -Raw "apps/krushiverse_chat_app/index.js"
if ($gw -notmatch 'buildQueryWithHistory') { throw "gateway missing history fold" }
if ($gw -notmatch 'evaluateFreeTier|checkFreeTier') { throw "gateway free-tier not referenced" }
if ($gw -notmatch 'maxTokensForIntent') { throw "gateway missing maxTokensForIntent" }

Write-Host "=== P2 routing helpers ===" -ForegroundColor Cyan
node --test apps/krushiverse_chat_app/test/test_p2_routing.mjs
if ($LASTEXITCODE -ne 0) { throw "P2 routing tests failed" }

node -e @"
const p2 = require('./apps/krushiverse_chat_app/lib/p2_routing.js');
const { fastPathMeta } = require('./apps/krushiverse_chat_app/lib/p0_guards.js');
if (!p2.isMarketQuery('cotton APMC market price today')) process.exit(1);
const r = p2.classifyIntentP2('soybean market rates', () => ({intent:'agri_advisory'}));
if (r.intent !== 'market_price') process.exit(2);
const m = p2.buildMarketResponse({ query: 'onion market price', sourceMode: 'guidance_only', fastPathMeta });
if (m.premium.meta.neural !== false) process.exit(3);
if (!p2.shouldProxyToFarmer('agri_advisory', { enabled: true, farmerUrl: 'http://x' })) process.exit(4);
console.log('p2 ok', r.intent, m.mode);
"@
if ($LASTEXITCODE -ne 0) { throw "P2 helper check failed" }

$gw = Get-Content -Raw "apps/krushiverse_chat_app/index.js"
if ($gw -notmatch 'market_price|buildMarketResponse') { throw "gateway missing market path" }
if ($gw -notmatch 'proxyFarmerQuery|FARMER_API_URL') { throw "gateway missing farmer proxy" }

Write-Host "=== P2/P3 prebuilt UI (no Babel runtime) ===" -ForegroundColor Cyan
$pub = "deploy/firebase/public/index.html"
if (-not (Test-Path $pub)) { throw "missing deploy/firebase/public/index.html" }
$html = Get-Content -Raw $pub
if ($html -match "babel\.min\.js") { throw "production index.html still uses Babel runtime" }
if ($html -match "text/babel") { throw "production index.html still has text/babel script" }
# P3 Vite bundle (assets/) or legacy P2 chat-app.js
$hasVite = $html -match "assets/"
$hasLegacy = $html -match "chat-app\.js"
if (-not $hasVite -and -not $hasLegacy) {
  throw "production index.html missing Vite assets/ or chat-app.js"
}
Write-Host "prebuilt UI ok (vite=$hasVite legacy=$hasLegacy)"

Write-Host "=== P3 free-tier pure helpers ===" -ForegroundColor Cyan
node --test apps/krushiverse_chat_app/test/test_p3_freetier.mjs
if ($LASTEXITCODE -ne 0) { throw "P3 freetier tests failed" }

Write-Host "=== P3 Vite UI build artifacts ===" -ForegroundColor Cyan
$pub = "deploy/firebase/public/index.html"
if (-not (Test-Path $pub)) { throw "missing public index.html" }
$pubHtml = Get-Content -Raw $pub
if ($pubHtml -match "babel\.min\.js|text/babel|unpkg.com/react") {
  throw "P3 public UI still loads CDN React/Babel - expected Vite bundle"
}
if ($pubHtml -notmatch "assets/") {
  throw "P3 public UI missing Vite assets/"
}
if (-not (Test-Path "apps/krushiverse_chat_app/web/src/App.tsx")) {
  throw "missing Vite App.tsx"
}
Write-Host "vite grok ui ok"

Write-Host "CHAT APP P0+P1+P2+P3 SMOKE PASS" -ForegroundColor Green
