"""Plan and apply retention only for explicitly versioned dataset files.

This module never treats raw or canonical split files as disposable. A caller
must opt into ``apply=True`` after inspecting the returned plan. That makes a
"keep the latest two" policy predictable and safe for the data lake.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DATASET_ROOT = REPO_ROOT / "data" / "lake"
DATASET_SUFFIXES = {".jsonl", ".json", ".csv", ".parquet", ".txt"}
_VERSIONED_NAME = re.compile(
    r"^(?P<family>.+?)(?:[_-](?:v\d+(?:[._-]\d+)*|20\d{6}(?:T?\d{6}Z?)?|before[_-].+))$",
    re.IGNORECASE,
)
_DERIVED_VARIANT_NAME = re.compile(r"^(?P<family>.+?)_(?:expanded|before[_-].+)$", re.IGNORECASE)


def _relative(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _family(path: Path) -> tuple[str, bool] | None:
    """Return a retention family only for files that advertise a version."""
    derived_match = _DERIVED_VARIANT_NAME.match(path.stem)
    match = derived_match or _VERSIONED_NAME.match(path.stem)
    if match is None:
        return None
    return f"{match.group('family').lower()}{path.suffix.lower()}", derived_match is not None


def plan_dataset_retention(*, root: Path = DEFAULT_DATASET_ROOT, keep: int = 2) -> dict[str, Any]:
    """Return a non-mutating, newest-first retention plan for versioned files."""
    if keep < 1:
        raise ValueError("keep must be at least 1")

    groups: dict[tuple[Path, str], list[Path]] = defaultdict(list)
    include_canonical: set[tuple[Path, str]] = set()
    if root.exists():
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.lower() in DATASET_SUFFIXES:
                family = _family(path)
                if family is not None:
                    family_stem, derived = family
                    key = (path.parent, family_stem)
                    groups[key].append(path)
                    if derived:
                        include_canonical.add(key)

    # Include an unversioned sibling only when a versioned member established
    # the family.  This lets ``corpus.txt``, ``corpus_expanded.txt`` and a
    # ``corpus_before_*.txt`` backup be governed together, while never making
    # an unrelated canonical dataset eligible on its own.
    for (parent, family_stem), files in groups.items():
        if (parent, family_stem) not in include_canonical:
            continue
        canonical = parent / family_stem
        if canonical.is_file() and canonical not in files:
            files.append(canonical)

    plans: list[dict[str, Any]] = []
    candidates: list[Path] = []
    for (parent, family_stem), files in sorted(groups.items(), key=lambda item: (item[0][0].as_posix(), item[0][1])):
        ordered = sorted(files, key=lambda item: item.stat().st_mtime, reverse=True)
        canonical = parent / family_stem
        if canonical in ordered:
            # The active, unversioned file is an immutable baseline. It uses
            # one of the two retained slots but can never become a candidate.
            versioned = [path for path in ordered if path != canonical]
            retained, expired = [canonical, *versioned[: keep - 1]], versioned[keep - 1 :]
        else:
            retained, expired = ordered[:keep], ordered[keep:]
        candidates.extend(expired)
        plans.append(
            {
                "family": f"{_relative(root, parent)}::{family_stem}",
                "keep": [_relative(root, path) for path in retained],
                "candidates": [_relative(root, path) for path in expired],
            }
        )

    bytes_to_remove = sum(path.stat().st_size for path in candidates)
    return {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "root": str(root),
        "keep": keep,
        "policy": "Only explicitly versioned filenames are eligible; canonical/raw files are excluded.",
        "families": plans,
        "candidate_count": len(candidates),
        "candidate_bytes": bytes_to_remove,
    }


def apply_dataset_retention(*, root: Path = DEFAULT_DATASET_ROOT, keep: int = 2) -> dict[str, Any]:
    """Delete only the exact candidate files in a freshly computed plan."""
    plan = plan_dataset_retention(root=root, keep=keep)
    deleted: list[str] = []
    freed_bytes = 0
    for family in plan["families"]:
        for relative in family["candidates"]:
            path = root / relative
            if not path.is_file():
                continue
            size = path.stat().st_size
            path.unlink()
            deleted.append(relative)
            freed_bytes += size
    plan["deleted"] = deleted
    plan["freed_bytes"] = freed_bytes
    return plan
