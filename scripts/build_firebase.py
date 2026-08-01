"""Firebase Cloud deployment builder script.

Bundles and verifies the primary KrushiVerseAI Client Chat App & API for Firebase Cloud deployment
without creating mirrored duplicate directories in source control.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
FUNCTIONS_DIR = ROOT_DIR / "deploy" / "firebase" / "functions"

# Subdirectories to remove from functions/ directory to eliminate code duplication
DUPLICATE_DIRS = ["app", "apps", "core", "mini", "factory", "configs", "data", "artifacts", ".cache", "venv"]


def clean_functions_duplicates():
    """Clean duplicate mirrored directories inside functions/."""
    print("[Clean] Cleaning physical duplicate subdirectories inside functions/...")
    cleaned_count = 0
    for folder in DUPLICATE_DIRS:
        target = FUNCTIONS_DIR / folder
        if target.exists() and target.is_dir():
            print(f"   Removing duplicate: {target}")
            shutil.rmtree(target, ignore_errors=True)
            cleaned_count += 1
    print(f"[Success] Cleaned {cleaned_count} duplicate directory sub-trees.")


def verify_firebase_bundle():
    """Verify primary Chat Client App and Firebase Functions readiness."""
    main_py = FUNCTIONS_DIR / "main.py"
    if not main_py.exists():
        print(f"[Error] {main_py} missing! Cannot deploy Firebase Functions.")
        sys.exit(1)
    print(f"[Verify] Firebase Functions entrypoint ready at: {main_py}")


def prepare_bundle():
    """Prepare clean functions bundle."""
    clean_functions_duplicates()
    verify_firebase_bundle()
    print("[Done] Primary KrushiVerseAI Chat App & Firebase Cloud Functions bundle is clean and ready for deployment!")


if __name__ == "__main__":
    prepare_bundle()
