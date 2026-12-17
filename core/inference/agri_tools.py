"""Deterministic Symbolic Tool Grounding for Agriculture (Math, Units, Weather-Pest Thresholds).

Provides exact verified arithmetic computation and agronomic micro-climate risk context
that gets passed into the RAG/Neural prompt as grounded evidence—never guessed by mental token sampling.
"""

from __future__ import annotations

import re
from typing import Any


_DEV_NUM_TRANS = str.maketrans("०१२३४५६७८९", "0123456789")


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        iv = int(round(val))
        return f"{iv}"
    return f"{val:.2f}".rstrip("0").rstrip(".")


def _fmt_indian_currency(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        n = int(round(val))
        s = str(abs(n))
        if len(s) > 3:
            last3 = s[-3:]
            rest = s[:-3]
            parts = []
            while len(rest) > 2:
                parts.append(rest[-2:])
                rest = rest[:-2]
            if rest:
                parts.append(rest)
            formatted = ",".join(reversed(parts)) + "," + last3
        else:
            formatted = s
        return ("-" if n < 0 else "") + formatted
    return _fmt_num(val)


def solve_agri_math(query: str) -> dict[str, Any] | None:
    """Detect and solve multi-step agronomic arithmetic queries deterministically.

    Handles:
      - Area addition + per-acre seed/fertilizer/cost multiplication:
        e.g. '2.5 एकर + 1.5 एकर = किती एकर? ... (1.5 किलो/एकर)'
      - Unit-price scaling:
        e.g. '5 एकर ... 1 एकर 45000 तर?'
      - Spray tank / pump mixing:
        e.g. '15 लिटरच्या पंपासाठी 2.5 ग्रॅम/लिटर'
      - Direct arithmetic expressions: 'a + b', 'a × b', 'p% of x'
    """
    q = (query or "").translate(_DEV_NUM_TRANS).strip()
    if not q:
        return None
    ql = q.lower()

    # Check if this actually asks a calculation / quantity / cost question
    has_op = bool(re.search(r"[\+\*/×=÷]|किती|खर्च|गणित|लागेल|एकूण|हेक्टर|गुंठे|टक्के|%|total|calculate|cost|ter|तर|rate", ql))
    nums = [float(m.group(0)) for m in re.finditer(r"(?<![:\d])\d+(?:\.\d+)?(?![:\d])", q)]
    if not has_op or not nums:
        return None

    # Pattern 0: Area Unit Conversion (Hectare <-> Acre <-> Guntha)
    ha_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:हेक्टर|ha|hectare)\b", ql)
    if ha_m and any(k in ql for k in ("एकर", "acre", "गुंठे", "guntha")):
        ha = float(ha_m.group(1))
        acres = round(ha * 2.5, 2)
        acres_exact = round(ha * 2.47, 2)
        guntha = round(ha * 100.0, 2)
        step = f"{_fmt_num(ha)} हेक्टर ≈ {_fmt_num(acres)} एकर (अचूक {_fmt_num(acres_exact)} एकर) = {_fmt_num(guntha)} गुंठे"
        return {
            "kind": "unit_conversion_area",
            "steps": [step],
            "values": [acres, acres_exact, guntha],
            "evidence_text": f"📐 क्षेत्रफळ एकक रूपांतरण: {step}.",
        }
    ac_gun = re.search(r"(\d+(?:\.\d+)?)\s*(?:एकर|acre)\b.*?(?:गुंठे|guntha)", ql)
    if ac_gun:
        ac = float(ac_gun.group(1))
        guntha = round(ac * 40.0, 2)
        step = f"{_fmt_num(ac)} एकर × 40 = {_fmt_num(guntha)} गुंठे"
        return {
            "kind": "unit_conversion_area",
            "steps": [step],
            "values": [guntha],
            "evidence_text": f"📐 क्षेत्रफळ एकक रूपांतरण: {step}.",
        }

    # Pattern 0b: Solution Concentration % (e.g. "50 ml प्रति 10 L म्हणजे किती %")
    conc_m = re.search(
        r"(\d+(?:\.\d+)?)\s*(ml|मिली|gm|g|ग्रॅम)\s*(?:/|प्रति|in|per|मध्ये)\s*(\d+(?:\.\d+)?)\s*(l|लिटर|liter|litre)",
        ql,
    )
    if conc_m and any(k in ql for k in ("%", "टक्के", "percent", "द्रावण", "म्हणजे")):
        solute = float(conc_m.group(1))
        liters = float(conc_m.group(3))
        if liters > 0:
            pct_val = round((solute / (liters * 1000.0)) * 100.0, 4)
            step = f"({_fmt_num(solute)} / ({_fmt_num(liters)} × 1000)) × 100 = {_fmt_num(pct_val)}%"
            return {
                "kind": "concentration_percent",
                "steps": [step],
                "values": [pct_val],
                "evidence_text": f"📐 द्रावण टक्केवारी गणित: {_fmt_num(solute)} {conc_m.group(2)} प्रति {_fmt_num(liters)} लिटर = {_fmt_num(pct_val)}% ({step}).",
            }

    if len(nums) < 2:
        return None

    # Pattern 1: Area addition followed by per-unit rate -> (a + b) * rate
    add_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:एकर|हेक्टर|acre|ha|किलो|kg|लिटर|l)?\s*\+\s*(\d+(?:\.\d+)?)\s*(एकर|हेक्टर|acre|ha|किलो|kg|लिटर|l)?",
        q,
        re.IGNORECASE,
    )
    if add_match:
        a = float(add_match.group(1))
        b = float(add_match.group(2))
        area_unit = add_match.group(3) or "एकर"
        total_area = a + b
        steps = [f"{_fmt_num(a)} + {_fmt_num(b)} = {_fmt_num(total_area)} {area_unit}"]

        # Look for rate expression like "(1.5 किलो/एकर)" or "1.5 kg/acre"
        rate_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(किलो|ग्रॅम|मिली|रुपये|₹|kg|g|ml|l|लिटर)\s*/\s*(?:एकर|हेक्टर|लिटर|acre|ha|l)",
            q[add_match.end():],
            re.IGNORECASE,
        )
        final_qty = None
        qty_unit = ""
        if rate_match:
            rate = float(rate_match.group(1))
            qty_unit = rate_match.group(2)
            final_qty = total_area * rate
            steps.append(f"{_fmt_num(total_area)} × {_fmt_num(rate)} = {_fmt_num(final_qty)} {qty_unit}")
        elif len(nums) >= 3:
            # Fallback to last unused number if question clearly scales
            rate = nums[-1]
            final_qty = total_area * rate
            steps.append(f"{_fmt_num(total_area)} × {_fmt_num(rate)} = {_fmt_num(final_qty)}")

        summary_mr = f"📐 गणित गणना: {steps[0]}" + (f"; एकूण प्रमाण = {steps[1]}." if len(steps) > 1 else ".")
        return {
            "kind": "area_plus_rate",
            "steps": steps,
            "values": [total_area] + ([final_qty] if final_qty is not None else []),
            "evidence_text": summary_mr,
        }

    # Pattern 2: Unit-cost / unit-rate proportionality: "N एकर ... 1 एकर = 45000" or "N L ... 2 ml/L"
    scale_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(एकर|हेक्टर|acre|ha|किलो|kg|लिटर|पंप)\b.*?\b1\s*(?:एकर|हेक्टर|acre|ha|किलो|kg|लिटर|पंप)\s*(?:=|साठी|दर|ला|ची)?\s*(?:₹|rs\.?)?\s*(\d+(?:,\d+)*(?:\.\d+)?)",
        q,
        re.IGNORECASE,
    )
    if scale_match:
        qty = float(scale_match.group(1))
        unit = scale_match.group(2)
        unit_val = float(scale_match.group(3).replace(",", ""))
        total_val = qty * unit_val
        is_money = unit_val >= 100 or any(k in ql for k in ("खर्च", "रुपये", "₹", "cost", "rs", "किंमत", "अनुदान"))
        val_str = f"₹{_fmt_indian_currency(total_val)} ({_fmt_num(total_val)})" if is_money else _fmt_num(total_val)
        unit_str = f"₹{_fmt_indian_currency(unit_val)}" if is_money else _fmt_num(unit_val)
        step = f"{_fmt_num(qty)} {unit} × {unit_str} = {val_str}"
        return {
            "kind": "unit_scaling",
            "steps": [f"1 {unit} = {unit_str}", step],
            "values": [total_val],
            "evidence_text": f"📐 खर्च / प्रमाण गणित: 1 {unit} = {unit_str}; म्हणून {step}.",
        }

    # Pattern 3: Spray tank or percentage math ("15 लिटर ... 2.5 ग्रॅम/लिटर" or "50% of 80000")
    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%.*?(\d+(?:,\d+)*(?:\.\d+)?)", q)
    if pct_match and any(k in ql for k in ("टक्के", "%", "अनुदान", "सबसिडी", "प्रीमियम", "subsidy", "discount")):
        pct = float(pct_match.group(1))
        base = float(pct_match.group(2).replace(",", ""))
        if base >= 100:
            res = (pct / 100.0) * base
            step = f"{_fmt_num(pct)}% × ₹{_fmt_indian_currency(base)} = ₹{_fmt_indian_currency(res)} ({_fmt_num(res)})"
            return {
                "kind": "percentage",
                "steps": [step],
                "values": [res],
                "evidence_text": f"📐 टक्केवारी गणित: {step}.",
            }

    tank_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:लिटर|liter|litre|l)\b.*?(\d+(?:\.\d+)?)\s*(ग्रॅम|मिली|gm|g|ml)\s*(?:/|प्रति)\s*(?:लिटर|liter|litre|l)",
        q,
        re.IGNORECASE,
    )
    if tank_match:
        tank_l = float(tank_match.group(1))
        rate = float(tank_match.group(2))
        r_unit = tank_match.group(3)
        tot = tank_l * rate
        step = f"{_fmt_num(tank_l)} लिटर × {_fmt_num(rate)} {r_unit}/लिटर = {_fmt_num(tot)} {r_unit}"
        return {
            "kind": "spray_tank_dose",
            "steps": [step],
            "values": [tot],
            "evidence_text": f"📐 फवारणी प्रमाण गणित: {step}.",
        }

    # Pattern 4: Direct multiplication ("10 एकर × 2 किलो बियाणे/एकर = किती?" or "a * b")
    mul_m = re.search(
        r"(\d+(?:\.\d+)?)\s*([^\d×\*=÷\n]{0,20}?)\s*[×\*]\s*(\d+(?:\.\d+)?)\s*([A-Za-z\u0900-\u097F]+)?",
        q,
    )
    if mul_m:
        a = float(mul_m.group(1))
        b = float(mul_m.group(3))
        unit = (mul_m.group(4) or mul_m.group(2) or "").strip()
        prod = a * b
        is_money = b >= 100 or a >= 100 or any(k in ql for k in ("खर्च", "रुपये", "₹", "cost", "rs"))
        res_str = f"₹{_fmt_indian_currency(prod)} ({_fmt_num(prod)})" if is_money else f"{_fmt_num(prod)} {unit}".strip()
        return {
            "kind": "direct_multiply",
            "steps": [f"{_fmt_num(a)} × {_fmt_num(b)} = {res_str}"],
            "values": [prod],
            "evidence_text": f"📐 गुणाकार गणित: {_fmt_num(a)} × {_fmt_num(b)} = {res_str}.",
        }

    return None


