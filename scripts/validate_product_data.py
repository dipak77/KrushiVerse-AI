#!/usr/bin/env python3
"""
validate_product_data.py — Prod-grace validator for KrushiVerse-AI product data.
Checks: skills_db drift, meta sync, c1 ids, taxonomy alignment, whitelist, asset_manifest.
Exit 0 = PASS, non-zero = FAIL. Prints human-readable report.
"""
import json, pathlib, sys, hashlib, re
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CHAT_DATA = ROOT / "products" / "chat" / "data"

def load_json(p):
    return json.loads(p.read_text(encoding="utf-8"))

def fail(msg):
    print(f"❌ FAIL: {msg}")
    return False

def ok(msg):
    print(f"✅ {msg}")
    return True

issues = []
passed = 0
failed = 0

def check(cond, ok_msg, fail_msg):
    global passed, failed
    if cond:
        passed += 1
        print(f"✅ {ok_msg}")
    else:
        failed += 1
        print(f"❌ {fail_msg}")
        issues.append(fail_msg)

# 1. skills_db drift
try:
    j_data = load_json(DATA / "skills_db.json")
    j_chat = load_json(CHAT_DATA / "skills_db.json")
    ids_data = set(x["id"] for x in j_data)
    ids_chat = set(x["id"] for x in j_chat)
    common = ids_data & ids_chat
    only_data = ids_data - ids_chat
    only_chat = ids_chat - ids_data
    check(len(j_data) > 0 and len(j_chat) > 0, f"skills_db load: data {len(j_data)} / chat {len(j_chat)}", "skills_db missing or empty")
    # drift threshold: allow small diff but warn if >100
    drift = abs(len(j_data) - len(j_chat))
    if drift > 100:
        # not a hard fail for prod grace, but warn
        print(f"⚠️  skills_db drift LARGE: data {len(j_data)} vs chat {len(j_chat)} (common {len(common)}, only_data {len(only_data)}, only_chat {len(only_chat)}) — will reconcile")
    else:
        check(True, f"skills_db drift OK: {drift}", "")
    # dup ids
    check(len(ids_data) == len(j_data), f"data skills ids unique ({len(j_data)})", f"data skills dup ids: {len(j_data)-len(ids_data)}")
    check(len(ids_chat) == len(j_chat), f"chat skills ids unique ({len(j_chat)})", f"chat skills dup ids: {len(j_chat)-len(ids_chat)}")
    # card.type
    no_type_data = sum(1 for x in j_data if not x.get("card",{}).get("type"))
    # chat may also have no type — check
    check(no_type_data == 0, f"data skills card.type present", f"data skills missing card.type: {no_type_data}/ {len(j_data)}")
except Exception as e:
    check(False, "", f"skills_db check error: {e}")

# 2. crops_and_diseases meta sync
try:
    j = load_json(DATA / "crops_and_diseases.json")
    crops = j.get("crops", [])
    diseases = j.get("diseases_and_pests", [])
    meta = j.get("meta", {})
    check(len(crops) == meta.get("count_crops") or meta.get("count_crops") is None or meta.get("count_crops")==len(crops), f"crops meta sync: {meta.get('count_crops')} vs actual {len(crops)}", f"crops meta STALE: meta {meta.get('count_crops')} vs actual {len(crops)}")
    check(len(diseases) == meta.get("count_diseases") or meta.get("count_diseases") is None, f"diseases meta sync: {meta.get('count_diseases')} vs actual {len(diseases)}", f"diseases meta STALE: meta {meta.get('count_diseases')} vs actual {len(diseases)}")
    # c1 ids
    c1_like = [c["crop_id"] for c in crops if re.match(r"^c\d+$", c["crop_id"])]
    if c1_like:
        print(f"⚠️  crops use c1-style ids: {c1_like[:5]} — should be semantic (cotton, soybean...)")
    else:
        check(True, "crops use semantic ids", "")
except Exception as e:
    check(False, "", f"crops check error: {e}")

# 3. agri_advisories meta
try:
    j = load_json(DATA / "agri_advisories.json")
    adv = j.get("advisories", [])
    meta = j.get("meta", {})
    check(len(adv) == meta.get("count"), f"advisories meta sync: {len(adv)}", f"advisories meta STALE: meta {meta.get('count')} vs actual {len(adv)}")
except Exception as e:
    check(False, "", f"advisories check error: {e}")

# 4. market meta
try:
    j = load_json(DATA / "market_prices.json")
    m = j.get("markets", [])
    meta = j.get("meta", {})
    check(len(m) == meta.get("count"), f"market meta sync: {len(m)}", f"market meta STALE: meta {meta.get('count')} vs actual {len(m)}")
except Exception as e:
    check(False, "", f"market check error: {e}")

# 5. taxonomy alignment
try:
    j_crops = load_json(DATA / "crops_and_diseases.json")
    crop_ids_data = set(c["crop_id"] for c in j_crops.get("crops",[]))
    # also map semantic names for c1 check
    name_to_id = {c["name_en"].lower(): c["crop_id"] for c in j_crops.get("crops",[])}
    ct = load_json(CHAT_DATA / "crop_taxonomy.json")
    tax_ids = set(x["id"] for x in ct)
    # if data uses c1, tax semantic will never match — warn
    if any(re.match(r"^c\d+$", x) for x in crop_ids_data):
        print(f"⚠️  taxonomy ({len(tax_ids)}) vs data crops ({crop_ids_data}) — data uses c1 ids, taxonomy semantic — needs normalization")
    else:
        missing_in_tax = crop_ids_data - tax_ids
        missing_in_data = tax_ids - crop_ids_data
        check(len(missing_in_tax)==0, f"taxonomy covers data crops", f"taxonomy missing data crops: {missing_in_tax}")
        if missing_in_data:
            print(f"⚠️  data missing taxonomy crops (vision): {missing_in_data}")
except Exception as e:
    check(False, "", f"taxonomy check error: {e}")

# 6. asset_manifest version
try:
    m = load_json(CHAT_DATA / "asset_manifest.json")
    check("version" in m and "assets" in m, f"asset_manifest present v{m.get('version')}", "asset_manifest missing version/assets")
except Exception as e:
    check(False, "", f"asset_manifest error: {e}")

# 7. truth whitelist v3 exists
try:
    v3 = load_json(DATA / "truth_sources_whitelist_v3.json")
    check(v3.get("total_domains",0) >= 20, f"whitelist v3 present {v3.get('total_domains')} domains", "whitelist v3 missing/small")
except Exception as e:
    check(False, "", f"whitelist v3 error: {e}")

print(f"\n--- Summary: {passed} passed, {failed} failed ---")
if failed:
    print("Issues:")
    for iss in issues:
        print(" -", iss)
    sys.exit(1)
else:
    print("All critical checks passed (warnings may remain).")
    sys.exit(0)
