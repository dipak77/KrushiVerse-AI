"""RAG / knowledge index refresh without weight training (MWF Phase 3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATE_DIR = REPO_ROOT / "factory" / "state"
# Dense index cache is owned by apps.farmer_client_app.config (settings.CACHE_DIR).
try:
    from apps.farmer_client_app.config import settings as _app_settings
    CACHE_DIR = Path(_app_settings.CACHE_DIR)
except Exception:
    CACHE_DIR = REPO_ROOT / "apps" / ".cache"


def refresh_rag_indexes(*, rebuild_dense: bool = True) -> dict[str, Any]:
    """Rebuild or touch local dense index / report KB load status.

    Safe to run daily. Does not train model weights.
    """
    report: dict[str, Any] = {
        "ok": True,
        "created_at": utc_now(),
        "actions": [],
        "errors": [],
    }

    # 1) Ensure data lake gold paths exist
    gold = REPO_ROOT / "data" / "lake" / "gold"
    report["gold_exists"] = gold.exists()
    report["actions"].append("checked_gold_dir")

    # 2) Optional dense index rebuild via app embeddings if available
    if rebuild_dense:
        try:
            from apps.farmer_client_app.knowledge.embeddings import embedding_provider
            from apps.farmer_client_app.knowledge.dataset_loader import kb_loader

            # Touch KB loader to refresh in-memory catalogs
            _ = kb_loader.crops_and_diseases
            info = embedding_provider.info() if hasattr(embedding_provider, "info") else {}
            report["embeddings"] = info
            report["actions"].append("refreshed_kb_loader")

            # Invalidate local dense cache marker so next query rebuilds
            meta = CACHE_DIR / "dense_index_meta.json"
            if meta.exists():
                meta.unlink()
                report["actions"].append("invalidated_dense_index_meta")
            npz = CACHE_DIR / "dense_index.npz"
            if npz.exists():
                # keep file but stamp invalidation
                stamp = CACHE_DIR / "dense_index.stale"
                stamp.write_text(utc_now(), encoding="utf-8")
                report["actions"].append("marked_dense_index_stale")
        except Exception as exc:
            report["errors"].append(str(exc))
            report["actions"].append("embedding_refresh_skipped")

    # 3) Write latest status
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    report["ok"] = len(report["errors"]) == 0 or "embedding_refresh_skipped" in report["actions"]
    # still ok if only optional embedding path failed
    if report["errors"] and not gold.exists():
        report["ok"] = False
    else:
        report["ok"] = True

    atomic_write_json(STATE_DIR / "rag_refresh_latest.json", report)
    return report
