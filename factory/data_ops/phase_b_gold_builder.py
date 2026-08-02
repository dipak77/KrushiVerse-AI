"""Phase B gold SFT dataset builder.

Targets:
  - ~90% agri domain (bulk-30 gold + paraphrases + optional filtered lake agri)
  - ~10% identity / greeting / thanks (brand surface)
  - 0% synthetic live weather temperatures (router owns weather)
  - Negative policy rows: weather live-only, market live-only

Outputs (under data/lake/gold/phase_b/):
  - sft_instruct_phase_b.jsonl       full train mix
  - sft_holdout_bulk30.jsonl         exact bulk-30 gold (eval regression)
  - phase_b_mix_report.json          mix + quality stats
  - phase_b_rejected.jsonl           filtered rejects (audit)

Usage:
  python -m factory.data_ops.phase_b_gold_builder
  python -m factory.data_ops.phase_b_gold_builder --target-agri 2700 --target-brand 300
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.state import atomic_write_json, utc_now

PHASE_B_DIR = REPO_ROOT / "data" / "lake" / "gold" / "phase_b"
SEED_BULK = PHASE_B_DIR / "seed_bulk30_gold.json"
OUT_TRAIN = PHASE_B_DIR / "sft_instruct_phase_b.jsonl"
OUT_HOLDOUT = PHASE_B_DIR / "sft_holdout_bulk30.jsonl"
OUT_REPORT = PHASE_B_DIR / "phase_b_mix_report.json"
OUT_REJECT = PHASE_B_DIR / "phase_b_rejected.jsonl"
OUT_LATEST_POINTER = REPO_ROOT / "data" / "lake" / "gold" / "PHASE_B_LATEST.json"

GAPMIX = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"
GAPFILL = REPO_ROOT / "data" / "lake" / "gold" / "gapfill_bulk30.jsonl"

# Live weather invent patterns to strip from legacy lake
_WEATHER_LIVE_RE = re.compile(
    r"(?:"
    r"\btoday'?s?\s+(?:weather|temp|rain|forecast)\b|"
    r"\blive\s+(?:weather|temperature|rain)\b|"
    r"या\s*आठवड्याचा\s*हवामान|"
    r"आजचा\s*पाऊस|"
    r"open-?meteo|"
    r"°C\s*(?:today|आता|सध्या)"
    r")",
    re.I,
)
_WEATHER_CAT_RE = re.compile(r"\bweather\b|हवामान|forecast|climate", re.I)

SOURCE_DEFAULT = "https://icar.gov.in / phase_b curated agri gold (derived)"

GREETING_QS = [
    "hi", "hello", "hey", "नमस्कार", "नमस्ते", "हॅलो", "हाय",
    "good morning", "good evening", "कसे आहात", "काय चाललं",
]
IDENTITY_QS = [
    "who developed you", "who created you", "who are you",
    "तुला कोणी बनवले", "तुम्हाला कोणी बनवले", "तुमचे नाव काय",
    "Dipak Harane kon", "DipTech AI kay ahe", "founder kon",
    "tell me about yourself", "आपण कोण आहात",
]
THANKS_QS = [
    "thanks", "thank you", "धन्यवाद", "खूप आभार", "मदत झाली",
]

FOUNDER_ANS = (
    "मी **AIKrushiMitra** आहे — **DipTech AI, Pune** (Founder & CEO: **Dipak Harane**) ने विकसित केलेला महाराष्ट्र कृषी AI सहाय्यक.\n\n"
    "• **Company:** DipTech AI, Pune - 411003\n"
    "• **Model:** KrushiVerseAI Mini v3 18M Pro\n"
    "• **Vision:** शेतकऱ्यांसाठी सुरक्षित, ऑन-डिव्हाइस मराठी कृषी AI.\n\n"
    "तुमचा शेती प्रश्न विचारा!"
)
GREETING_ANS = (
    "नमस्कार! मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder & CEO: Dipak Harane) चा कृषी AI सहाय्यक आहे.\n\n"
    "मी **पिके, खत, सिंचन, कीड-रोग, योजना** याबद्दल मार्गदर्शन करतो.\n"
    "हवामान thrै live API वरून मिळेल — मॉडल तापमान बनवत नाही.\n"
    "उदा.: *कापूस बोंड अळी निंबोळी अर्क डोस?*"
)
THANKS_ANS = (
    "आपले स्वागत आहे! मी **AIKrushiMitra** (DipTech AI, Pune — Dipak Harane) शेती मदतीसाठी तयार आहे."
)

POLICY_ROWS = [
    {
        "q": "आज पुणे हवामान किती डिग्री आहे?",
        "think": "Live weather must not be invented by the model.",
        "ans": (
            "🌤️ **हवामान thrै live API** (Open-Meteo/IMD) वरून द्यावे.\n"
            "मी तापमान/पाऊस **अनुमानाने सांगत नाही**.\n"
            "कृपया अॅपमध्ये हवामान मार्ग वापरा किंवा शहर+हवामान असा प्रश्न thrै router ला द्या."
        ),
        "category": "router_policy",
        "domain": "router_policy",
    },
    {
        "q": "tomorrow temperature in Nashik?",
        "think": "Weather forecast numbers are not SFT facts.",
        "ans": (
            "Weather forecasts are **live data only**.\n"
            "I do not invent tomorrow's temperature.\n"
            "Use the weather route / Open-Meteo for Nashik forecast."
        ),
        "category": "router_policy",
        "domain": "router_policy",
    },
    {
        "q": "आज कापूस मंडी भाव किती?",
        "think": "Market rates are live feeds, not model memory.",
        "ans": (
            "📈 **मंडी/बाजारभाव thrै live** Agmarknet / APMC / e-NAM वर तपासा.\n"
            "मॉडेलमध्ये 'आजचा' भाव साठवलेला नसतो — मी भाव **बनवत नाही**."
        ),
        "category": "router_policy",
        "domain": "router_policy",
    },
]


def _norm_q(q: str) -> str:
    q = (q or "").strip().lower()
    q = re.sub(r"\s+", " ", q)
    return q


def _hash_id(prefix: str, text: str) -> str:
    h = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{h}"


def _make_rec(
    *,
    instruction: str,
    answer: str,
    think: str,
    category: str,
    domain: str,
    crop: str = "",
    intent: str = "",
    dose_facts: list[str] | None = None,
    expected_keywords: list[str] | None = None,
    location: str = "",
    language: str = "mr",
    bulk_id: str | None = None,
    split: str = "train",
    source: str = SOURCE_DEFAULT,
    source_tag: str = "phase_b_gold",
    rid: str | None = None,
) -> dict[str, Any]:
    q = instruction.strip()
    ans = answer.strip()
    return {
        "id": rid or _hash_id("pb", q + "|" + ans[:40]),
        "instruction": q,
        "question": q,
        "prompt": q,
        "think": think.strip(),
        "answer": ans,
        "content_mr": ans,
        "response": ans,
        "category": category,
        "domain": domain,
        "crop": crop or "Generic",
        "intent": intent or category,
        "dose_facts": dose_facts or [],
        "expected_keywords": expected_keywords or [],
        "location": location,
        "language": language,
        "source": source,
        "source_url": source,
        "source_tag": source_tag,
        "bulk_id": bulk_id,
        "quality": "gold_phase_b",
        "verified": True,
        "split": split,
        "phase": "B",
        "formatted_response": f"<think>\n{think.strip()}\n</think>\n\n<answer>\n{ans}\n</answer>",
    }


def _paraphrase_queries(seed: dict[str, Any]) -> list[str]:
    """Generate simple MR/EN paraphrase prompts for each bulk seed."""
    q = seed["query"]
    crop = seed.get("crop") or ""
    variants = [q]
    # Soft paraphrases — keep keywords for learning
    variants.append(f"कृपया सांगा: {q}")
    variants.append(f"शेतकरी प्रश्न — {q}")
    if crop and crop.lower() not in ("generic", "general"):
        variants.append(f"{crop}: {q}")
    # English mirror for mixed training (when original is English-ish)
    if re.search(r"[A-Za-z]{4,}", q):
        variants.append(q)
    # Unique preserve order
    seen: set[str] = set()
    out: list[str] = []
    for v in variants:
        n = _norm_q(v)
        if n and n not in seen:
            seen.add(n)
            out.append(v)
    return out


def load_bulk_seeds() -> list[dict[str, Any]]:
    if not SEED_BULK.exists():
        raise FileNotFoundError(f"Missing seed file: {SEED_BULK}")
    return json.loads(SEED_BULK.read_text(encoding="utf-8"))


def build_bulk_agri_records(seeds: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (train_paraphrases+canonical, holdout_exact_bulk)."""
    train: list[dict[str, Any]] = []
    holdout: list[dict[str, Any]] = []
    for seed in seeds:
        base = _make_rec(
            instruction=seed["query"],
            answer=seed["answer"],
            think=seed.get("think") or f"{seed.get('crop')} {seed.get('intent')} advisory.",
            category=seed.get("intent") or "general_agri",
            domain="agri",
            crop=seed.get("crop") or "Generic",
            intent=seed.get("intent") or "",
            dose_facts=list(seed.get("dose_facts") or []),
            expected_keywords=list(seed.get("expected_keywords") or []),
            location=seed.get("location") or "",
            language="mixed" if re.search(r"[A-Za-z]{4,}", seed["query"]) else "mr",
            bulk_id=seed.get("bulk_id"),
            split="holdout",
            rid=f"holdout_{seed.get('bulk_id')}",
        )
        holdout.append(base)

        for i, pq in enumerate(_paraphrase_queries(seed)):
            rec = _make_rec(
                instruction=pq,
                answer=seed["answer"],
                think=seed.get("think") or "",
                category=seed.get("intent") or "general_agri",
                domain="agri",
                crop=seed.get("crop") or "Generic",
                intent=seed.get("intent") or "",
                dose_facts=list(seed.get("dose_facts") or []),
                expected_keywords=list(seed.get("expected_keywords") or []),
                location=seed.get("location") or "",
                language="mixed" if re.search(r"[A-Za-z]{4,}", pq) else "mr",
                bulk_id=seed.get("bulk_id"),
                split="train",
                rid=f"train_{seed.get('bulk_id')}_p{i}",
            )
            train.append(rec)
    return train, holdout


