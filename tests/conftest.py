from __future__ import annotations

import sys
from pathlib import Path

import importlib
from importlib.abc import Loader, MetaPathFinder
from importlib.machinery import ModuleSpec

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class _AliasLoader(Loader):
    def __init__(self, target_name: str) -> None:
        self.target_name = target_name

    def create_module(self, spec: ModuleSpec):
        return sys.modules.get(self.target_name) or importlib.import_module(self.target_name)

    def exec_module(self, module) -> None:
        sys.modules[module.__name__] = module


class _PackageAliasFinder(MetaPathFinder):
    def __init__(self, alias: str, target: str) -> None:
        self.alias = alias
        self.target = target

    def find_spec(self, fullname: str, path=None, target=None) -> ModuleSpec | None:
        if fullname != self.alias and not fullname.startswith(self.alias + "."):
            return None
        target_name = self.target + fullname[len(self.alias):]
        try:
            target_mod = importlib.import_module(target_name)
        except ImportError:
            return None
        sys.modules[fullname] = target_mod
        is_pkg = hasattr(target_mod, "__path__")
        spec = ModuleSpec(
            fullname,
            _AliasLoader(target_name),
            is_package=is_pkg,
            origin=getattr(target_mod, "__file__", None),
        )
        if is_pkg:
            spec.submodule_search_locations = list(target_mod.__path__)
        return spec


if (REPO_ROOT / "products" / "farmer").exists():
    sys.meta_path.insert(0, _PackageAliasFinder("app", "products.farmer"))
    sys.meta_path.insert(0, _PackageAliasFinder("apps.farmer_client_app", "products.farmer"))
    try:
        import products.farmer as _farmer_app
        sys.modules.setdefault("app", _farmer_app)
        sys.modules.setdefault("apps.farmer_client_app", _farmer_app)
        from products.farmer.main import app as _farmer_fastapi_app, require_admin_auth
        _farmer_fastapi_app.dependency_overrides[require_admin_auth] = lambda: True
    except Exception:
        pass

if (REPO_ROOT / "factory" / "eval").exists():
    sys.meta_path.insert(0, _PackageAliasFinder("factory.eval_app", "factory.eval"))
    sys.meta_path.insert(0, _PackageAliasFinder("apps.qa_eval_app", "factory.eval"))
    try:
        import factory.eval as _eval_app
        sys.modules.setdefault("factory.eval_app", _eval_app)
        sys.modules.setdefault("apps.qa_eval_app", _eval_app)
    except Exception:
        pass


