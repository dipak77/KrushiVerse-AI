<#
.SYNOPSIS
  Safely rotates Cloud Run / Secret Manager shared secrets using a CSPRNG.
  Zero hardcoded literals — secrets are generated only in memory and streamed
  directly to GCP Secret Manager over stdin.
#>
param(
  [string]$Project = "aikrushimitrav1",
  [string]$Region = "asia-south1"
)

$ErrorActionPreference = "Stop"
$Gcloud = Join-Path $env:USERPROFILE "google-cloud-sdk\bin\gcloud.cmd"
if (-not (Test-Path $Gcloud)) {
  $cmd = Get-Command gcloud -ErrorAction SilentlyContinue
  if ($cmd) { $Gcloud = $cmd.Source }
}
if (-not $Gcloud -or -not (Test-Path $Gcloud)) {
  throw "gcloud CLI not found."
}

function New-RandomSecretHex([int]$ByteLength = 32) {
  $bytes = New-Object byte[] $ByteLength
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  return ([BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}

$newInternalKey = "kv_int_" + (New-RandomSecretHex 28)
$newAdminSecret = "kv_adm_" + (New-RandomSecretHex 28)

Write-Host "Rotating krushi-internal-key in GCP Secret Manager ($Project)..." -ForegroundColor Cyan
$newInternalKey | & $Gcloud secrets versions add "krushi-internal-key" --data-file=- --project=$Project
if ($LASTEXITCODE -ne 0) { throw "Failed to rotate krushi-internal-key" }

Write-Host "Rotating krushi-admin-secret in GCP Secret Manager ($Project)..." -ForegroundColor Cyan
$newAdminSecret | & $Gcloud secrets versions add "krushi-admin-secret" --data-file=- --project=$Project
if ($LASTEXITCODE -ne 0) { throw "Failed to rotate krushi-admin-secret" }

Write-Host "Secrets rotated cleanly (new versions added). Redeploy services to pick up :latest." -ForegroundColor Green
