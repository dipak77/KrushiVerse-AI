#!/usr/bin/env bash
# Linux/macOS twin of cloud_cost_optimizer.ps1 — dry-run by default
set -euo pipefail
PROJECT="${PROJECT:-aikrushimitrav1}"
REGION="${REGION:-asia-south1}"
KEEP_REVISIONS="${KEEP_REVISIONS:-3}"
EXECUTE="${EXECUTE:-0}"

echo "=== Cloud Cost Optimizer project=$PROJECT region=$REGION execute=$EXECUTE ==="
gcloud config set project "$PROJECT" >/dev/null

echo "--- Cloud Run revisions (keep last $KEEP_REVISIONS) ---"
mapfile -t SERVICES < <(gcloud run services list --region "$REGION" --format='value(metadata.name)' 2>/dev/null || true)
for svc in "${SERVICES[@]}"; do
  [[ -z "$svc" ]] && continue
  echo "Service: $svc"
  mapfile -t REVS < <(gcloud run revisions list --service "$svc" --region "$REGION" \
    --sort-by='~metadata.creationTimestamp' --format='value(metadata.name)' 2>/dev/null || true)
  i=0
  for r in "${REVS[@]}"; do
    i=$((i+1))
    if (( i > KEEP_REVISIONS )); then
      echo "  delete candidate: $r"
      if [[ "$EXECUTE" == "1" ]]; then
        gcloud run revisions delete "$r" --region "$REGION" --quiet
      fi
    else
      echo "  keep: $r"
    fi
  done
done

echo "--- Artifact Registry repos ---"
gcloud artifacts repositories list --format='table(name,format,location)' 2>/dev/null || true

echo "--- Recent Cloud Builds ---"
gcloud builds list --limit=10 --format='table(id,status,createTime)' 2>/dev/null || true

echo "--- GCS buckets ---"
gcloud storage buckets list --format='table(name,location)' 2>/dev/null || true

echo "Done. Set EXECUTE=1 to delete old revisions. See docs/plans/MWF_CLOUD_COST_OPTIMIZER.md"
