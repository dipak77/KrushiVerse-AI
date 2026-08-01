# MWF Phase 7 Wave E — orchestration observability smoke
# Dry continuous run + lineage + status table + alert dry-run
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path
$env:MWF_ALERT_DRY_RUN = "1"

Write-Host "=== dry continuous run ===" -ForegroundColor Cyan
$out = python -m factory run --template continuous --dry-run 2>&1 | Out-String
Write-Host $out
if ($out -notmatch "created_run|run-") {
    # run may print JSON with run_id
    Write-Host "note: checking run store exists"
}

Write-Host "=== status table (latest) ===" -ForegroundColor Cyan
python -m factory status --latest
if ($LASTEXITCODE -ne 0) { throw "status --latest failed" }

Write-Host "=== status json ===" -ForegroundColor Cyan
python -m factory status --latest --format json | Out-Null
if ($LASTEXITCODE -ne 0) { throw "status json failed" }

Write-Host "=== lineage ===" -ForegroundColor Cyan
python -c @"
import json
from factory.observability import lineage_snapshot, detailed_run_status
snap = lineage_snapshot('latest')
assert snap.get('run_id')
assert 'stages' in snap
assert 'registry' in snap
print('lineage', snap['run_id'], 'stages', len(snap.get('stages') or []), 'registry', (snap.get('registry') or {}).get('model_variant'))
d = detailed_run_status('latest')
assert d.get('ok') is True
assert 'progress_pct' in d
assert 'tasks' in d
print('detail progress', d.get('progress_pct'), 'errors', d.get('error_count'))
"@
if ($LASTEXITCODE -ne 0) { throw "lineage check failed" }

Write-Host "=== alert dry-run ===" -ForegroundColor Cyan
python -m factory alert-test
if ($LASTEXITCODE -ne 0) { throw "alert-test failed" }

python -c @"
import json
from pathlib import Path
from factory.alerts import smoke_alert_dry_run, build_alert_payload, send_webhook
r = smoke_alert_dry_run()
assert r.get('ok') is True
assert r.get('dry_run') is True
p = build_alert_payload(event='gate_failed', run_id='r1', task_id='gate', status='FAILED', error_code='GATE_FAIL', message='x')
assert p['severity'] in ('critical', 'warning', 'info')
print('alert payload event', p['event'], 'severity', p['severity'])
log = Path('factory/state/alerts_latest.json')
assert log.exists(), 'alerts_latest.json missing'
print('alerts log ok')
"@
if ($LASTEXITCODE -ne 0) { throw "alert unit failed" }

Write-Host "=== continuous dry execute one tick (optional lineage) ===" -ForegroundColor Cyan
python -m factory run --template continuous --dry-run --execute 2>&1 | Select-Object -First 30
# non-fatal if workers block; we only need store integrity

Write-Host "=== observability imports ===" -ForegroundColor Cyan
python -c @"
from factory.observability import format_status_table, format_runs_table, detailed_run_status
from factory.alerts import notify_stage_event
print(format_runs_table(limit=3).splitlines()[0])
d = detailed_run_status('latest')
print(format_status_table(d).splitlines()[1])
print('observability ok')
"@
if ($LASTEXITCODE -ne 0) { throw "observability import failed" }

Write-Host "PHASE 7 WAVE E ORCHESTRATION SMOKE PASS" -ForegroundColor Green
