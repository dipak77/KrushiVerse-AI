param (
    [ValidateSet("benchmark", "explore", "dashboard")]
    [string]$Mode = "explore"
)

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$PythonExe = Join-Path $RepoRoot "venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "==========================================================" -ForegroundColor Green
Write-Host "KrushiVerse-AI -- QA Evaluation Tool and Model Explorer" -ForegroundColor Green
Write-Host "Using Python: $PythonExe" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Green

if ($Mode -eq "benchmark") {
    Write-Host "`nRunning 30-Query Neural Model Benchmark Suite..." -ForegroundColor Yellow
    & $PythonExe "factory/eval_bulk30_neural.py"
}
elseif ($Mode -eq "explore") {
    Write-Host "`nExploring Model Locally with Agronomic Queries..." -ForegroundColor Yellow
    & $PythonExe "scripts/explore_model_local.py"
}
elseif ($Mode -eq "dashboard") {
    Write-Host "`nStarting QA Evaluation Web Dashboard on http://127.0.0.1:8002 ..." -ForegroundColor Yellow
    & $PythonExe -m uvicorn factory.eval.app:app --host 127.0.0.1 --port 8002 --reload
}
