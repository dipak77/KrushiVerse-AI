# MWF production deploy checklist (Phase 6)

Use with `docs/DEPLOYMENT_PROCEDURE.md` and `docs/plans/MWF_PHASE6_DEPLOY_PLAN.md`.

## Pre-flight

- [ ] `python -m factory.registry status` → production SFT `ok: true`
- [ ] Checkpoint path exists in image or mounted volume  
- [ ] `configs/config_v3_18M_pro.json` present  
- [ ] `core/tokenizer/v3-8k-gold/tok_8k_unigram.model` present  
- [ ] No `from mini` in `factory/` / `apps/` (CI checks)  
- [ ] `.\scripts\smoke_all.ps1` or CI MWF Smoke green  

## Secrets (GCP Secret Manager)

- [ ] `krushi-internal-key` created  
- [ ] `krushi-admin-secret` created  
- [ ] Never commit secrets; never ship `changeme-*` with `ENV=production`  

## Python infer (private Cloud Run)

```bash
gcloud run deploy krushi-infer \
  --source . \
  --region asia-south1 \
  --memory 4Gi --cpu 2 \
  --set-env-vars "ENV=production,PYTHONPATH=/app,MINI_MODEL_VERSION=production" \
  --set-secrets "INTERNAL_KEY=krushi-internal-key:latest,ADMIN_SECRET=krushi-admin-secret:latest" \
  --ingress internal \
  --no-allow-unauthenticated
```

Service entry: `factory.server_hardened:app` (see `deploy/docker/Dockerfile`).

## Node gateway (public)

- [ ] Same `INTERNAL_KEY` as Python  
- [ ] CORS origins = production domains only  
- [ ] Rate limits enabled  
- [ ] Proxies `/infer` to private Python URL  

## Farmer FastAPI (if exposed)

- [ ] `CORS_ORIGINS` = real domains (not `*`)  
- [ ] Prefer gateway-only public edge (`PUBLIC_VIA_GATEWAY_ONLY=true`)  
- [ ] `MINI_MODEL_VERSION=production`  

## Post-deploy

- [ ] `GET /health` on Python (no model load)  
- [ ] `GET /ready` loads model once  
- [ ] Sample chat via gateway  
- [ ] `POST /api/feedback` works if farmer API deployed  

## Rollback

1. Point `factory/registry` production to previous version (or redeploy previous image)  
2. Redeploy gateway if URL changed  

## Cost / storage hygiene (after each deploy wave)

```powershell
# Dry-run inventory
.\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -Region asia-south1

# Keep last 3 Cloud Run revisions only
.\scripts\cloud_cost_optimizer.ps1 -Project aikrushimitrav1 -KeepRevisions 3 -Execute

# Minimal Firebase package
.\scripts\build_firebase_light.ps1
```

Full guide: `docs/plans/MWF_CLOUD_COST_OPTIMIZER.md`  
Light ignores: `.gcloudignore`, `.dockerignore`, `firebase.json` functions ignore  

## Do not upload to Firebase / Functions

- `data/`, `*.pt`, `factory/checkpoints/`, `venv/`, `node_modules/`, training corpora
