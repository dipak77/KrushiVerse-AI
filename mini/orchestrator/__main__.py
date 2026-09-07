"""CLI entry shim: python -m mini.orchestrator <command> -> core.orchestrator."""
import sys
from core.orchestrator.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
