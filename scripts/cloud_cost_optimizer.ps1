<#
.SYNOPSIS
  Google Cloud / Firebase cost optimizer — inventory + optional cleanup of old builds.

.DESCRIPTION
  Reviews and can delete (with -Execute) expensive leftover artifacts:
  - Cloud Run revisions (keep last N per service)
  - Artifact Registry / GCR container images (untagged + old digests)
  - Cloud Build history (list; delete optional)
  - Firebase Hosting previous versions (list guidance)
  - GCS buckets that look like Cloud Build / Cloud Run sources (list)

  DEFAULT IS DRY-RUN. Pass -Execute to actually delete.

.EXAMPLE
  .\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -Region asia-south1
  .\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -Execute -KeepRevisions 3
#>
param(
  [string]$Project = "aikrushimitrav1",
  [string]$Region = "asia-south1",
  [int]$KeepRevisions = 3,
  [int]$KeepImages = 3,
  [switch]$Execute,
  [switch]$SkipCloudRun,
  [switch]$SkipImages,
  [switch]$SkipBuild,
  [switch]$SkipFirebase,
  [switch]$SkipStorage
)

$ErrorActionPreference = "Continue"
$mode = if ($Execute) { "EXECUTE" } else { "DRY-RUN" }
Write-Host "=== KrushiVerse Cloud Cost Optimizer ($mode) ===" -ForegroundColor Cyan
Write-Host "Project=$Project Region=$Region KeepRevisions=$KeepRevisions KeepImages=$KeepImages"
Write-Host ""

function Require-Cmd($name) {
  if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: $name not found in PATH" -ForegroundColor Red
    return $false
  }
  return $true
}

if (-not (Require-Cmd "gcloud")) { exit 1 }

Write-Host "--- Active account / project ---" -ForegroundColor Yellow
gcloud config set project $Project 2>$null | Out-Null
gcloud config get-value account 2>$null
gcloud config get-value project 2>$null
Write-Host ""

# ---------- Budget / billing reminder ----------
Write-Host "--- Billing / budgets (review) ---" -ForegroundColor Yellow
Write-Host "List billing accounts:"
gcloud billing accounts list 2>$null
Write-Host "Tip: create monthly budget alert (see docs/plans/MWF_CLOUD_COST_OPTIMIZER.md)"
Write-Host ""

# ---------- Cloud Run revisions ----------
if (-not $SkipCloudRun) {
  Write-Host "--- Cloud Run services & revisions ---" -ForegroundColor Yellow
  $services = @()
  try {
    $services = gcloud run services list --region $Region --project $Project --format="value(metadata.name)" 2>$null
  } catch {}
  if (-not $services) {
    Write-Host "No Cloud Run services found in $Region (or no permission)."
  } else {
    foreach ($svc in $services) {
      if (-not $svc) { continue }
      Write-Host "Service: $svc"
      $revs = gcloud run revisions list --service $svc --region $Region --project $Project `
        --format="table(metadata.name,status.conditions[0].status,metadata.creationTimestamp)" 2>$null
      Write-Host $revs

      $revNames = @(gcloud run revisions list --service $svc --region $Region --project $Project `
        --sort-by="~metadata.creationTimestamp" --format="value(metadata.name)" 2>$null)
      if ($revNames.Count -gt $KeepRevisions) {
        $toDelete = $revNames | Select-Object -Skip $KeepRevisions
        Write-Host "  Would keep latest $KeepRevisions; delete $($toDelete.Count) old revision(s):"
        foreach ($r in $toDelete) {
          Write-Host "    - $r"
          if ($Execute) {
            gcloud run revisions delete $r --region $Region --project $Project --quiet
          }
        }
      } else {
        Write-Host "  OK: only $($revNames.Count) revision(s) (keep=$KeepRevisions)"
      }
      Write-Host ""
    }
  }
}

