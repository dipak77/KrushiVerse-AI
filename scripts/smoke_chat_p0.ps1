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
$html = Get-Content -Raw "deploy/firebase/public/index.html"
$needles = @(
  "LOCAL_DEMO_UI",
  "sanitizeCachedUser",
  "getFirebaseUser",
  "Missing Firebase ID token",
  "Coming soon",
  "formatSourceLabel",
  "node-fast-path",
  "no GPU"
)
foreach ($n in $needles) {
  if ($html -notmatch [regex]::Escape($n)) { throw "Missing marker in index.html: $n" }
}
# Must NOT invent founder as Google on failed auth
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

Write-Host "CHAT APP P0+P1 SMOKE PASS" -ForegroundColor Green