def analyze_weather_pest_condition(query: str) -> str | None:
    """Provide grounded agronomic micro-climate threshold evidence when query specifies temp + RH."""
    q = (query or "").translate(_DEV_NUM_TRANS)
    ql = q.lower()
    t_m = re.search(r"(\d+(?:\.\d+)?)\s*°?\s*c\b", ql)
    rh_m = re.search(r"(?:आर्द्रता|humidity|rh)\D{0,10}(\d+(?:\.\d+)?)\s*%", ql)
    if not (t_m and rh_m):
        return None
    temp_c = float(t_m.group(1))
    rh = float(rh_m.group(1))
    high_risk = temp_c >= 26.0 and rh >= 75.0
    if "तुडतुडे" in ql or "hopper" in ql or "bph" in ql or "भात" in ql or "rice" in ql:
        verdict = "होय (High BPH Outbreak Risk)" if high_risk else "मध्यम/कमी धोका"
        return (
            f"🌡️ हवामान-कीड विश्लेषण: तापमान { _fmt_num(temp_c) }°C व आर्द्रता { _fmt_num(rh) }% असल्यास "
            f"भात तुडतुडे (BPH) प्रादुर्भाव वेगाने वाढतो — {verdict}. "
            "उपाय: शेतातील पाणी निचरा करा (AWD), दाट पिकात पाट सोडा व खोडाच्या बुडाशी शिफारशीत कीटकनाशक फवारा."
        )
    if high_risk:
        return (
            f"🌡️ हवामान-रोग विश्लेषण: { _fmt_num(temp_c) }°C तापमान व { _fmt_num(rh) }% जास्त आर्द्रता बुरशीजन्य व रसशोषक किडींसाठी अनुकूल आहे — होय, नियमित सर्वेक्षण व उपाय आवश्यक."
        )
    return None