# ---------- Container images (Artifact Registry + GCR) ----------
if (-not $SkipImages) {
  Write-Host "--- Container images (cost: Artifact Registry / GCR storage) ---" -ForegroundColor Yellow

  # Artifact Registry repos
  $repos = @()
  try {
    $repos = gcloud artifacts repositories list --project $Project --format="value(name)" 2>$null
  } catch {}
  if ($repos) {
    foreach ($repoPath in $repos) {
      if (-not $repoPath) { continue }
      Write-Host "Repo: $repoPath"
      # List packages/images
      $loc = ($repoPath -split "/")[3]
      $repo = ($repoPath -split "/")[-1]
      gcloud artifacts docker images list "$loc-docker.pkg.dev/$Project/$repo" --include-tags `
        --format="table(package,version,createTime,updateTime)" 2>$null | Select-Object -First 40

      Write-Host "  Untagged digests cleanup (keep recent tagged; delete untagged if -Execute):"
      Write-Host "  Manual safe command:"
      Write-Host "    gcloud artifacts docker images list $loc-docker.pkg.dev/$Project/$repo --include-tags"
      Write-Host "    gcloud artifacts docker images delete IMAGE@DIGEST --delete-tags --quiet   # only when sure"
      Write-Host ""
    }
  } else {
    Write-Host "No Artifact Registry repos listed (or API disabled)."
  }

  # Legacy GCR
  Write-Host "Legacy GCR (gcr.io/$Project):"
  gcloud container images list --repository="gcr.io/$Project" 2>$null
  Write-Host "List digests example:"
  Write-Host "  gcloud container images list-tags gcr.io/$Project/SERVICE --limit=20"
  Write-Host "Delete old: gcloud container images delete gcr.io/$Project/SERVICE@sha256:... --quiet --force-delete-tags"
  Write-Host ""
}

# ---------- Cloud Build ----------
if (-not $SkipBuild) {
  Write-Host "--- Cloud Build (storage + history) ---" -ForegroundColor Yellow
  gcloud builds list --project $Project --limit=15 --format="table(id,status,createTime,duration)" 2>$null
  Write-Host "Cloud Build logs/artifacts often land in gs://*_cloudbuild or regional buckets."
  Write-Host "Set lifecycle (nearline delete after 30d) on build buckets — see doc."
  if ($Execute) {
    Write-Host "Note: automatic build history delete is limited; prefer bucket lifecycle policies."
  }
  Write-Host ""
}

# ---------- Firebase Hosting versions ----------
if (-not $SkipFirebase) {
  Write-Host "--- Firebase Hosting ---" -ForegroundColor Yellow
  if (Get-Command firebase -ErrorAction SilentlyContinue) {
    Write-Host "Hosting sites:"
    firebase hosting:sites:list --project $Project 2>$null
    Write-Host "Recent releases (keep last few; Firebase keeps history):"
    firebase hosting:channel:list --project $Project 2>$null
    Write-Host "To reduce hosting clutter: delete unused preview channels:"
    Write-Host "  firebase hosting:channel:delete CHANNEL_ID --project $Project"
    Write-Host "Production site itself is small if you deploy light public/ only."
  } else {
    Write-Host "firebase CLI not installed — skip detailed hosting list."
    Write-Host "Install: npm i -g firebase-tools"
  }
  Write-Host "Light artifact builder: .\scripts\build_firebase_light.ps1"
  Write-Host ""
}

# ---------- GCS buckets (storage cost) ----------
if (-not $SkipStorage) {
  Write-Host "--- GCS buckets (review size / lifecycle) ---" -ForegroundColor Yellow
  gcloud storage buckets list --project $Project --format="table(name,location,storageClass)" 2>$null
  Write-Host "Suspect cost buckets often named: *_cloudbuild, run-sources-*, artifacts., cf-*, firebase*"
  Write-Host "Inspect size (example):"
  Write-Host "  gcloud storage du -s gs://BUCKET --project $Project"
  Write-Host "Add lifecycle JSON to auto-delete objects older than 30 days (see doc)."
  Write-Host ""
}

# ---------- Cloud Run min instances cost ----------
Write-Host "--- Cloud Run cost knobs ---" -ForegroundColor Yellow
Write-Host "Prefer: --min-instances=0  --cpu-throttling  --memory as small as possible"
Write-Host "Infer service: private ingress, concurrency 1, min 0"
Write-Host "Node gateway: 512Mi, min 0, concurrency 80"
Write-Host ""

Write-Host "=== Summary ===" -ForegroundColor Cyan
if ($Execute) {
  Write-Host "EXECUTE mode: old Cloud Run revisions deleted (keep $KeepRevisions)."
  Write-Host "Images/buckets: review commands above; not mass-deleted automatically (safety)."
} else {
  Write-Host "DRY-RUN only. Re-run with -Execute to delete old Cloud Run revisions."
  Write-Host "Example:"
  Write-Host "  .\scripts\cloud_cost_optimizer.ps1 -Project $Project -Region $Region -KeepRevisions 3 -Execute"
}
Write-Host "Full guide: docs/plans/MWF_CLOUD_COST_OPTIMIZER.md"
