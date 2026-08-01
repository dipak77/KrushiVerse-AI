# Build a minimal Firebase hosting + functions artifact (no monorepo bulk).
# Output: deploy/dist/firebase-light/
# Deploy: firebase deploy --only hosting,functions --project <id>
# Or: firebase deploy --only hosting --config deploy/dist/firebase-light/firebase.json

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$Out = Join-Path $Root "deploy\dist\firebase-light"
if (Test-Path $Out) { Remove-Item -Recurse -Force $Out }
New-Item -ItemType Directory -Force -Path (Join-Path $Out "public") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $Out "functions") | Out-Null

# Hosting: only public static
$PublicSrc = Join-Path $Root "deploy\firebase\public"
if (-not (Test-Path $PublicSrc)) { throw "Missing $PublicSrc" }
Copy-Item -Recurse -Force (Join-Path $PublicSrc "*") (Join-Path $Out "public")

# Functions: only main.py + requirements (no venv, no models)
$FnSrc = Join-Path $Root "deploy\firebase\functions"
Copy-Item -Force (Join-Path $FnSrc "main.py") (Join-Path $Out "functions\main.py")
if (Test-Path (Join-Path $FnSrc "requirements.txt")) {
  Copy-Item -Force (Join-Path $FnSrc "requirements.txt") (Join-Path $Out "functions\requirements.txt")
}

# Minimal firebase.json for this artifact only
$fb = @{
  hosting = @{
    public = "public"
    cleanUrls = $true
    trailingSlash = $false
    ignore = @("firebase.json", "**/.*", "**/node_modules/**")
    rewrites = @(
      @{ source = "/api/**"; function = @{ functionId = "api"; region = "asia-south1" } }
      @{ source = "**"; destination = "/index.html" }
    )
  }
  functions = @(
    @{
      source = "functions"
      codebase = "default"
      runtime = "python312"
      ignore = @("venv", ".venv", "__pycache__", "**/*.pyc", "**/*.pt", "**/*.log")
    }
  )
} | ConvertTo-Json -Depth 8
# Prefer UTF8 without BOM for firebase
[System.IO.File]::WriteAllText((Join-Path $Out "firebase.json"), $fb)

# Size report
$files = Get-ChildItem $Out -Recurse -File
$sum = ($files | Measure-Object Length -Sum).Sum
Write-Host "FIREBASE LIGHT ARTIFACT: $Out"
Write-Host ("Files: {0}  Size: {1:N2} MB" -f $files.Count, ($sum / 1MB))
$files | ForEach-Object { Write-Host ("  {0,8:N0} B  {1}" -f $_.Length, $_.FullName.Substring($Out.Length + 1)) }

Write-Host ""
Write-Host "Deploy hosting only (recommended light path):"
Write-Host "  firebase deploy --only hosting --project aikrushimitrav1 --config deploy/dist/firebase-light/firebase.json --public deploy/dist/firebase-light/public"
Write-Host "Or from artifact dir:"
Write-Host "  cd deploy/dist/firebase-light; firebase deploy --only hosting --project aikrushimitrav1"