_MARKET_QUERY_RE = re.compile(
    r"(?:mandi|market|apmc|price|rate|bhav|भाव|बाजारभाव|दर|मंडी|क्विंटल)",
    re.I,
)
_DISTRICT_ALIASES: dict[str, str] = {
    "pune": "Pune", "पुणे": "Pune",
    "nashik": "Nashik", "नाशिक": "Nashik",
    "lasalgaon": "Nashik", "लासलगाव": "Nashik",
    "pimpalgaon": "Nashik", "पिंपळगाव": "Nashik",
    "nagpur": "Nagpur", "नागपूर": "Nagpur", "नागपुर": "Nagpur",
    "solapur": "Solapur", "सोलापूर": "Solapur", "सोलापुर": "Solapur",
    "kolhapur": "Kolhapur", "कोल्हापूर": "Kolhapur",
    "satara": "Satara", "सातारा": "Satara",
    "sangli": "Sangli", "सांगली": "Sangli",
    "ahmednagar": "Ahmednagar", "अहमदनगर": "Ahmednagar",
    "latur": "Latur", "लातूर": "Latur",
    "jalgaon": "Jalgaon", "जळगाव": "Jalgaon",
    "akola": "Akola", "अकोला": "Akola",
    "amravati": "Amravati", "अमरावती": "Amravati",
    "baramati": "Pune", "बारामती": "Pune",
}


