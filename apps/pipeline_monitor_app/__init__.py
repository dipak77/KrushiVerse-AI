"""Compatibility shim. Canonical package: internal.pipeline_monitor"""

from pathlib import Path

__path__ = [str(Path(__file__).resolve().parents[2] / "internal" / "pipeline_monitor")]
