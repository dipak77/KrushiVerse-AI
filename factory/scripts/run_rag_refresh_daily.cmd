@echo off
REM MWF Phase 3 — daily RAG refresh (no weight training)
cd /d "%~dp0\..\.."
set PYTHONPATH=%CD%
if exist "venv\Scripts\python.exe" (
  set PY=venv\Scripts\python.exe
) else (
  set PY=python
)

echo [MWF-P3] RAG refresh
%PY% -c "from factory.learning.rag_refresh import refresh_rag_indexes; import json; print(json.dumps(refresh_rag_indexes(), indent=2))"
