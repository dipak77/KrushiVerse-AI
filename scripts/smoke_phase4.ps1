# MWF Phase 4 smoke — product alignment checks
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path

Write-Host "=== CORS not wildcard by default ===" -ForegroundColor Cyan
python -c @"
from apps.farmer_client_app.config import settings
assert '*' not in settings.CORS_ORIGINS, settings.CORS_ORIGINS
assert settings.CORS_ALLOW_CREDENTIALS is False or '*' not in settings.CORS_ORIGINS
print('cors', settings.CORS_ORIGINS[:3], '...')
"@

Write-Host "=== no chemical hardcode rewrite ===" -ForegroundColor Cyan
python -c @"
from pathlib import Path
t = Path('apps/farmer_client_app/llm/generator.py').read_text(encoding='utf-8')
assert 'स्ट्रेप्टोसायक्लीन' not in t
assert 'never rewrite' in t or 'Phase 4' in t
print('generator hardcode removed')
"@

Write-Host "=== vision honest labels ===" -ForegroundColor Cyan
python -c @"
from apps.farmer_client_app.vision.disease_classifier import vision_classifier, CropVisionClassifier
assert CropVisionClassifier.MODE == 'keyword_heuristic'
assert CropVisionClassifier.MODEL_LABEL
r = vision_classifier.diagnose_image(query='कापूस बोंडअळी', crop_hint='Cotton')
assert r.get('is_neural_cv') is False
assert r.get('vision_mode') == 'keyword_heuristic'
assert r.get('confidence_score', 1) < 0.9 or r.get('match_reason')
print('vision', r.get('vision_model'), 'score', r.get('confidence_score'))
"@

Write-Host "=== health security block ===" -ForegroundColor Cyan
python -c @"
from apps.farmer_client_app.main import api_health
h = api_health()
assert 'security' in h
assert h['security']['vision_mode'] == 'keyword_heuristic'
print('health ok')
"@

Write-Host "=== docs present ===" -ForegroundColor Cyan
python -c @"
from pathlib import Path
for p in [
  'docs/plans/MWF_LAYOUT.md',
  'docs/plans/MWF_WORKER_CONSOLIDATION.md',
  'docs/plans/MWF_DECISION_LOCK.md',
  'docs/plans/MWF_PHASE_TRACKING.md',
]:
    assert Path(p).exists(), p
print('docs ok')
"@

Write-Host "PHASE 4 SMOKE PASS" -ForegroundColor Green
