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

Write-Host "PHASE 7 WAVE A SMOKE PASS" -ForegroundColor Green
