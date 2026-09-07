"""Compatibility shim: historical `mini.*` imports resolve to `core.*`.

KrushiVerse renamed the ML package from `mini` → `core`. Factory trainers,
tests, and some apps still import `mini.*`. This package installs an import
hook so both names share the same module objects (no dual-identity copies).

New code should import `core` directly. This shim is permanent-safe but
legacy; Phase 2+ can delete call sites gradually.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import sys
from types import ModuleType
from typing import Any, Sequence


class _MiniToCoreLoader(importlib.abc.Loader):
    """Return the already-imported core.* module under the mini.* name."""

    def __init__(self, core_name: str) -> None:
        self.core_name = core_name

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> ModuleType | None:
        return sys.modules.get(self.core_name) or importlib.import_module(self.core_name)

    def exec_module(self, module: ModuleType) -> None:
        # Module already executed as core.*
        sys.modules[module.__name__] = module
        sys.modules[self.core_name] = module
        if module.__name__.startswith("mini."):
            parent_name, _, child_name = module.__name__.rpartition(".")
            parent = sys.modules.get(parent_name)
            if parent is not None:
                setattr(parent, child_name, module)

    def get_code(self, fullname: str = None) -> Any:
        core_spec = importlib.util.find_spec(self.core_name)
        if core_spec and core_spec.loader and hasattr(core_spec.loader, "get_code"):
            return core_spec.loader.get_code(self.core_name)
        return None

    def get_source(self, fullname: str = None) -> str | None:
        core_spec = importlib.util.find_spec(self.core_name)
        if core_spec and core_spec.loader and hasattr(core_spec.loader, "get_source"):
            return core_spec.loader.get_source(self.core_name)
        return None

    def is_package(self, fullname: str = None) -> bool:
        core_spec = importlib.util.find_spec(self.core_name)
        if core_spec and core_spec.loader and hasattr(core_spec.loader, "is_package"):
            return core_spec.loader.is_package(self.core_name)
        return False


class _MiniToCoreFinder(importlib.abc.MetaPathFinder):
    def find_spec(
        self,
        fullname: str,
        path: Sequence[str] | None,
        target: ModuleType | None = None,
    ) -> importlib.machinery.ModuleSpec | None:
        if fullname != "mini" and not fullname.startswith("mini."):
            return None
        # Let the real mini package (this file) load for bare `import mini`
        # only when it is not yet fully wired; submodule redirects always apply.
        if fullname == "mini":
            return None

        core_name = "core" + fullname[len("mini") :]
        try:
            core_mod = importlib.import_module(core_name)
        except ImportError:
            return None

        is_pkg = hasattr(core_mod, "__path__")
        spec = importlib.machinery.ModuleSpec(
            fullname,
            _MiniToCoreLoader(core_name),
            is_package=is_pkg,
        )
        spec.origin = getattr(core_mod, "__file__", None)
        if is_pkg:
            spec.submodule_search_locations = list(core_mod.__path__)
        return spec


def _install_finder() -> None:
    if any(isinstance(f, _MiniToCoreFinder) for f in sys.meta_path):
        return
    sys.meta_path.insert(0, _MiniToCoreFinder())


_install_finder()

# Re-export core package metadata for `import mini`
import core as _core  # noqa: E402

__version__ = getattr(_core, "__version__", "3.0.0")
__sprint__ = "S20"
__feature_phase__ = "v2-15M"
__all__ = list(getattr(_core, "__all__", []))

