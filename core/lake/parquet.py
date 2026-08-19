"""Optional, honest Parquet writer shared by lake export pipelines."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any


def _normalized_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for source in rows:
        row = dict(source)
        for field in ("metadata", "region"):
            if isinstance(row.get(field), (dict, list)):
                row[field] = json.dumps(row[field], ensure_ascii=False, sort_keys=True)
        normalized.append(row)
    return normalized


def write_parquet_rows(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Write real Parquet atomically and report the selected engine or failure."""
    if not rows:
        return {"ok": False, "skipped": True, "engine": None, "error": "empty split"}

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + f".{os.getpid()}.part")
    normalized = _normalized_rows(rows)
    errors: list[str] = []

    if importlib.util.find_spec("fastparquet") is not None:
        try:
            import pandas as pd

            pd.DataFrame(normalized).to_parquet(
                temporary, index=False, engine="fastparquet"
            )
            os.replace(temporary, path)
            return {
                "ok": True,
                "skipped": False,
                "engine": "fastparquet",
                "error": None,
            }
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            errors.append(f"fastparquet: {exc}")

    pyarrow_enabled = sys.platform != "win32" or os.environ.get(
        "KRUSHI_ENABLE_PYARROW", ""
    ).lower() in {"1", "true", "yes"}
    if pyarrow_enabled and importlib.util.find_spec("pyarrow") is not None:
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq

            pq.write_table(pa.Table.from_pylist(normalized), temporary)
            os.replace(temporary, path)
            return {"ok": True, "skipped": False, "engine": "pyarrow", "error": None}
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            errors.append(f"pyarrow: {exc}")
    elif sys.platform == "win32" and importlib.util.find_spec("pyarrow") is not None:
        errors.append(
            "pyarrow: disabled on Windows unless KRUSHI_ENABLE_PYARROW=true "
            "because incompatible native builds can terminate the process"
        )

    if not errors:
        errors.append("no Parquet engine installed (install fastparquet or pyarrow)")

    try:
        path.unlink(missing_ok=True)
    finally:
        temporary.unlink(missing_ok=True)
    return {
        "ok": False,
        "skipped": False,
        "engine": None,
        "error": "; ".join(errors),
    }