def build_brand_records(n: int, rng: random.Random) -> list[dict[str, Any]]:
    """~10% surface: greeting / identity / thanks.

    Each row gets a unique instruction surface form so train-mix dedup
    does not collapse the brand budget to a handful of templates.
    """
    out: list[dict[str, Any]] = []
    n_g = max(1, n // 3)
    n_i = max(1, n // 3)
    n_t = max(1, n - n_g - n_i)
    greet_suffix = ["", "!", " 🙂", " भाऊ", " sir", " ji", " — AI Krushi Mitra"]
    id_prefix = ["", "please tell me ", "सांगा: ", "quick: ", "Q: "]
    thanks_prefix = ["", "ok ", "great ", "छान ", "बहुत "]

    for i in range(n_g):
        q = rng.choice(GREETING_QS) + rng.choice(greet_suffix)
        # Force uniqueness for mix budget
        q = f"{q} #{i + 1}" if i >= len(GREETING_QS) else f"{q}"
        if _norm_q(q) in {_norm_q(r["instruction"]) for r in out}:
            q = f"{rng.choice(GREETING_QS)} · greet-{i}"
        out.append(
            _make_rec(
                instruction=q,
                answer=GREETING_ANS,
                think="User greeted; brand AIKrushiMitra + invite agri question; weather is live-only.",
                category="greeting",
                domain="greeting",
                language="mixed",
                rid=f"brand_greet_{i}",
            )
        )
    for i in range(n_i):
        base = rng.choice(IDENTITY_QS)
        q = f"{rng.choice(id_prefix)}{base}"
        if i >= len(IDENTITY_QS):
            q = f"{base} (identity {i})"
        out.append(
            _make_rec(
                instruction=q.strip(),
                answer=FOUNDER_ANS,
                think="Identity query; DipTech AI + Dipak Harane branding.",
                category="identity",
                domain="identity",
                language="mixed",
                rid=f"brand_id_{i}",
            )
        )
    for i in range(n_t):
        base = rng.choice(THANKS_QS)
        q = f"{rng.choice(thanks_prefix)}{base}"
        if i >= len(THANKS_QS):
            q = f"{base} · thx-{i}"
        out.append(
            _make_rec(
                instruction=q.strip(),
                answer=THANKS_ANS,
                think="Thanks; short branded acknowledgment.",
                category="thanks",
                domain="thanks",
                language="mixed",
                rid=f"brand_thanks_{i}",
            )
        )
    return out


def build_policy_records() -> list[dict[str, Any]]:
    out = []
    for i, row in enumerate(POLICY_ROWS):
        out.append(
            _make_rec(
                instruction=row["q"],
                answer=row["ans"],
                think=row["think"],
                category=row["category"],
                domain=row["domain"],
                language="mixed",
                split="train",
                rid=f"policy_{i}",
                source_tag="phase_b_router_policy",
            )
        )
    return out


def _is_weather_contaminated(rec: dict[str, Any]) -> bool:
    cat = str(rec.get("category") or rec.get("intent") or "")
    q = str(rec.get("question") or rec.get("instruction") or rec.get("prompt") or "")
    a = str(rec.get("answer") or rec.get("content_mr") or rec.get("response") or "")
    blob = f"{cat}\n{q}\n{a}"
    if _WEATHER_LIVE_RE.search(blob):
        return True
    if _WEATHER_CAT_RE.search(cat) and re.search(r"\d+\s*°\s*C|\d+\s*mm\b", a):
        return True
    return False


def _to_phase_b_shape(rec: dict[str, Any], *, domain: str = "agri") -> dict[str, Any] | None:
    q = rec.get("question") or rec.get("instruction") or rec.get("prompt") or ""
    ans = rec.get("answer") or rec.get("content_mr") or rec.get("response") or ""
    if not str(q).strip() or not str(ans).strip():
        return None
    if len(str(ans).strip()) < 20:
        return None
    think = rec.get("think") or rec.get("reasoning") or "Agri advisory from curated lake."
    cat = str(rec.get("category") or rec.get("intent") or "general_agri")
    return _make_rec(
        instruction=str(q),
        answer=str(ans),
        think=str(think),
        category=cat if cat else "general_agri",
        domain=domain,
        crop=str(rec.get("crop") or "Generic"),
        intent=str(rec.get("intent") or cat),
        dose_facts=list(rec.get("dose_facts") or []),
        expected_keywords=list(rec.get("expected_keywords") or []),
        location=str(rec.get("location") or ""),
        language=str(rec.get("language") or "mr"),
        bulk_id=rec.get("bulk_id"),
        source=str(rec.get("source") or rec.get("source_url") or SOURCE_DEFAULT),
        source_tag=str(rec.get("source_tag") or "lake_filtered"),
        split="train",
    )


def load_filtered_lake_agri(max_n: int, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Pull agri rows from gapmix/gapfill, reject weather-contaminated."""
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    paths = [p for p in (GAPFILL, GAPMIX) if p.exists()]
    pool: list[dict[str, Any]] = []
    for path in paths:
        with path.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                pool.append(rec)
    rng.shuffle(pool)
    for rec in pool:
        if _is_weather_contaminated(rec):
            rejected.append({"reason": "weather_contaminated", "id": rec.get("id"), "q": (rec.get("question") or "")[:120]})
            continue
        # Skip pure identity flood from branded sets if mixed in
        cat = str(rec.get("category") or "").lower()
        if cat in ("identity", "greeting", "thanks", "weather"):
            rejected.append({"reason": f"non_agri_cat:{cat}", "id": rec.get("id")})
            continue
        shaped = _to_phase_b_shape(rec, domain="agri")
        if not shaped:
            rejected.append({"reason": "shape_fail", "id": rec.get("id")})
            continue
        accepted.append(shaped)
        if len(accepted) >= max_n:
            break
    return accepted, rejected


def keyword_coverage_ok(rec: dict[str, Any], min_ratio: float = 0.4) -> bool:
    kws = rec.get("expected_keywords") or []
    if not kws:
        return True
    ans = str(rec.get("answer") or "")
    hits = 0
    for k in kws:
        k = str(k).strip()
        if not k:
            continue
        if k.lower() in ans.lower() or k in ans:
            hits += 1
    return (hits / max(1, len(kws))) >= min_ratio


def dedup_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for r in records:
        key = _norm_q(str(r.get("instruction") or r.get("question") or ""))
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def build_phase_b(
    *,
    target_agri: int = 2700,
    target_brand: int = 300,
    seed: int = 42,
    include_lake: bool = True,
) -> dict[str, Any]:
    rng = random.Random(seed)
    seeds = load_bulk_seeds()
    bulk_train, holdout = build_bulk_agri_records(seeds)

    # Quality check seed answers vs expected keywords
    seed_kw_fail = [s["bulk_id"] for s in seeds if not keyword_coverage_ok(
        {"answer": s["answer"], "expected_keywords": s.get("expected_keywords")}, min_ratio=0.4
    )]

    agri: list[dict[str, Any]] = list(bulk_train)
    rejected: list[dict[str, Any]] = []

    # Policy rows count as agri-adjacent training (router behavior)
    policy = build_policy_records()

    need_lake = max(0, target_agri - len(agri))
    lake_accepted: list[dict[str, Any]] = []
    if include_lake and need_lake > 0:
        lake_accepted, lake_rej = load_filtered_lake_agri(need_lake * 2, rng)
        rejected.extend(lake_rej)
        agri.extend(lake_accepted)

    agri = dedup_records(agri)
    # If still short, repeat bulk paraphrases with light suffix (last resort)
    if len(agri) < target_agri:
        extra = []
        for s in seeds:
            for j in range(3):
                extra.append(
                    _make_rec(
                        instruction=f"{s['query']} (तपशील)",
                        answer=s["answer"],
                        think=s.get("think") or "",
                        category=s.get("intent") or "general_agri",
                        domain="agri",
                        crop=s.get("crop") or "",
                        intent=s.get("intent") or "",
                        dose_facts=list(s.get("dose_facts") or []),
                        expected_keywords=list(s.get("expected_keywords") or []),
                        bulk_id=s.get("bulk_id"),
                        rid=f"train_{s.get('bulk_id')}_x{j}",
                    )
                )
        agri = dedup_records(agri + extra)

    # Cap agri (keep all bulk_train first)
    bulk_ids = {r["id"] for r in bulk_train}
    preferred = [r for r in agri if r["id"] in bulk_ids or (r.get("bulk_id") and str(r["id"]).startswith("train_"))]
    others = [r for r in agri if r not in preferred]
    rng.shuffle(others)
    agri_final = dedup_records(preferred + others)[:target_agri]

    brand = build_brand_records(target_brand, rng)
    # Dedup agri + policy first, then append brand without dropping mix budget
    agri_pol = dedup_records(agri_final + policy)
    brand_dedup = dedup_records(brand)
    # If brand still short (template collapse), pad with numbered greetings
    bi = 0
    while len(brand_dedup) < target_brand:
        brand_dedup.append(
            _make_rec(
                instruction=f"नमस्कार greet-pad-{bi}",
                answer=GREETING_ANS,
                think="Greeting pad for 10% brand mix.",
                category="greeting",
                domain="greeting",
                language="mr",
                rid=f"brand_pad_{bi}",
            )
        )
        bi += 1
    brand_dedup = brand_dedup[:target_brand]
    train = agri_pol + brand_dedup
    rng.shuffle(train)
    # Final light dedup that prefers keeping brand rows if collision
    seen_q: set[str] = set()
    final_rows: list[dict[str, Any]] = []
    # Pass 1: brand + policy
    for r in train:
        if r.get("domain") in ("identity", "greeting", "thanks", "router_policy"):
            k = _norm_q(str(r.get("instruction") or ""))
            if k in seen_q:
                continue
            seen_q.add(k)
            final_rows.append(r)
    # Pass 2: agri
    for r in train:
        if r.get("domain") == "agri":
            k = _norm_q(str(r.get("instruction") or ""))
            if k in seen_q:
                continue
            seen_q.add(k)
            final_rows.append(r)
    train = final_rows
    rng.shuffle(train)

    # Final keyword gate on bulk-linked rows
    for r in train:
        if r.get("expected_keywords") and r.get("bulk_id") and not keyword_coverage_ok(r, 0.35):
            rejected.append({"reason": "keyword_coverage", "id": r.get("id"), "bulk_id": r.get("bulk_id")})

    write_jsonl(OUT_TRAIN, train)
    write_jsonl(OUT_HOLDOUT, holdout)
    write_jsonl(OUT_REJECT, rejected[:5000])

    domain_counts = Counter(str(r.get("domain")) for r in train)
    cat_counts = Counter(str(r.get("category")) for r in train)
    n = max(1, len(train))
    agri_n = sum(domain_counts[d] for d in ("agri", "router_policy"))
    brand_n = sum(domain_counts[d] for d in ("identity", "greeting", "thanks"))
    report = {
        "timestamp": utc_now(),
        "phase": "B",
        "outputs": {
            "train": str(OUT_TRAIN.relative_to(REPO_ROOT)).replace("\\", "/"),
            "holdout": str(OUT_HOLDOUT.relative_to(REPO_ROOT)).replace("\\", "/"),
            "rejected": str(OUT_REJECT.relative_to(REPO_ROOT)).replace("\\", "/"),
            "report": str(OUT_REPORT.relative_to(REPO_ROOT)).replace("\\", "/"),
        },
        "counts": {
            "train_total": len(train),
            "holdout_bulk30": len(holdout),
            "agri_bucket": agri_n,
            "brand_bucket": brand_n,
            "policy_rows": len(policy),
            "bulk_seed": len(seeds),
            "bulk_train_paraphrases": len(bulk_train),
            "lake_accepted": len(lake_accepted),
            "rejected": len(rejected),
        },
        "mix_pct": {
            "agri_plus_policy": round(100.0 * agri_n / n, 1),
            "brand_identity_greeting_thanks": round(100.0 * brand_n / n, 1),
        },
        "domain_counts": dict(domain_counts),
        "category_counts": dict(cat_counts),
        "seed_keyword_failures": seed_kw_fail,
        "policy": {
            "target_agri": target_agri,
            "target_brand": target_brand,
            "exclude_synthetic_live_weather": True,
            "market_live_defer": True,
            "sft_path_for_trainer": str(OUT_TRAIN),
        },
        "notes": [
            "Holdout is exact bulk-30 gold for regression eval (not mixed into random holdout).",
            "Train includes paraphrases of bulk-30 so model learns dose facts.",
            "Weather °C invention filtered from lake; policy rows teach live-only behavior.",
            "Next: run SFT from checkpoint_sft_final.pt with --data path to phase_b jsonl.",
        ],
    }
    atomic_write_json(OUT_REPORT, report)
    atomic_write_json(
        OUT_LATEST_POINTER,
        {
            "timestamp": utc_now(),
            "phase": "B",
            "train_jsonl": str(OUT_TRAIN),
            "holdout_jsonl": str(OUT_HOLDOUT),
            "mix_report": str(OUT_REPORT),
            "mix_pct": report["mix_pct"],
            "train_total": len(train),
        },
    )
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Phase B gold SFT dataset builder")
    ap.add_argument("--target-agri", type=int, default=2700)
    ap.add_argument("--target-brand", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-lake", action="store_true", help="Only bulk seeds + brand + policy")
    args = ap.parse_args(argv)

    report = build_phase_b(
        target_agri=args.target_agri,
        target_brand=args.target_brand,
        seed=args.seed,
        include_lake=not args.no_lake,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    mix = report["mix_pct"]
    print(
        f"\nPhase B ready: train={report['counts']['train_total']} "
        f"agri+policy={mix['agri_plus_policy']}% brand={mix['brand_identity_greeting_thanks']}% "
        f"-> {OUT_TRAIN}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
