"""Run-scoped artifact paths for the continuous learning DAG (R3/F08).

Every candidate-training run writes to ``factory/checkpoints/
v3_18M_pro_continuous_<run_tag>/`` and downstream workers (compare, register,
gate) resolve the SAME directory from the run ID instead of globbing for the
newest file across runs. Implicit newest-file selection could evaluate or
register another run's weights; the legacy shared
``v3_18M_pro_continuous/`` (no run suffix) path is refused outright.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

REPO = Path(__file__).resolve().parent.parent.parent
CHECKPOINTS_ROOT = REPO / "factory" / "checkpoints"

LEGACY_SHARED_CANDIDATE = (
    "factory/checkpoints/v3_18M_pro_continuous/checkpoint_sft_final.pt"
)


def sanitize_run_tag(run_id: str | None) -> str:
    """Filesystem-safe run tag; 'adhoc' only when no run identity exists."""
    return (run_id or "adhoc").replace("/", "_").replace("\\", "_")


def effective_run_id(run_id: str | None, factory_dir: str | Path | None) -> str | None:
    """Best-effort run identity: explicit arg, else factory/runs/<id> layout."""
    if run_id:
        return run_id
    try:
        d = Path(factory_dir) if factory_dir else None
        if d is not None and d.parent.name == "runs" and d.name:
            return d.name
    except Exception:
        pass
    return None


def continuous_run_dir(run_id: str | None) -> Path:
    """Run-local candidate directory for a training run."""
    return CHECKPOINTS_ROOT / f"v3_18M_pro_continuous_{sanitize_run_tag(run_id)}"


def continuous_candidate_path(run_id: str | None) -> Path:
    """Expected final-checkpoint path for a training run."""
    return continuous_run_dir(run_id) / "checkpoint_sft_final.pt"


def candidate_manifest_path(factory_dir: str | Path) -> Path:
    return Path(factory_dir) / "stages" / "candidate_manifest.json"


def load_candidate_manifest(factory_dir: str | Path, run_id: str | None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Load and verify the training-selected candidate manifest for one run."""
    expected_run = effective_run_id(run_id, factory_dir)
    if not expected_run:
        return None, {"error": "candidate run_id is required; refusing unscoped artifact discovery"}
    path = candidate_manifest_path(factory_dir)
    if not path.exists():
        return None, {"error": f"candidate manifest missing for run_id={expected_run}: {path}"}
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, {"error": f"candidate manifest is unreadable: {exc}"}
    if not isinstance(manifest, dict) or manifest.get("schema") != "candidate-manifest/1":
        return None, {"error": "candidate manifest schema is missing or unsupported"}
    if str(manifest.get("run_id") or "") != str(expected_run):
        return None, {"error": f"candidate manifest run mismatch: {manifest.get('run_id')} != {expected_run}"}
    selected = manifest.get("selected_checkpoint_path")
    if not selected:
        return None, {"error": "candidate manifest has no selected checkpoint"}
    candidate = Path(selected)
    if not candidate.is_absolute():
        candidate = REPO / candidate
    if not candidate.exists() or not candidate.is_file():
        return None, {"error": f"candidate manifest checkpoint missing: {candidate}"}
    try:
        from factory.manifest import file_sha256

        actual = file_sha256(candidate)
    except Exception as exc:
        return None, {"error": f"candidate manifest checkpoint cannot be hashed: {exc}"}
    expected_sha = str(manifest.get("candidate_sha256") or "").removeprefix("sha256:")
    if not actual or not expected_sha or actual != expected_sha:
        return None, {"error": "candidate manifest checkpoint digest mismatch"}
    manifest["selected_checkpoint_path"] = str(candidate)
    return manifest, {"source": "candidate_manifest", "run_id": expected_run}


def is_legacy_shared_candidate(path: str | Path | None) -> bool:
    """True for the pre-isolation shared candidate path (must never be used)."""
    if not path:
        return False
    text = str(path).replace("\\", "/").rstrip("/")
    return text.endswith("v3_18M_pro_continuous/checkpoint_sft_final.pt")


def resolve_run_candidate(
    explicit: str | Path | None, run_id: str | None, *, factory_dir: str | Path | None = None
) -> tuple[Path | None, dict[str, Any]]:
    """Resolve a candidate checkpoint to an explicit, run-bound path.

    Returns (path, info). ``path`` is None with a refusal reason when no
    explicit checkpoint is supplied and no run-local artifact exists —
    callers must fail instead of falling back to newest-file discovery.
    The legacy shared path is always refused.
    """
    if explicit and is_legacy_shared_candidate(explicit):
        return None, {
            "error": (
                "refused legacy shared candidate path "
                f"{LEGACY_SHARED_CANDIDATE}; pass the training run's "
                "manifest-bound run-local checkpoint"
            )
        }
    if factory_dir is not None:
        manifest, info = load_candidate_manifest(factory_dir, run_id)
        if manifest is None:
            return None, info
        selected = Path(manifest["selected_checkpoint_path"])
        if explicit and Path(explicit).resolve() != selected.resolve():
            return None, {"error": "explicit candidate differs from this run's selected manifest artifact"}
        return selected, {**info, "manifest": manifest}
    if explicit:
        p = Path(explicit)
        return p, {"source": "explicit"}
    if run_id:
        p = continuous_candidate_path(run_id)
        if p.exists():
            return p, {"source": "run_local", "run_id": run_id}
        return None, {
            "error": (
                f"no candidate artifact for run_id={run_id} at {p}; "
                "refusing to substitute another run's weights"
            )
        }
    return None, {
        "error": (
            "no candidate_checkpoint supplied and no run_id available; "
            "implicit newest-file selection is removed — pass the training "
            "task's artifact explicitly"
        )
    }
