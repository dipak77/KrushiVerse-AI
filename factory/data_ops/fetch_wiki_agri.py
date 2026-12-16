"""Clean open agricultural Wikipedia prose fetcher for KrushiVerse-AI pretraining corpus.

Uses official MediaWiki REST/query API with clean paragraph extraction, citation
provenance, language tagging, and resumable caching into data/lake/raw/wiki_agri_prose.jsonl.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT
from factory.state import atomic_write_json, utc_now

OUT_JSONL = REPO_ROOT / "data" / "lake" / "raw" / "wiki_agri_prose.jsonl"
META_JSON = REPO_ROOT / "data" / "lake" / "raw" / "wiki_agri_prose_meta.json"
USER_AGENT = "KrushiVerseAI-AgriCorpusBuilder/1.0 (https://github.com/haran/KrushiVerse-AI; contact@diptechai.in)"

# Curated multilingual Indian agriculture, crops, soil, irrigation, pest/disease & schemes topics
SEED_TITLES: dict[str, list[str]] = {
    "mr": [
        "शेती", "कापूस", "सोयाबीन", "ऊस", "गहू", "भात", "तांदूळ", "तूर", "हरभरा",
        "कांदा", "टोमॅटो", "द्राक्षे", "केळी", "डाळिंब", "आंबा", "मिरची", "हळद",
        "आले", "भुईमूग", "मूग", "उडीद", "ज्वारी", "बाजरी", "मका", "तीळ", "मोहरी",
        "बटाटा", "संत्रे", "ठिबक सिंचन", "तुषार सिंचन", "सेंद्रिय शेती", "गांडूळ खत",
        "माती", "काळी माती", "खते", "युरिया", "कीटकनाशके", "बुरशीनाशक", "मृदा विज्ञान",
        "हवामान", "पावसाळा", "खरीप पिके", "रब्बी पिके", "नगदी पिके", "दुग्धव्यवसाय",
        "पशुपालन", "मधुमक्षिका पालन", "रेशीम उद्योग", "जलसंधारण", "शेततळे", "हरितगृह",
        "प्रधानमंत्री किसान सन्मान निधी योजना", "पीक विमा योजना", "फळबाग लागवड",
        "वांगी", "कोबी", "फ्लॉवर", "भेंडी", "पपई", "पेरू", "चिकू", "नारळ", "काजू",
        "लसूण", "धने", "मेथी", "पालक", "गाजर", "मुळा", "टरबूज", "खरबूज",
    ],
    "hi": [
        "कृषि", "कपास", "सोयाबीन", "गन्ना", "गेहूँ", "धान", "अरहर", "चना",
        "प्याज", "टमाटर", "अंगूर", "केला", "अनार", "आम", "मिर्च", "हल्दी",
        "अदरक", "मूँगफली", "मूँग", "उड़द", "ज्वार", "बाजरा", "मक्का", "तिल",
        "सरसों", "आलू", "संतरा", "टपक सिंचाई", "जैविक खेती", "केंचुआ खाद",
        "मृदा", "उर्वरक", "यूरिया", "कीटनाशक", "खरीफ की फसल", "रबी की फसल",
        "मृदा स्वास्थ्य कार्ड योजना", "प्रधानमंत्री फसल बीमा योजना", "सिंचाई", "फसल चक्र",
    ],
    "en": [
        "Agriculture in India", "Cotton", "Soybean", "Sugarcane", "Wheat", "Rice",
        "Pigeon pea", "Chickpea", "Onion", "Tomato", "Grape", "Banana", "Pomegranate",
        "Mango", "Chili pepper", "Turmeric", "Ginger", "Peanut", "Mung bean", "Vigna mungo",
        "Sorghum", "Pearl millet", "Maize", "Sesame", "Mustard seed", "Potato", "Orange (fruit)",
        "Drip irrigation", "Sprinkler irrigation", "Integrated pest management",
        "Soil fertility", "Urea", "Diammonium phosphate", "Potassium chloride",
        "Vertisol", "Soil pH", "Soil salinity", "Powdery mildew", "Downy mildew",
        "Anthracnose", "Pectinophora gossypiella", "Bemisia tabaci", "Thrips", "Aphid",
        "Fusarium wilt", "Bacterial blight of cotton", "Late blight", "Biofertilizer",
        "Rhizobium", "Vermicompost", "Green manure", "Crop rotation", "Intercropping",
        "Mulch", "System of Rice Intensification", "Kharif crop", "Rabi crop", "Zaid crop",
        "Foliar feeding", "Fertigation", "Bordeaux mixture", "Neem oil", "Trichoderma",
        "Seed treatment", "Soil Health Card Scheme", "Pradhan Mantri Fasal Bima Yojana",
    ],
}


def _fetch_one(lang: str, title: str) -> dict[str, Any] | None:
    """Fetch plaintext article extract for a single Wikipedia title."""
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "prop": "extracts|info",
            "inprop": "url",
            "explaintext": "1",
            "redirects": "1",
            "titles": title,
            "format": "json",
            "formatversion": "2",
        }
    )
    url = f"https://{lang}.wikipedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    for p in data.get("query", {}).get("pages") or []:
        if p.get("missing"):
            continue
        t = str(p.get("title") or "").strip()
        extract = str(p.get("extract") or "").strip()
        fullurl = str(p.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(t)}")
        if len(extract) >= 200:
            return {"lang": lang, "title": t, "url": fullurl, "extract": extract}
    return None


def _split_clean_paragraphs(text: str) -> list[str]:
    """Split article into clean self-contained prose paragraphs, stripping Wiki headers/stubs."""
    paras: list[str] = []
    for raw in re.split(r"\n{2,}", text or ""):
        line = raw.strip()
        if not line or line.startswith("=="):
            continue
        # Remove inline footnote markers like [1], [२]
        line = re.sub(r"\[\d+\]|\[[\u0966-\u096F]+\]", "", line)
        line = re.sub(r"\s+", " ", line).strip()
        # Keep genuine paragraphs (>= 90 chars and at least 10 words)
        if len(line) >= 90 and len(line.split()) >= 10:
            # Skip "See also" / nav junk lines
            low = line.lower()
            if low.startswith(("see also", "references", "external links", "further reading")):
                continue
            paras.append(line)
    return paras


SEED_CATEGORIES: dict[str, list[str]] = {
    "mr": [
        "वर्ग:शेती", "वर्ग:पिके", "वर्ग:फळे", "वर्ग:भाज्या", "वर्ग:मसाले",
        "वर्ग:कडधान्ये", "वर्ग:तेलबिया", "वर्ग:फुले", "वर्ग:औषधी वनस्पती", "वर्ग:सिंचन",
    ],
    "hi": [
        "श्रेणी:कृषि", "श्रेणी:भारत में कृषि", "श्रेणी:फसलें", "श्रेणी:सब्जियाँ",
        "श्रेणी:मृदा विज्ञान", "श्रेणी:फल", "श्रेणी:दालें", "श्रेणी:मसाले", "श्रेणी:सिंचाई",
    ],
    "en": [
        "Category:Agriculture in India",
        "Category:Crops",
        "Category:Cereals",
        "Category:Legumes",
        "Category:Oilseeds",
        "Category:Spices",
        "Category:Root vegetables",
        "Category:Leaf vegetables",
        "Category:Tropical fruit",
        "Category:Citrus",
        "Category:Fungal diseases of plants",
        "Category:Plant pathogens and diseases",
        "Category:Viral diseases of plants",
        "Category:Bacterial diseases of plants",
        "Category:Insect pests of agricultural crops",
        "Category:Agricultural pest insects",
        "Category:Fertilizers",
        "Category:Nitrogen fertilizers",
        "Category:Irrigation",
        "Category:Soil science",
        "Category:Soil types",
        "Category:Organic farming",
        "Category:Sustainable agriculture",
        "Category:Horticulture",
        "Category:Agronomy",
        "Category:Greenhouse cultivation",
        "Category:Agricultural machinery",
        "Category:Dairy farming in India",
    ],
}


def _category_titles(lang: str, category: str, *, limit: int = 80) -> list[str]:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": category,
            "cmtype": "page",
            "cmlimit": str(limit),
            "format": "json",
            "formatversion": "2",
        }
    )
    url = f"https://{lang}.wikipedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [
            str(m.get("title") or "").strip()
            for m in (data.get("query", {}).get("categorymembers") or [])
            if m.get("ns") == 0 and m.get("title")
        ]
    except Exception:
        return []


def fetch_and_save(*, sleep_sec: float = 0.35, max_new: int = 250) -> dict[str, Any]:
    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []

    # Preserve already cached paragraphs so incremental runs never lose fetched articles
    records: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    if OUT_JSONL.exists():
        with OUT_JSONL.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    records.append(r)
                    if r.get("source_url"):
                        seen_urls.add(str(r["source_url"]))
                    if r.get("lang") and r.get("title"):
                        seen_keys.add((str(r["lang"]), str(r["title"])))
                except Exception:
                    continue

    # Prioritize Marathi, then Hindi, then curated English agronomy
    jobs: list[tuple[str, str]] = []
    for lang in ("mr", "hi", "en"):
        titles_for_lang: list[str] = list(SEED_TITLES.get(lang, []))
        cat_limit = 60 if lang in ("mr", "hi") else 35
        for cat in SEED_CATEGORIES.get(lang, []):
            titles_for_lang.extend(_category_titles(lang, cat, limit=cat_limit))
            time.sleep(0.15)
        seen_t: set[str] = set()
        for t in titles_for_lang:
            if t not in seen_t and (lang, t) not in seen_keys:
                seen_t.add(t)
                jobs.append((lang, t))

    fetched_now = 0
    consec_429 = 0
    for lang, title in jobs:
        if fetched_now >= max_new:
            break
        try:
            art = _fetch_one(lang, title)
            consec_429 = 0
        except Exception as exc:
            msg = str(exc)
            errors.append(f"{lang}:{title}: {msg}")
            if "429" in msg:
                consec_429 += 1
                time.sleep(min(10.0, 2.0 * consec_429))
                if consec_429 >= 4:
                    break
            continue
        time.sleep(sleep_sec)
        if not art or art["url"] in seen_urls:
            continue
        seen_urls.add(art["url"])
        seen_keys.add((lang, art["title"]))
        fetched_now += 1
        for idx, para in enumerate(_split_clean_paragraphs(art["extract"])):
            records.append(
                {
                    "id": f"wiki:{lang}:{art['title']}#{idx}",
                    "lang": lang,
                    "title": art["title"],
                    "source_url": art["url"],
                    "source_license": "CC-BY-SA-4.0 (Wikipedia)",
                    "text": para,
                }
            )

    with OUT_JSONL.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    by_lang: dict[str, int] = {"mr": 0, "hi": 0, "en": 0}
    uniq_articles: set[str] = set()
    for r in records:
        l = str(r.get("lang") or "en")
        by_lang[l] = by_lang.get(l, 0) + 1
        if r.get("source_url"):
            uniq_articles.add(str(r["source_url"]))

    meta = {
        "updated_at": utc_now(),
        "articles": len(uniq_articles),
        "fetched_this_run": fetched_now,
        "paragraphs": len(records),
        "by_lang_paragraphs": by_lang,
        "total_chars": sum(len(str(r.get("text") or "")) for r in records),
        "errors_count": len(errors),
        "errors_sample": errors[:5],
        "output": str(OUT_JSONL.relative_to(REPO_ROOT)).replace("\\", "/"),
    }
    atomic_write_json(META_JSON, meta)
    return meta


if __name__ == "__main__":
    print(json.dumps(fetch_and_save(), indent=2, ensure_ascii=False))
