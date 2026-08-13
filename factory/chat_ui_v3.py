"""Shim — Streamlit factory chat moved to internal/factory_ui/chat_ui_v3.py.

Kept at this path so existing local commands and file-exists tests still work.
"""

from pathlib import Path

_CANON = Path(__file__).resolve().parent.parent / "internal" / "factory_ui" / "chat_ui_v3.py"

if __name__ == "__main__":
    import runpy

    runpy.run_path(str(_CANON), run_name="__main__")
