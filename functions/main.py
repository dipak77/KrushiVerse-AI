# Firebase Functions Gen 2 Python Entrypoint for AI Krushi Mitra (Build v8.0.8 - clean firebase ignore rules)
from firebase_functions import https_fn, options
from firebase_admin import initialize_app
import sys
from pathlib import Path

# Add functions directory to sys.path
FUNCTIONS_DIR = Path(__file__).resolve().parent
if str(FUNCTIONS_DIR) not in sys.path:
    sys.path.insert(0, str(FUNCTIONS_DIR))

initialize_app()

_app = None

def get_app():
    global _app
    if _app is None:
        from factory.server import app
        _app = app
    return _app

@https_fn.on_request(
    memory=options.MemoryOption.GB_4,
    cpu=2,
    timeout_sec=300,
    concurrency=1,
    region="us-central1"
)
def api(req: https_fn.Request) -> https_fn.Response:
    app = get_app()
    from fastapi.testclient import TestClient
    client = TestClient(app)
    
    method = req.method
    path = req.path or "/"
    if req.query_string:
        path = f"{path}?{req.query_string.decode('utf-8')}"
    headers = {k: v for k, v in req.headers.items() if k.lower() != "host"}
    body = req.get_data()
    
    res = client.request(method, path, headers=headers, content=body)
    return https_fn.Response(res.content, status=res.status_code, headers=dict(res.headers))
