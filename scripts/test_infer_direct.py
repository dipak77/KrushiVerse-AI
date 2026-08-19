import json
import os
import urllib.request
import time
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

url = os.environ.get(
    "INFER_URL", "https://krushi-infer-jh3wto2jya-el.a.run.app/infer"
)
internal_key = os.environ.get("INTERNAL_KEY", "").strip()
if not internal_key:
    raise SystemExit("Set INTERNAL_KEY before running this direct inference test")
headers = {
    "Content-Type": "application/json",
    "X-Internal-Key": internal_key,
}
payload = {
    "query": "उन्हाळ्यात कापसाला ठिबक किती तास?",
    "max_tokens": 256,
    "force_neural": True
}

print(f"Testing direct call to {url} ...")
start = time.time()
try:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=40) as resp:
        elapsed = int((time.time() - start) * 1000)
        status = resp.status
        data = json.loads(resp.read().decode("utf-8"))
        print(f"Status: {status} | Latency: {elapsed} ms")
        print(f"Mode: {data.get('mode')}, Neural: {data.get('neural_used')}, Phase: {data.get('phase')}")
        print(f"Answer: {str(data.get('answer'))[:200]}...")
        if isinstance(data.get("premium"), dict):
            meta = data["premium"].get("meta", {})
            print(f"Meta Checkpoint: {meta.get('checkpoint')}")
except Exception as e:
    print(f"Direct infer error: {e}")
