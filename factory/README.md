# KrushiVerseAI v3 autonomous factory (MWF builder)

**Phase 0 lock:** this package is the **only** autonomous stage-wise model
builder. Shared libraries live in `core/` (formerly `mini`). Official
production weights are pointed by `factory/registry/MODEL_REGISTRY.json`
(`kv-agri-18m@production`).

- Decision lock: [`docs/plans/MWF_DECISION_LOCK.md`](../docs/plans/MWF_DECISION_LOCK.md)
- Phase tracking: [`docs/plans/MWF_PHASE_TRACKING.md`](../docs/plans/MWF_PHASE_TRACKING.md)
- This package role: [`factory/CANONICAL.md`](CANONICAL.md)

```powershell
python -m factory.registry status
python -m factory.registry resolve --stage sft
python -m factory.planner init --template v3_18m_pro
python -m factory.planner run --dry-run

# Phase 3 continuous learning loop
python -m factory.planner init --template continuous --overwrite
python -m factory.planner run --dry-run
# Weekly (GPU): factory\scripts\run_continuous_weekly.cmd
# Daily RAG only: factory\scripts\run_rag_refresh_daily.cmd
```

This package uses `core` for model/tokenizer/lake code (a `mini` import shim
remains for older call sites). It does not create a second training stack under
`core/models/v0.x`.

The first executable slice is deliberately limited to the capabilities that
already exist and are v2-compatible:

```text
data_v2 ─┬─> token_v2_8k ─> pretrain_10k (one reserved GPU lane)
         └─> kg_v2
```

The remaining plan tasks are present as `BLOCKED` in the generated runtime DAG
with an explicit reason. This prevents an unattended run from executing the old
v1 SFT, quant, or deploy paths against the v2 model by mistake.

## Start safely

Initialize a local runtime DAG (it is ignored by Git):

```powershell
python -m factory.planner init
python -m factory.planner status
```

Preview ready work without launching it:

```powershell
python -m factory.planner run
```

Run the first data stage only after checking your source registry and available
disk/network access. `--execute` is intentionally required for all writes and
worker launches:

```powershell
python -m factory.planner run --auto --execute --max-cpu-workers 2
```

Run the monitor in another terminal:

```powershell
python -m factory.monitor --interval 30
```

Open the live dashboard after the monitor has written its first status file:

```powershell
streamlit run factory/dashboard.py
```

`factory/STATUS.json` contains task state, heartbeats, CPU/RAM information, and
the GPU lock holder. GPU work is not started unless CUDA is available and at
least 3GB of free VRAM is reported; the lock is held from the planner reservation
until the worker finishes or fails.

For a Windows background run that survives the terminal, use the included
`run_planner.cmd` and `run_monitor.cmd` with Windows Task Scheduler.

The scheduled `run_status_report.cmd` appends a concise workflow and pretrain
percentage line to `factory/status.log`. To watch it in a terminal:

```powershell
Get-Content factory\status.log -Wait
```
