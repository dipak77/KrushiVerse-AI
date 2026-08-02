from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

FARMER_CLIENT_APP = REPO_ROOT / "apps" / "farmer_client_app"
if FARMER_CLIENT_APP.exists():
    try:
        import apps.farmer_client_app as _farmer_app
        sys.modules.setdefault("app", _farmer_app)
    except Exception:
        pass

QA_EVAL_APP = REPO_ROOT / "apps" / "qa_eval_app"
if QA_EVAL_APP.exists():
    try:
        import apps.qa_eval_app as _eval_app
        sys.modules.setdefault("factory.eval_app", _eval_app)
    except Exception:
        pass

