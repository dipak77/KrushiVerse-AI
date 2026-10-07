# Single-place production release for AI Krushi Mitra chat
# - Builds UI
# - Deploys krushi-api-node (public gateway)
# - Deploys Firebase Hosting target chat (rewrites -> Node)
# Version source of truth: products/chat/package.json

param(
  [ValidateSet("", "patch", "minor", "major")]
  [string]$Bump = "",
  [switch]$SkipUi,
  [switch]$SkipTests,
  [switch]$SkipDeploy,
  [switch]$SkipNode,
  [string]$Project = "aikrushimitrav1",
  [string]$Region = "asia-south1",
  [string]$InferUrl = "https://krushi-infer-jh3wto2jya-el.a.run.app"
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
$App = Join-Path $Root "products\chat"

$Gcloud = Join-Path $env:USERPROFILE "google-cloud-sdk\bin\gcloud.cmd"
if (-not (Test-Path $Gcloud)) {
  $cmd = Get-Command gcloud -ErrorAction SilentlyContinue
  if ($cmd) {
    $Gcloud = $cmd.Source
  }
}

$FirebaseCmd = "firebase"
if (Test-Path "$env:APPDATA\npm\firebase.cmd") {
  $FirebaseCmd = "$env:APPDATA\npm\firebase.cmd"
}

function Get-PkgVersion {
  $pkg = Get-Content (Join-Path $App "package.json") -Raw | ConvertFrom-Json
  return [string]$pkg.version
}

function Set-PkgVersion([string]$newVer) {
  $path = Join-Path $App "package.json"
  $raw = Get-Content $path -Raw
  $raw = $raw -replace '"version"\s*:\s*"[^"]+"', "`"version`": `"$newVer`""
  Set-Content -Path $path -Value $raw -Encoding UTF8
}

function Bump-Semver([string]$ver, [string]$part) {
  $bits = $ver.Split(".") | ForEach-Object { [int]$_ }
  while ($bits.Count -lt 3) { $bits += 0 }
  switch ($part) {
    "major" { $bits[0]++; $bits[1] = 0; $bits[2] = 0 }
    "minor" { $bits[1]++; $bits[2] = 0 }
    "patch" { $bits[2]++ }
  }
  return ("{0}.{1}.{2}" -f $bits[0], $bits[1], $bits[2])
}

Write-Host "=== Krushi Chat Release ===" -ForegroundColor Cyan
Write-Host "Root: $Root"

if ($Bump) {
  $old = Get-PkgVersion
  $new = Bump-Semver $old $Bump
  Set-PkgVersion $new
  Write-Host "Version bump: $old -> $new"
}

$Version = Get-PkgVersion
Write-Host "Gateway version: $Version"

if (-not $SkipTests) {
  Write-Host "`n=== Tests ===" -ForegroundColor Cyan
  Push-Location $App
  try {
    npm.cmd run test:p0
    if ($LASTEXITCODE -ne 0) { throw "test:p0 failed" }
    npm.cmd run test:p1
    if ($LASTEXITCODE -ne 0) { throw "test:p1 failed" }
    npm.cmd run test:p2
    if ($LASTEXITCODE -ne 0) { throw "test:p2 failed" }
    npm.cmd run test:p3
    if ($LASTEXITCODE -ne 0) { throw "test:p3 failed" }
    npm.cmd run test:p4
    if ($LASTEXITCODE -ne 0) { throw "test:p4 failed" }
    npm.cmd run test:feedback
    if ($LASTEXITCODE -ne 0) { throw "test:feedback failed" }
  } finally {
    Pop-Location
  }
}

if (-not $SkipUi) {
  Write-Host "`n=== Build chat UI (Vite -> public-chat) ===" -ForegroundColor Cyan
  Push-Location (Join-Path $App "web")
  try {
    npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw "UI build failed" }
  } finally {
    Pop-Location
  }
}

if (-not $SkipDeploy) {
  if (-not $SkipNode -and $Gcloud -and (Test-Path $Gcloud)) {
    Write-Host "`n=== Deploy Cloud Run krushi-api-node ===" -ForegroundColor Cyan
    $envVars = "NODE_ENV=production,PYTHON_INFER_URL=$InferUrl,FARMER_PROXY_ENABLED=false,NEURAL_DEFAULT=0,FREE_TIER_DAILY_LIMIT=30,GATEWAY_VERSION=$Version"
    Push-Location $App
    try {
      $deployArgs = @(
        "run", "deploy", "krushi-api-node",
        "--source", ".",
        "--project", $Project,
        "--region", $Region,
        "--memory", "512Mi",
        "--cpu", "1",
        "--min-instances", "0",
        "--max-instances", "10",
        "--concurrency", "80",
        "--timeout", "60",
        "--cpu-throttling",
        "--set-env-vars", $envVars,
        "--set-secrets", "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest",
        "--allow-unauthenticated",
        "--quiet"
      )
      & $Gcloud @deployArgs
      if ($LASTEXITCODE -ne 0) {
        Write-Host "WARN: secrets may be missing - retrying with env-only secrets" -ForegroundColor Yellow
        $ik = $env:INTERNAL_KEY
        $as = $env:ADMIN_SECRET
        if (-not $ik -or -not $as) {
          throw "gcloud deploy failed and INTERNAL_KEY/ADMIN_SECRET not in env for fallback"
        }
        $envVars2 = "$envVars,INTERNAL_KEY=$ik,ADMIN_SECRET=$as"
        $deployArgs2 = @(
          "run", "deploy", "krushi-api-node",
          "--source", ".",
          "--project", $Project,
          "--region", $Region,
          "--memory", "512Mi",
          "--cpu", "1",
          "--min-instances", "0",
          "--max-instances", "10",
          "--concurrency", "80",
          "--timeout", "60",
          "--cpu-throttling",
          "--set-env-vars", $envVars2,
          "--allow-unauthenticated",
          "--quiet"
        )
        & $Gcloud @deployArgs2
        if ($LASTEXITCODE -ne 0) { throw "Node deploy failed" }
      }
    } finally {
      Pop-Location
    }
  } elseif (-not $SkipNode) {
    Write-Host "NOTE: gcloud CLI not found at '$Gcloud'. Skipping Cloud Run deploy step." -ForegroundColor Yellow
  }

  Write-Host "`n=== Deploy Firebase Hosting chat ===" -ForegroundColor Cyan
  & $FirebaseCmd deploy --only hosting:chat --project $Project --non-interactive
  if ($LASTEXITCODE -ne 0) { throw "Hosting deploy failed" }
}

$stamp = [pscustomobject]@{
  version          = $Version
  released_at_utc  = (Get-Date).ToUniversalTime().ToString("o")
  project          = $Project
  region           = $Region
  gateway_service  = "krushi-api-node"
  infer_url        = $InferUrl
  hosting_target   = "chat"
  architecture     = "hosting -> node gateway -> private infer"
}
$stampPath = Join-Path $App "RELEASE_LATEST.json"
$stamp | ConvertTo-Json | Set-Content -Path $stampPath -Encoding UTF8
Write-Host "`nWrote $stampPath"
Write-Host "=== DONE release v$Version ===" -ForegroundColor Green
Write-Host "Health: https://chat.aikrushimitra.in/health"
Write-Host "Chat:   https://chat.aikrushimitra.in"
