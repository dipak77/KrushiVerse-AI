# MWF Phase 1 smoke checks — run from repo root
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path

Write-Host "=== mini shim ===" -ForegroundColor Cyan
python -c "from mini.models.v3_18M_pro import build_18M_pro_model; print('ok')"

Write-Host "=== factory train imports ===" -ForegroundColor Cyan
python -c "from factory.pretrain_18M_pro import Pretrainer18MPro; from factory.sft_18M_pro import SFTTrainer18MPro; print('ok')"

Write-Host "=== configs ===" -ForegroundColor Cyan
python -c "from pathlib import Path; assert Path('configs/config_v3_18M_pro.json').exists(); print('ok')"

Write-Host "=== registry ===" -ForegroundColor Cyan
python -m factory.registry status
python -m factory.registry resolve --stage sft

Write-Host "=== app defaults ===" -ForegroundColor Cyan
python -c "from apps.farmer_client_app.config import settings; assert settings.MINI_MODEL_VERSION=='production'; print(settings.MINI_MODEL_VERSION, settings.MINI_MODEL_STAGE)"

Write-Host "=== health labels ===" -ForegroundColor Cyan
python -c "from apps.farmer_client_app.main import api_health; h=api_health(); assert h.get('model_family')=='kv-agri-18m'; print(h.get('local_model'))"

Write-Host "PHASE 1 SMOKE PASS" -ForegroundColor Green
