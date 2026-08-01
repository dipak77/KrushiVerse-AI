@echo off
REM MWF Phase 3 — weekly continuous learning loop (feedback → delta → SFT → compare)
cd /d "%~dp0\..\.."
set PYTHONPATH=%CD%
if exist "venv\Scripts\python.exe" (
  set PY=venv\Scripts\python.exe
) else (
  set PY=python
)

echo [MWF-P3] Init continuous DAG
%PY% -m factory.planner init --template continuous --overwrite --factory-dir factory
echo [MWF-P3] Run continuous loop (execute)
%PY% -m factory.planner run --execute --auto --interval 15 --factory-dir factory --max-cpu-workers 2
echo [MWF-P3] Registry status
%PY% -m factory.registry status
