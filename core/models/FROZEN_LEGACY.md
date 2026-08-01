# Frozen legacy model lines (Phase 0)

**Status:** FROZEN — do not train new production weights into these folders.

| Line | Path | Notes |
|---|---|---|
| v0.3-instruct | `core/models/v0.3-instruct/` | Archive |
| v0.4-agri-qa | `core/models/v0.4-agri-qa/` | Archive (old default serve) |
| v0.5-quant | `core/models/v0.5-quant/` | Archive |
| v0.6-base | `core/models/v0.6-base/` | Archive |
| serve packages | `core/models/serve/` | Archive bundles |

## Canonical production path (use this)

| Field | Value |
|---|---|
| Family | `kv-agri-18m` |
| Architecture | `core/models/v3_18M_pro.py` |
| Builder | `factory/` |
| Checkpoints | `factory/checkpoints/v3_18M_pro*` |
| Registry | `factory/registry/MODEL_REGISTRY.json` |
| Config | `configs/config_v3_18M_pro.json` |

These legacy folders may be used for **read-only** regression tests only.
