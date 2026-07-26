"""Inspect committed model metadata and local, gitignored artifacts safely.

The catalog intentionally records *locations* rather than claiming that a
checkpoint exists.  This keeps version documentation truthful in a fresh
clone, CI, and a developer workstation with different local artifacts.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CATALOG_PATH = REPO_ROOT / "configs" / "model_versions.json"
DEFAULT_REPORT_PATH = REPO_ROOT / "factory" / "state" / "artifact_catalog.json"


def _timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _files_under(root: Path, artifact_root: str) -> list[dict[str, Any]]:
    path = root / artifact_root
    if not path.exists():
        return []
    files: list[dict[str, Any]] = []
    for file_path in sorted((p for p in path.rglob("*") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True):
        stat = file_path.stat()
        files.append(
            {
                "path": _relative(root, file_path),
                "bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
                .replace(microsecond=0)
                .isoformat()
                .replace("+00:00", "Z"),
            }
        )
    return files


def build_artifact_catalog(*, root: Path = REPO_ROOT) -> dict[str, Any]:
    """Return an environment-specific availability report without mutating files."""
    source = root / "configs" / "model_versions.json"
    definition = json.loads(source.read_text(encoding="utf-8"))
    models: list[dict[str, Any]] = []
    for model in definition.get("models", []):
        item = dict(model)
        config_path = root / str(item["config"])
        roots: list[dict[str, Any]] = []
        for artifact_root in item.get("local_artifact_roots", []):
            path = root / artifact_root
            roots.append(
                {
                    "path": artifact_root,
                    "exists": path.exists(),
                    "files": _files_under(root, artifact_root),
                }
            )
        item["config_exists"] = config_path.is_file()
        item["local_artifacts"] = roots
        models.append(item)
    return {
        "generated_at": _timestamp(),
        "catalog_source": "configs/model_versions.json",
        "models": models,
    }


def write_artifact_catalog(*, root: Path = REPO_ROOT, output: Path | None = None) -> dict[str, Any]:
    """Write a local report.  The default path is ignored runtime state."""
    report = build_artifact_catalog(root=root)
    destination = output or root / "factory" / "state" / "artifact_catalog.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(build_artifact_catalog(), ensure_ascii=False, indent=2))
