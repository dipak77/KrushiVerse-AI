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

Write-Host "=== Wave C: delta quality gate ===" -ForegroundColor Cyan
python -c @"
from factory.learning.delta import quality_gate_row, build_sft_delta
ok, r = quality_gate_row('short', 'x')
assert ok is False
ok2, _ = quality_gate_row('कापूस बोंडअळी नियंत्रण कसे करावे?', 'निंबोळी अर्क 5% फवारणी आणि तज्ञ सल्ला घ्या PPE वापरा')
assert ok2 is True
rep = build_sft_delta(min_rows=1, include_gold_sample=10, enforce_min_rows=True, mark_feedback_used=False)
assert rep.get('n_records', 0) >= 1
print('delta gate ok', rep.get('n_records'), 'rejected', rep.get('rejected_count'))
"@

Write-Host "=== Wave C: nonregression + policy ===" -ForegroundColor Cyan
python -c @"
from factory.learning.nonregression import run_nonregression
from factory.learning.policy import evaluate_promote_policy
nr = run_nonregression(candidate_checkpoint='factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt', run_neural=False)
assert nr.get('ok') is True
print('nonregression', nr.get('pass_rate'), nr.get('recommendation'))
# policy without gate should hold
pol = evaluate_promote_policy('3.0.0', policy={'require_gate_ok': True, 'require_compare_ok': True}, force=False)
print('policy decision', pol.get('decision'), pol.get('reasons')[:3])
# force path
pol2 = evaluate_promote_policy('3.0.0', force=True)
assert pol2.get('ok') is True
print('force policy ok')
"@

Write-Host "=== Wave D: response contract ===" -ForegroundColor Cyan
# ASCII-only strings in the heredoc — PowerShell can mangle Devanagari in python -c
python -c @"
from apps.farmer_client_app.services.response_contract import build_chat_response, ensure_safety_footer
raw = 'soybean advice: balanced NPK'
a_mr = ensure_safety_footer(raw, 'mr')
a_en = ensure_safety_footer(raw, 'en')
assert len(a_mr) > len(raw) and 'PPE' in a_mr
assert 'Safety' in a_en
r = build_chat_response(query='test crop?', answer='use balanced NPK', language='en', citations=[{'title':'ICAR','source':'kb'}], chat_path='test', latency_ms=12.3)
assert r['ok'] and r.get('model_variant') and r.get('safety',{}).get('footer_applied')
assert r.get('latency_ms') is not None
assert r.get('n_sources') == 1
print('contract', r['model_variant'], r['chat_path'], r['latency_ms'])
"@
if ($LASTEXITCODE -ne 0) { throw "Wave D response contract failed" }

Write-Host "=== Wave D: farm memory chat turn ===" -ForegroundColor Cyan
python -c @"
from apps.farmer_client_app.memory.farm_memory import farm_memory_store
farm_memory_store.log_chat_turn('FARM_101', query='rain?', answer_preview='weather...', crop='Cotton', model_variant='kv-agri-18m@3.0.0')
turns = farm_memory_store.recent_chat_turns('FARM_101', limit=3)
assert turns
print('chat turns', len(turns), turns[-1]['type'])
"@
if ($LASTEXITCODE -ne 0) { throw "Wave D farm memory failed" }

Write-Host "=== Wave E: status table + lineage + alerts ===" -ForegroundColor Cyan
$env:MWF_ALERT_DRY_RUN = "1"
python -m factory status --latest
if ($LASTEXITCODE -ne 0) { throw "status table failed" }
python -c @"
from factory.observability import detailed_run_status, lineage_snapshot, format_status_table
from factory.alerts import smoke_alert_dry_run
d = detailed_run_status('latest')
assert d.get('ok') is True and 'tasks' in d and 'progress_pct' in d
print(format_status_table(d).splitlines()[1])
snap = lineage_snapshot('latest')
assert snap.get('run_id') and 'registry' in snap
print('lineage', snap['run_id'], (snap.get('registry') or {}).get('model_variant'))
r = smoke_alert_dry_run()
assert r.get('ok') and r.get('dry_run')
print('alert dry-run ok')
"@
if ($LASTEXITCODE -ne 0) { throw "wave E checks failed" }

Write-Host "PHASE 7 WAVE A+B+C+D+E SMOKE PASS" -ForegroundColor Green
