"""Storage + training-data inventory for KrushiVerseAI lake."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATE_PATH = REPO_ROOT / "factory" / "state" / "storage_inventory.json"


def _dir_stats(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False, "bytes": 0, "files": 0, "mb": 0.0}
    total = 0
    files = 0
    for f in path.rglob("*"):
        if f.is_file():
            try:
                total += f.stat().st_size
                files += 1
            except OSError:
                pass
    return {
        "path": str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path),
        "exists": True,
        "bytes": total,
        "files": files,
        "mb": round(total / (1024 * 1024), 2),
    }


def _count_jsonl(path: Path, max_scan: int | None = None) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False, "lines": 0, "mb": 0.0}
    n = 0
    cats: Counter[str] = Counter()
    crops: Counter[str] = Counter()
    thin = 0
    try:
        with path.open(encoding="utf-8", errors="ignore") as f:
            for i, line in enumerate(f):
                if max_scan is not None and i >= max_scan:
                    break
                if not line.strip():
                    continue
                n += 1
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                cats[str(row.get("category") or "NA").lower()] += 1
                crops[str(row.get("crop") or "NA")] += 1
                ans = str(row.get("answer") or row.get("content_mr") or "")
                if len(ans) < 120:
                    thin += 1
    except OSError as exc:
        return {"path": str(path), "exists": True, "error": str(exc)}
    size = path.stat().st_size
    return {
        "path": str(path.relative_to(REPO_ROOT)),
        "exists": True,
        "lines": n,
        "scanned_cap": max_scan,
        "mb": round(size / (1024 * 1024), 2),
        "thin_answers_lt_120": thin,
        "top_categories": cats.most_common(12),
        "top_crops": crops.most_common(12),
    }


def run_inventory(*, write: bool = True) -> dict[str, Any]:
    paths = [
        REPO_ROOT / "data",
        REPO_ROOT / "data" / "lake" / "training",
        REPO_ROOT / "data" / "lake" / "validation",
        REPO_ROOT / "data" / "lake" / "test",
        REPO_ROOT / "data" / "lake" / "quarantine",
        REPO_ROOT / "data" / "lake" / "reports",
        REPO_ROOT / "data" / "lake" / "manifests",
        REPO_ROOT / "data" / "lake" / "raw",
        REPO_ROOT / "data" / "lake" / "processed",
        REPO_ROOT / "data" / "lake_balanced_50MB",
        REPO_ROOT / "factory" / "checkpoints",
        REPO_ROOT / "mini" / "models",
        REPO_ROOT / "mini" / "models" / "v0.2-base",
        REPO_ROOT / "mini" / "models" / "v0.3-instruct",
        REPO_ROOT / "mini" / "models" / "v0.4-agri-qa",
        REPO_ROOT / "mini" / "models" / "v0.5-quant",
        REPO_ROOT / "mini" / "models" / "v0.6-base",
        REPO_ROOT / "mini" / "models" / "serve",
    ]
    directories = [_dir_stats(p) for p in paths]
    datasets = [
        _count_jsonl(REPO_ROOT / "data" / "lake" / "training" / "synth_records.jsonl", max_scan=20000),
        _count_jsonl(REPO_ROOT / "data" / "lake" / "training" / "standard_records.jsonl"),
        _count_jsonl(REPO_ROOT / "data" / "lake" / "training" / "synth_pro_30k.jsonl"),
        _count_jsonl(REPO_ROOT / "data" / "lake" / "validation" / "synth_records.jsonl", max_scan=5000),
        _count_jsonl(REPO_ROOT / "data" / "lake" / "test" / "synth_records.jsonl", max_scan=5000),
    ]
    corpus = REPO_ROOT / "data" / "lake_balanced_50MB" / "corpus.txt"
    corpus_info: dict[str, Any] = {"exists": corpus.exists()}
    if corpus.exists():
        lines = 0
        with corpus.open(encoding="utf-8", errors="ignore") as f:
            for _ in f:
                lines += 1
        corpus_info.update(
            {
                "path": "data/lake_balanced_50MB/corpus.txt",
                "lines": lines,
                "mb": round(corpus.stat().st_size / (1024 * 1024), 2),
                "note": "Name says 50MB; measure actual mb field",
            }
        )

    report = {
        "timestamp": utc_now(),
        "phase": "SQ-0-inventory",
        "directories": directories,
        "datasets": datasets,
        "corpus": corpus_info,
        "recommendations": [
            "Do not train on raw synth until Phase D gold filter passes",
            "synth_pro_30k.jsonl is a sample (~88 lines) — do not treat as 30k",
            "Prefer quality gold over expanding model size",
            "Safe cleanup: reports/manifests spam, quarantine junk, pycache; optional archive v0.2-v0.5",
        ],
    }
    if write:
        atomic_write_json(STATE_PATH, report)
    return report


if __name__ == "__main__":
    print(json.dumps(run_inventory(), indent=2)[:4000])
