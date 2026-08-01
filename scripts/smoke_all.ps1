# Run all MWF phase smoke scripts (1–4). Phase 3 does not run long GPU train.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Root) { $Root = Get-Location }
Set-Location $Root
$env:PYTHONPATH = $Root

$scripts = @(
  "scripts\smoke_phase1.ps1",
  "scripts\smoke_phase2.ps1",
  "scripts\smoke_phase3.ps1",
  "scripts\smoke_phase4.ps1"
)
foreach ($s in $scripts) {
  Write-Host "`n######## $s ########" -ForegroundColor Yellow
  & powershell -NoProfile -ExecutionPolicy Bypass -File $s
  if ($LASTEXITCODE -ne 0) { throw "Failed: $s" }
}
Write-Host "`nALL PHASE SMOKES PASS" -ForegroundColor Green
