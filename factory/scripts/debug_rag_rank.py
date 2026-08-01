from factory.rag.flagship_rag import get_flagship_rag

r = get_flagship_rag()
for q in ["नमो शेतकरी महासन्मान योजना", "कापूस बोंड अळी डोस"]:
    hit = r.lookup(q, domain=None, min_score=1.0)
    print("Q", q)
    if hit:
        rec, sc, dbg = hit
        print(" top", dbg["top"][:6])
        print(" best", rec["id"], rec.get("intent"), (rec.get("title") or "")[:60])

ids = [
    i
    for i, v in r.records.items()
    if "नमो" in ((v.get("title") or "") + (v.get("direct") or "") + "".join(v.get("keywords") or []))
]
print("namo ids", ids[:15])
ids2 = [
    i
    for i, v in r.records.items()
    if v.get("crop_en") == "cotton" and v.get("intent") == "pest"
]
print("cotton pest", ids2[:10])
if ids2:
    print(r.records[ids2[0]])