def fetch_live_market_tool(query: str, *, session_location: str | None = None) -> dict[str, Any] | None:
    """Resolve live Agmarknet/data.gov.in or curated KB market prices for mandi queries."""
    q = (query or "").strip()
    if not q or not _MARKET_QUERY_RE.search(q):
        return None
    ql = q.lower()
    crop: str | None = None
    try:
        from core.taxonomy.aliases import resolve_crops_smart

        crops = resolve_crops_smart(q)
        crop = crops[0] if crops else None
    except Exception:
        crop = None

    district: str | None = None
    for k, dist in _DISTRICT_ALIASES.items():
        if k in ql or k in q:
            district = dist
            break
    if not district and session_location:
        s_low = session_location.lower()
        district = _DISTRICT_ALIASES.get(s_low, session_location)

    if not crop and not district:
        return None

    try:
        from products.farmer.live_feeds.market_feed import market_feed

        rows = market_feed.get_market_prices(crop=crop, district=district)
        if not rows and district:
            rows = market_feed.get_market_prices(crop=crop, district=None)
    except Exception:
        return None

    if not rows:
        return None

    top = rows[0]
    mode = str(top.get("acquisition_mode") or top.get("source_mode") or "local_kb_fallback")
    mandi_name = top.get("mandi") or top.get("market") or top.get("district") or district or "Maharashtra"
    modal = top.get("modal_price_rs_quintal") or top.get("modal_price") or ""
    min_p = top.get("min_price_rs_quintal") or top.get("min_price") or ""
    max_p = top.get("max_price_rs_quintal") or top.get("max_price") or ""
    c_name = top.get("crop") or crop or ""
    c_mr = top.get("crop_mr") or ""
    crop_disp = f"{c_name} ({c_mr})" if c_mr else str(c_name)
    tag = "LIVE APMC Feed" if mode == "live_api" else "Curated Market Snapshot (offline fallback)"
    req_dist_note = ""
    actual_dist = str(top.get("district") or "")
    if district and actual_dist and district.lower() not in actual_dist.lower():
        req_dist_note = f" (No live {c_name} arrivals reported today in {district} APMC; nearest live mandi bhav)"
    ev = (
        f"Mandi Price [{tag}]{req_dist_note}: {crop_disp} at {mandi_name}, {actual_dist or district or ''} — "
        f"Min ₹{min_p}, Modal ₹{modal}, Max ₹{max_p} per quintal"
        + (f" (Date: {top.get('date')})" if top.get("date") else "")
        + "."
    )
    return {
        "kind": "market_price_feed",
        "acquisition_mode": mode,
        "crop": crop,
        "district": district,
        "records": rows[:3],
        "evidence_text": ev,
    }


def scale_acreage_hint(query: str, acres: float | None) -> str | None:
    """Provide grounded acreage reminder when user asks per-acre rates with stored land size."""
    if not acres or acres <= 0:
        return None
    q = (query or "").translate(_DEV_NUM_TRANS)
    ql = q.lower()
    if re.search(r"\d+(?:\.\d+)?\s*(?:एकर|acre|हेक्टर|hectare)", ql):
        return None
    if any(k in ql for k in ("प्रति एकर", "एकरी", "per acre", "dap", "युरिया", "urea", "बियाणे", "seed", "सापळा", "trap", "खत", "ठिबक")):
        return f"Farmer land profile = {_fmt_num(float(acres))} acre(s); multiply per-acre dose × {_fmt_num(float(acres))} when calculating farm total."
    return None
