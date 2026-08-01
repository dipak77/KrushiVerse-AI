# Firebase Functions Gen 2 - AI Krushi Mitra v8.2.0 - Fixed for Maharashtra
from firebase_functions import https_fn, options
from firebase_admin import initialize_app
import json
import sys, os
from pathlib import Path

# FIX 1: Support both source="." and source="functions"
ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
for p in [str(ROOT), str(PARENT)]:
    if p not in sys.path:
        sys.path.insert(0, p)

# FIX 2: Avoid double init on warm start
try:
    initialize_app()
except ValueError:
    pass

# Global cache - survives warm invocations
_client = None

def get_client():
    global _client
    if _client is None:
        from factory.server import app
        from fastapi.testclient import TestClient
        # raise_server_exceptions=False prevents health check crash
        _client = TestClient(app, raise_server_exceptions=False)
    return _client

# FIX 3: Region = asia-south1, concurrency = 10 for cost, timeout_sec = 300 for cold start
options.set_global_options(
    region="asia-south1"
)

@https_fn.on_request(
    memory=options.MemoryOption.GB_1, # 4GB -> 1GB for API, model lazy load only when needed
    cpu=1,
    timeout_sec=30, # 300 -> 30, prevents hung bill
    concurrency=50, # 1 -> 50, 1 container handles 50 farmers = 50x cheaper
    max_instances=3, # CAP - even if attacked, max 3 containers = max ₹15/day
    min_instances=0,
    region="asia-south1"
)
def api(req: https_fn.Request) -> https_fn.Response:
    if req.path in ["/debug", "/api/debug"]:
        client = get_client()
        from factory.server import app
        routes = [getattr(r, "path", str(r)) for r in app.routes]
        return https_fn.Response(json.dumps({
            "req_path": req.path,
            "req_url": getattr(req, "url", ""),
            "routes": routes
        }).encode(), status=200, headers={"Content-Type": "application/json"})

    if req.path in ["/", "/health", "/healthz", "/api/health", "/api/healthz", "/_ah/health", "/_stcore/health"]:
        return https_fn.Response(b'{"status":"ok"}', status=200, headers={"Content-Type":"application/json"})

    client = get_client()
    
    path = req.path or "/"
    qs = req.query_string.decode() if req.query_string else ""
    if qs:
        path = f"{path}?{qs}"

    # FIX 5: Filter hop-by-hop headers
    hop_by_hop = {"host", "content-length", "content-encoding", "transfer-encoding", "connection"}
    headers = {k: v for k, v in req.headers.items() if k.lower() not in hop_by_hop}
    
    body = req.get_data() or None
    if req.method == "GET":
        body = None

    if req.method == "OPTIONS":
        return https_fn.Response(
            b"",
            status=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Requested-With, X-App-Check",
                "Access-Control-Max-Age": "86400"
            }
        )

    try:
        res = client.request(req.method, path, headers=headers, content=body)
        # Filter response headers too
        resp_headers = {k: v for k, v in res.headers.items() if k.lower() not in hop_by_hop}
        resp_headers["Access-Control-Allow-Origin"] = "*"
        resp_headers["X-Region"] = "asia-south1"
        return https_fn.Response(res.content, status=res.status_code, headers=resp_headers)
    except Exception as e:
        print(f"API error {req.path}: {e}", flush=True)
        return https_fn.Response(b'{"error":"temporarily unavailable"}', status=503, headers={"Content-Type":"application/json"})