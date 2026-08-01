# MWF Phase 7 Wave A — run isolation + CLI smoke
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path

Write-Host "=== create continuous dry run ===" -ForegroundColor Cyan
$out = python -m factory run --template continuous --dry-run 2>&1 | Out-String
Write-Host $out
if ($out -notmatch "created_run") { throw "expected created_run in output" }

Write-Host "=== status latest ===" -ForegroundColor Cyan
python -m factory status --latest
if ($LASTEXITCODE -ne 0) { throw "status failed" }

Write-Host "=== list-runs ===" -ForegroundColor Cyan
python -m factory list-runs --limit 5
if ($LASTEXITCODE -ne 0) { throw "list-runs failed" }

Write-Host "=== logs ===" -ForegroundColor Cyan
python -m factory logs --tail 10
if ($LASTEXITCODE -ne 0) { throw "logs failed" }

Write-Host "=== second isolated run (no clobber) ===" -ForegroundColor Cyan
python -m factory run --template continuous --dry-run | Out-Null
$n = (Get-ChildItem factory\runs -Directory | Measure-Object).Count
if ($n -lt 2) { throw "expected >=2 run dirs, got $n" }
Write-Host "run dirs: $n"

Write-Host "=== stage contract helper ===" -ForegroundColor Cyan
python -c @"
from factory.run_store import create_run, write_stage_result, run_dir, summarize_run
from factory.planner import template_path
meta = create_run(template_path=template_path('continuous'), template_name='continuous')
rid = meta['run_id']
rd = run_dir(rid)
p = write_stage_result(rd, 'demo_task', ok=True, worker='demo', message='ok', artifacts=['a'], metrics={'x':1}, dry_run=True)
assert p.exists()
print('stage', p)
print('summary', summarize_run(rid)['run_id'])
"@

Write-Host "=== registry still works ===" -ForegroundColor Cyan
python -m factory registry
if ($LASTEXITCODE -ne 0) { throw "registry failed" }

Write-Host "=== Wave B: worker catalog ===" -ForegroundColor Cyan
python -m factory workers
if ($LASTEXITCODE -ne 0) { throw "workers catalog failed" }

Write-Host "=== Wave B: idempotent skip ===" -ForegroundColor Cyan
python -c @"
from factory.run_store import create_run, run_dir
from factory.planner import template_path
from factory.state import TaskStore, utc_now
from factory.workers.base_worker import FactoryWorker
from pathlib import Path

meta = create_run(template_path=template_path('continuous'), template_name='continuous')
rid = meta['run_id']
rd = run_dir(rid)
store = TaskStore(rd)
# mark feedback_harvest COMPLETED
def m(t):
    t['status']='COMPLETED'
    t['artifacts']=['x']
    t['metrics']={'seed':1}
    t['finished_at']=utc_now()
store.update_task('feedback_harvest', m)

class _T(FactoryWorker):
    needs_gpu=False
    def execute(self, *, dry_run):
        raise RuntimeError('should not run')

code = _T('feedback_harvest', factory_dir=rd).run(dry_run=True)
assert code == 0, code
stage = rd / 'stages' / 'feedback_harvest.json'
assert stage.exists()
import json
data=json.loads(stage.read_text(encoding='utf-8'))
assert data.get('status') in ('SKIPPED','COMPLETED') or data.get('metrics',{}).get('skipped') or 'Idempotent' in (data.get('message') or '')
print('idempotent ok', data.get('status'), data.get('message'))
"@

Write-Host "=== Wave B: BLOCKED stub path ===" -ForegroundColor Cyan
python -c @"
from factory.workers.contracts import WorkerResultV2, WorkerReadiness
r = WorkerResultV2.blocked('not implemented', readiness=WorkerReadiness.STUB.value)
assert r.status == 'BLOCKED' and r.ok is False
print('blocked contract ok')
"@

Write-Host "PHASE 7 WAVE A+B SMOKE PASS" -ForegroundColor Green
