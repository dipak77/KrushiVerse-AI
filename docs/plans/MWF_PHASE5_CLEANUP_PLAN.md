# Phase 5 — Cleanup & operate plan

**Status:** In progress (P5-01…P5-04 done; P5-05 optional)  
**Depends on:** Phases 0–4 complete  

## Why this phase

MWF 0–4 landed a lot of code, temp smoke dirs, and mixed untracked files. Phase 5 makes the repo **committable**, **ignores runtime junk**, and defines the **operate** mode before optional Phase 6 (deploy / real CV).

## Scope

### In scope
- Gitignore for `factory/_p*_smoke`, large `corpus.txt`, weight artifacts  
- Delete local smoke factory trees  
- Phase-wise git commits for MWF work  
- `scripts/smoke_all.ps1`  
- Short operate runbook in tracking  

### Out of scope (later)
- Full rewrite of all remaining `from mini` imports (shim is enough)  
- Cloud Run production deploy  
- Real neural leaf CV model  
- Deleting `apps/.../workers` or `core/workers` wholesale without audit  

## Tasks

| ID | Task | Done when |
|---|---|---|
| P5-01 | Update `.gitignore` | Smoke dirs + corpora ignored |
| P5-02 | Remove smoke dirs | No `factory/_p*_smoke` on disk |
| P5-03 | Phase-wise commits | Clean `git log` messages for P0–P5 |
| P5-04 | `smoke_all.ps1` | One command runs p1–p4 |
| P5-05 | Optional mini import prune | Fewer direct mini imports outside shim |
| P5-06 | Operate runbook | Documented in tracking |

## Next after Phase 5 (Phase 6 sketch)

1. Cloud Run: gateway + hardened infer with real secrets  
2. Neural CV or explicit product copy that vision is heuristic-only (already labeled)  
3. CI: run `smoke_all.ps1` (CPU-only path) on PR  

## Commit strategy (phase-wise)

1. `docs(mwf-p0): decision lock and freeze markers`  
2. `feat(mwf-p1): mini shim, configs, registry, production serve`  
3. `feat(mwf-p2): lineage retries, manifests, register/gate/promote`  
4. `feat(mwf-p3): continuous learning loop`  
5. `feat(mwf-p4): product security and honest vision`  
6. `chore(mwf-p5): cleanup gitignore and smoke harness`  
