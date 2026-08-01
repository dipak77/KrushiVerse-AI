# Phase 6 — Deploy readiness & CI (plan)

**Status:** Started  
**Depends on:** Phases 0–5 (MWF factory + continuous learning + cleanup)

## Goal

Make production deploy **repeatable and safe** without requiring a live GCP deploy in this session:

1. Secrets / ENV contract documented and fail-closed  
2. Docker / Cloud Run path aligned with MWF (registry + hardened server)  
3. CI runs CPU smoke (p1–p4) on PR  
4. Optional later: real neural CV, full Cloud Run push  

## Tasks

| ID | Task | Status |
|---|---|---|
| P6-01 | Finish P5-05: production code uses `core.*` not `mini.*` | ✅ |
| P6-02 | GitHub Actions CI smoke workflow | ✅ |
| P6-03 | MWF deploy checklist (secrets, CORS, gateway, registry) | ✅ |
| P6-04 | Dockerfile notes for MWF (PYTHONPATH, ENV) | ✅ |
| P6-05 | Live `gcloud run deploy` | ⬜ operator (needs GCP project access) |
| P6-06 | Neural CV model (optional product) | ⬜ future |

## Production topology (target)

```text
Internet
   → Node gateway (apps/krushiverse_chat_app or deploy/gateway)
        CORS locked, rate limit, App Check
   → Python krushi-infer (factory.server_hardened)
        INTERNAL_KEY / ADMIN_SECRET from Secret Manager
        ENV=production
        loads factory.registry production SFT
```

## ENV contract

| Variable | Service | Required in prod |
|---|---|---|
| `ENV=production` | Python hardened | Yes (blocks changeme secrets) |
| `INTERNAL_KEY` | Node + Python | Yes |
| `ADMIN_SECRET` | Python | Yes |
| `CORS_ORIGINS` | Farmer API / Node | Yes (real domains) |
| `MINI_MODEL_VERSION=production` | Farmer API | Recommended |
| `PORT` | Cloud Run | Set by platform |

## Operator deploy steps

See also `docs/DEPLOYMENT_PROCEDURE.md` (v8.1). MWF deltas:

1. Ensure `factory/registry/MODEL_REGISTRY.json` production points at shipped weights  
2. Bake or mount SFT checkpoint at path in registry (or update registry to GCS path later)  
3. Deploy **hardened** service: `factory.server_hardened:app`  
4. Deploy Node gateway with same `INTERNAL_KEY`  
5. Never expose Python with public ingress + default secrets  

## CI

`.github/workflows/mwf-smoke.yml` runs `scripts/smoke_phase1.ps1` … `smoke_phase4` logic via Python equivalents on Linux.

## Exit criteria

| Criterion | Met? |
|---|---|
| No `from mini` in factory/apps production code | ✅ |
| CI workflow file present | ✅ |
| Deploy checklist documents MWF secrets | ✅ |
| Live Cloud Run | Operator-owned |
