import json
from pathlib import Path

p = Path("docs/plans/optimised speed using rag syste amd route to rag for non agri query")
for f in p.iterdir():
    if not f.suffix == ".json":
        continue
    d = json.loads(f.read_text(encoding="utf-8"))
    print("==", f.name, type(d).__name__, len(d) if hasattr(d, "__len__") else "")
    if isinstance(d, dict):
        k = next(iter(d))
        print(" sample id", k)
        print(" sample keys", list(d[k].keys()) if isinstance(d[k], dict) else type(d[k]))
        print(" sample", json.dumps(d[k], ensure_ascii=False)[:350])
    elif isinstance(d, list) and d:
        print(" sample0", json.dumps(d[0], ensure_ascii=False)[:350])
