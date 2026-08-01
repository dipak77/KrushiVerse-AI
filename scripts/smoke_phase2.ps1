# MWF Phase 2 smoke checks — run from repo root
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path

Write-Host "=== worker modules ===" -ForegroundColor Cyan
python -c "from factory.planner import WORKER_MODULES; assert all(k in WORKER_MODULES for k in ('register','gate','promote')); print('ok')"

Write-Host "=== DAG template lineage ===" -ForegroundColor Cyan
python -c "import json; from pathlib import Path; ids=[t['id'] for t in json.loads(Path('factory/TASK_DAG.template.v3_18M_pro.json').read_text(encoding='utf-8-sig'))['tasks']]; assert 'register_v3_candidate' in ids and 'gate_v3_candidate' in ids and 'promote_v3_production' in ids; print('ok')"

Write-Host "=== retry / max_attempts ===" -ForegroundColor Cyan
python -c @"
from pathlib import Path
from factory.state import TaskStore, atomic_write_json
root = Path('factory/_p2_phase_smoke')
root.mkdir(parents=True, exist_ok=True)
atomic_write_json(root / 'TASK_DAG.json', {
  'schema_version': 'p2-smoke',
  'tasks': [
    {'id': 'retry_demo', 'worker': 'data', 'deps': [], 'status': 'FAILED', 'attempts': 1, 'max_attempts': 3, 'finished_at': '2000-01-01T00:00:00Z', 'gpu': False, 'priority': 1, 'task_args': {}},
    {'id': 'exhausted_demo', 'worker': 'data', 'deps': [], 'status': 'FAILED', 'attempts': 2, 'max_attempts': 2, 'finished_at': '2000-01-01T00:00:00Z', 'gpu': False, 'priority': 1, 'task_args': {}},
  ]
})
store = TaskStore(root)
ids = [t['id'] for t in store.ready_tasks()]
assert 'retry_demo' in ids and 'exhausted_demo' not in ids
print('ok', ids)
"@

Write-Host "=== manifest + verify ===" -ForegroundColor Cyan
python -c "from factory.manifest import verify_config_tokenizer, write_checkpoint_manifest; assert verify_config_tokenizer()['ok']; write_checkpoint_manifest('factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt', stage='sft', version='3.0.0'); print('ok')"

Write-Host "=== dry-run register/gate/promote ===" -ForegroundColor Cyan
python -c @"
from pathlib import Path
from factory.state import atomic_write_json
root = Path('factory/_p2_phase_smoke')
atomic_write_json(root / 'TASK_DAG.json', {
  'schema_version': 'p2-smoke',
  'tasks': [
    {'id': 'register_v3_candidate', 'worker': 'register', 'deps': [], 'status': 'PENDING', 'gpu': False, 'priority': 15, 'max_attempts': 2, 'task_args': {'version': '3.0.0', 'copy_weights': False}},
    {'id': 'gate_v3_candidate', 'worker': 'gate', 'deps': ['register_v3_candidate'], 'status': 'PENDING', 'gpu': False, 'priority': 12, 'max_attempts': 2, 'task_args': {'version': '3.0.0'}},
    {'id': 'promote_v3_production', 'worker': 'promote', 'deps': ['gate_v3_candidate'], 'status': 'PENDING', 'gpu': False, 'priority': 5, 'max_attempts': 1, 'task_args': {'version': '3.0.0', 'auto_promote': False}},
  ]
})
print('dag ready')
"@
python -m factory.workers.register_worker --task-id register_v3_candidate --factory-dir factory/_p2_phase_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "register dry-run failed" }
python -m factory.workers.gate_worker --task-id gate_v3_candidate --factory-dir factory/_p2_phase_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "gate dry-run failed" }
python -m factory.workers.promote_worker --task-id promote_v3_production --factory-dir factory/_p2_phase_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "promote dry-run failed" }

Write-Host "=== pretrain overfit guard present ===" -ForegroundColor Cyan
python -c "from pathlib import Path; t=Path('factory/pretrain_18M_pro.py').read_text(encoding='utf-8'); assert 'abort_overfit_early_collapse' in t; print('ok')"

Write-Host "PHASE 2 SMOKE PASS" -ForegroundColor Green
