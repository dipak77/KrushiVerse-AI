import json
import sys
import urllib.request
import time

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

urls = [
    "https://chat.aikrushimitra.in/api/chat",
    "https://aikrushimitra-chat.web.app/api/chat",
    "https://api-jh3wto2jya-el.a.run.app/api/chat",
    "https://krushi-api-node-jh3wto2jya-el.a.run.app/api/chat",
]

payload = {
    "query": "उन्हाळ्यात कापसाला ठिबक किती तास?",
    "force_infer": True
}
data = json.dumps(payload).encode("utf-8")
headers = {"Content-Type": "application/json"}

for url in urls:
    print(f"\n--- Testing {url} ---")
    start = time.time()
    try:
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=35) as resp:
            elapsed = int((time.time() - start) * 1000)
            status = resp.status
            path_hdr = resp.headers.get("X-Chat-Path", "none")
            resp_data = json.loads(resp.read().decode("utf-8"))
            print(f"Status: {status} | Latency: {elapsed} ms | X-Chat-Path: {path_hdr}")
            ans = str(resp_data.get("answer") or resp_data.get("answer_clean") or "")
            print(f"Answer snippet: {ans[:150]}...")
            if isinstance(resp_data.get("premium"), dict):
                meta = resp_data["premium"].get("meta", {})
                print(f"Meta: intent={meta.get('intent')}, mode={meta.get('mode')}, neural_used={resp_data.get('neural_used')}, checkpoint={meta.get('checkpoint')}")
    except Exception as e:
        print(f"Error testing {url}: {e}")
