# MWF Phase 3 smoke — continuous learning loop (no long GPU train)
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path

Write-Host "=== feedback append ===" -ForegroundColor Cyan
python -c @"
from factory.learning.feedback import append_feedback, feedback_stats
r = append_feedback(query='सोयाबीन खत व्यवस्थापन?', answer='NPK संतुलित', rating=2,
  correction='फुलोरा: 19:19:19 @ 50g/15L; माती परीक्षणानुसार नत्र.', language='mr', source='smoke')
print('id', r['id'])
print('stats', feedback_stats()['total'], feedback_stats()['unused'])
"@

Write-Host "=== delta build ===" -ForegroundColor Cyan
python -c @"
from factory.learning.delta import build_sft_delta
rep = build_sft_delta(min_rows=1, include_gold_sample=20, mark_feedback_used=True)
assert rep['n_records'] >= 1, rep
print('delta', rep['path'], 'n', rep['n_records'])
"@

Write-Host "=== compare (no neural) ===" -ForegroundColor Cyan
python -c @"
from factory.learning.compare import compare_to_production
# compare production to itself when continuous ckpt missing
rep = compare_to_production(candidate_checkpoint='factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt', run_neural=False)
assert rep['ok'], rep
print('compare', rep['recommendation'])
"@

Write-Host "=== rag refresh ===" -ForegroundColor Cyan
python -c @"
from factory.learning.rag_refresh import refresh_rag_indexes
rep = refresh_rag_indexes(rebuild_dense=True)
assert rep['ok'], rep
print('rag actions', rep.get('actions'))
"@

Write-Host "=== continuous workers dry-run ===" -ForegroundColor Cyan
python -c @"
from pathlib import Path
from factory.state import atomic_write_json
root = Path('factory/_p3_smoke')
root.mkdir(parents=True, exist_ok=True)
atomic_write_json(root / 'TASK_DAG.json', {
  'schema_version': 'p3-smoke',
  'tasks': [
    {'id': 'feedback_harvest', 'worker': 'feedback', 'deps': [], 'status': 'PENDING', 'gpu': False, 'max_attempts': 2, 'task_args': {'seed_demo': True}},
    {'id': 'build_sft_delta', 'worker': 'delta', 'deps': [], 'status': 'PENDING', 'gpu': False, 'max_attempts': 2, 'task_args': {'min_rows': 1, 'include_gold_sample': 10}},
    {'id': 'continuous_sft_light', 'worker': 'continuous_sft', 'deps': [], 'status': 'PENDING', 'gpu': True, 'max_attempts': 1, 'task_args': {'steps': 50}},
    {'id': 'compare_to_prod', 'worker': 'compare', 'deps': [], 'status': 'PENDING', 'gpu': False, 'max_attempts': 1, 'task_args': {'run_neural': False}},
    {'id': 'rag_refresh_daily', 'worker': 'rag_refresh', 'deps': [], 'status': 'PENDING', 'gpu': False, 'max_attempts': 1, 'task_args': {}},
  ]
})
print('dag ok')
"@
python -m factory.workers.feedback_worker --task-id feedback_harvest --factory-dir factory/_p3_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "feedback dry-run failed" }
python -m factory.workers.delta_worker --task-id build_sft_delta --factory-dir factory/_p3_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "delta dry-run failed" }
python -m factory.workers.continuous_sft_worker --task-id continuous_sft_light --factory-dir factory/_p3_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "continuous_sft dry-run failed" }
python -m factory.workers.compare_worker --task-id compare_to_prod --factory-dir factory/_p3_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "compare dry-run failed" }
python -m factory.workers.rag_refresh_worker --task-id rag_refresh_daily --factory-dir factory/_p3_smoke --dry-run
if ($LASTEXITCODE -ne 0) { throw "rag dry-run failed" }

Write-Host "=== planner modules ===" -ForegroundColor Cyan
python -c "from factory.planner import WORKER_MODULES, template_path; assert all(k in WORKER_MODULES for k in ('feedback','delta','continuous_sft','compare','rag_refresh')); assert template_path('continuous').exists(); print('ok')"

Write-Host "=== execute feedback+delta+rag (no GPU train) ===" -ForegroundColor Cyan
python -m factory.workers.feedback_worker --task-id feedback_harvest --factory-dir factory/_p3_smoke
if ($LASTEXITCODE -ne 0) { throw "feedback exec failed" }
python -m factory.workers.delta_worker --task-id build_sft_delta --factory-dir factory/_p3_smoke
if ($LASTEXITCODE -ne 0) { throw "delta exec failed" }
python -m factory.workers.rag_refresh_worker --task-id rag_refresh_daily --factory-dir factory/_p3_smoke
if ($LASTEXITCODE -ne 0) { throw "rag exec failed" }
python -m factory.workers.compare_worker --task-id compare_to_prod --factory-dir factory/_p3_smoke
if ($LASTEXITCODE -ne 0) { throw "compare exec failed" }

Write-Host "PHASE 3 SMOKE PASS" -ForegroundColor Green
