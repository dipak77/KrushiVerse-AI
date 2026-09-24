# Model and dataset versioning

`configs/model_versions.json` is the committed source of truth for supported model configurations. It records only portable facts: the model ID, configuration, code entry point, and expected local artifact roots. It deliberately does not claim a local checkpoint is present.

Use the catalog command to inspect the current machine:

```powershell
python -m factory.data_ops.cli catalog
```

The command reports configuration availability and local-only checkpoint files without adding them to Git. Checkpoint promotion and deletion remain separate operations; always preview checkpoint GC before applying it.

## Dataset retention

The lake is divided into raw, processed, canonical train/validation/test splits, gold data, reports, and manifests. Canonical and raw files are never candidates for automatic retention.

Only files with an explicit version suffix such as `advisory_v3.jsonl` or `advisory_20260726.jsonl` qualify. The policy keeps the two newest files in each exact dataset family. Preview first:

```powershell
python -m factory.data_ops.cli dataset-retention --keep 2
```

Apply only after reviewing the emitted paths:

```powershell
python -m factory.data_ops.cli dataset-retention --keep 2 --apply
```

This makes destructive scope explicit and prevents a generic cleanup run from removing raw sources, canonical splits, or unversioned gold datasets.

## Corpus honesty

Every lake record carries `acquisition_mode` (`live_api`, `published_document`, `curated_static`, `synthetic`) and a `disclaimer`/`authority` field.
Synthetic seeds are marked `synthetic_seed=True` and require `okf_registry/approved_synthetic.json` approval before training; they never masquerade as live. See `core/lake/providers/base.py` for mode definitions and `core/lake/autonomous_discovery.py` for labeling.
