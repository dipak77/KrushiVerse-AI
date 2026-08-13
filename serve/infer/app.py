"""Cloud Run entry: `uvicorn serve.infer.app:app`.

Routes are unchanged from factory.server_hardened (health, /infer, etc.).
"""

from factory.server_hardened import app

__all__ = ["app"]
