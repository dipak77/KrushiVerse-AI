# Firebase + Cloud Run cost optimizer (reviewer guide)

**Project default:** `aikrushimitrav1` · **Region:** `asia-south1`  
**Goal:** Lightweight deploy artifacts + remove old builds/images so storage and idle compute do not inflate the bill.

---

## 1. Lightweight artifacts (what we ship)

| Surface | Should contain | Must NOT contain |
|---|---|---|
| **Firebase Hosting** | `deploy/firebase/public/*` only (HTML/JS/CSS) | `venv`, models, `data/`, monorepo |
| **Firebase Functions** | `deploy/firebase/functions/main.py` + `requirements.txt` | checkpoints, lake, tests |
| **Cloud Run Python (infer)** | `factory/`, `core/` libs + small tokenizer, `configs/`, `requirements.txt` | `data/`, `*.pt` training dumps, `node_modules`, docs, tests |
| **Cloud Run Node (gateway)** | `deploy/gateway` app sources only | monorepo Python, models |

### Build light Firebase package

```powershell
.\scripts\build_firebase_light.ps1
# Output: deploy/dist/firebase-light/  (tiny static + functions)
cd deploy\dist\firebase-light
firebase deploy --only hosting --project aikrushimitrav1
```

Hosting public today is already ~0.1 MB (`index.html`). Keep it that way.

### Cloud Run light source deploy

Uses repo root with:

- `.gcloudignore` — excludes data/checkpoints/tests/docs/UI  
- `.dockerignore` — same for Docker builds  

```bash
gcloud run deploy krushi-infer --source . --region asia-south1 ...
```

Prefer **min-instances=0** so you pay only when traffic hits.

---

## 2. Where cost usually hides

| Cost center | Why it grows | Action |
|---|---|---|
| **Artifact Registry / GCR** | Every Cloud Run `--source` deploy stores a new image | Keep last 2–3 images; delete untagged digests |
| **Cloud Run revisions** | Each deploy keeps old revisions | Keep last 3; delete rest |
| **Cloud Build + GCS** | Build logs/objects in `*_cloudbuild` / `run-sources-*` buckets | 30-day lifecycle delete |
| **Cloud Run min instances** | Idle always-on CPU/RAM | Set `--min-instances=0` |
| **Firebase Functions memory** | Over-provisioned (e.g. 4Gi) | Prefer 512Mi–1Gi if cold start OK |
| **Firebase Hosting versions** | Many preview channels | Delete unused channels |
| **Egress / API calls** | External APIs | Cache; rate limit at gateway |

---

## 3. Automated review + cleanup script

```powershell
# DRY-RUN (safe inventory)
.\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -Region asia-south1

# Delete old Cloud Run revisions (keep 3 latest per service)
.\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -KeepRevisions 3 -Execute
```

Linux:

```bash
chmod +x scripts/cloud_cost_optimizer.sh
./scripts/cloud_cost_optimizer.sh
EXECUTE=1 KEEP_REVISIONS=3 ./scripts/cloud_cost_optimizer.sh
```

**Safety:** Image mass-delete is **not** automatic (easy to break production). Script prints commands; run deletes after review.

---

## 4. Manual cleanup recipes (after dry-run)

### 4.1 Cloud Run revisions

```bash
PROJECT=aikrushimitrav1
REGION=asia-south1
SERVICE=krushi-infer   # or krushi-api-node

gcloud run revisions list --service $SERVICE --region $REGION --project $PROJECT \
  --sort-by='~metadata.creationTimestamp'

# Delete one old revision (never delete the one serving 100% traffic without check)
gcloud run revisions delete REVISION_NAME --region $REGION --project $PROJECT --quiet
```

### 4.2 Container images (Artifact Registry)

```bash
# List repos
gcloud artifacts repositories list --project $PROJECT

# List images
gcloud artifacts docker images list LOCATION-docker.pkg.dev/$PROJECT/REPO --include-tags

# Delete a specific digest (after confirming not live)
gcloud artifacts docker images delete \
  LOCATION-docker.pkg.dev/$PROJECT/REPO/IMAGE@sha256:DIGEST \
  --delete-tags --quiet
```

Legacy GCR:

```bash
gcloud container images list-tags gcr.io/$PROJECT/SERVICE --limit=50
gcloud container images delete gcr.io/$PROJECT/SERVICE@sha256:DIGEST --quiet --force-delete-tags
```

### 4.3 GCS build buckets lifecycle (auto cost control)

Create `deploy/gcs-lifecycle-30d.json`:

```json
{
  "rule": [
    {
      "action": { "type": "Delete" },
      "condition": { "age": 30 }
    }
  ]
}
```

```bash
# Apply to a cloudbuild / run-sources bucket after you identify it
gcloud storage buckets update gs://BUCKET_NAME --lifecycle-file=deploy/gcs-lifecycle-30d.json
```

### 4.4 Firebase Hosting channels

```bash
firebase hosting:channel:list --project aikrushimitrav1
firebase hosting:channel:delete CHANNEL_ID --project aikrushimitrav1
firebase deploy --only hosting --project aikrushimitrav1
```

### 4.5 Budget alert (₹)

```bash
# See docs/DEPLOYMENT_PROCEDURE.md Step 5
gcloud billing budgets create ... --budget-amount=500INR ...
```

---

## 5. Cost optimizer reviewer checklist

Run monthly (or after every release wave):

- [ ] `.\scripts\cloud_cost_optimizer.ps1` dry-run reviewed  
- [ ] Cloud Run services: **min-instances = 0**  
- [ ] Each service: ≤ 3 revisions retained  
- [ ] Artifact Registry / GCR: no large untagged image pile  
- [ ] GCS: lifecycle 30d on build/log buckets  
- [ ] Firebase: only light hosting artifact deployed  
- [ ] Functions memory not over-sized for traffic  
- [ ] Budget alert active  
- [ ] No training datasets or `*.pt` checkpoints uploaded to Firebase/Cloud Functions  
- [ ] Gateway rate limits on (reduces abuse bill)  

### Recommended Cloud Run shape (₹ optimized)

| Service | Memory | Min inst | Ingress | Notes |
|---|---|---|---|---|
| `krushi-infer` | 2–4 Gi | **0** | **internal** | GPU not on Cloud Run; CPU torch only if needed |
| `krushi-api-node` | 512 Mi | **0** | public | Cache hits avoid Python |
| Firebase Hosting | — | — | public | Static only |

---

## 6. What NOT to delete

- Active Cloud Run revision with 100% traffic  
- Secret Manager secrets  
- Production Firestore data  
- The single production container tag you still deploy from  
- Billing account itself  

Always dry-run first; prefer **lifecycle policies** over one-off mass deletes for storage.

---

## 7. Related files

| File | Role |
|---|---|
| `.gcloudignore` | Light Cloud Run source upload |
| `.dockerignore` | Light Docker context |
| `firebase.json` | Hosting + slim functions ignore |
| `scripts/build_firebase_light.ps1` | Minimal Firebase package |
| `scripts/cloud_cost_optimizer.ps1` | Inventory + revision cleanup |
| `docs/DEPLOYMENT_PROCEDURE.md` | Full deploy steps |
| `docs/plans/MWF_DEPLOY_CHECKLIST.md` | MWF secrets / registry |
