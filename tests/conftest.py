"""Pytest Root Configuration for KrushiVerse-AI.

Ensures repository root is added to sys.path for all module-wise test subdirectories.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
