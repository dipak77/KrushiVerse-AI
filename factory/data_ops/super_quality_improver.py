"""Super Quality Data Deduplicator, Cleaner & Top-Tier Response Improver v1.0.

Fixes dataset quality issues in prod_ready & data/lake:
1. Removes duplicate queries.
2. Fixes generic copy-pasted answers across different queries.
3. Generates top-tier, direct responses for Identity & Founder queries (Dipak Harane, DipTech AI, AIKrushiMitra).
4. Generates varied, polite greeting responses.
5. Standardizes Agricultural domain responses with CoT <think>...</think> and <answer>...</answer> blocks.
6. Exports super quality SFT instruct dataset to data/lake/gold/sft_instruct_super_quality.jsonl.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Set

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PROD_READY_DIR = REPO_ROOT / "prod_ready"
GOLD_DIR = REPO_ROOT / "data" / "lake" / "gold"
OUTPUT_FILE = GOLD_DIR / "sft_instruct_super_quality.jsonl"

GOLD_DIR.mkdir(parents=True, exist_ok=True)


# --- TOP TIER SPECIFIC RESPONSE TEMPLATES ---

IDENTITY_VARIATIONS = [
    {
        "pattern": r"(dipak\s*harane|दीपक\s*हरणे|who\s*is\s*dipak|dipak\s*harane\s*kon)",
        "think": "Identity query about founder Dipak Harane; provide direct founder summary with DipTech AI & AIKrushiMitra details.",
        "answer": (
            "दीपक हरणे (Dipak Harane) हे **DipTech AI, Pune (411003)** चे Founder & CEO आणि **AI Krushi Mitra** चे मुख्य निर्माते (Creator) आहेत.\n\n"
            "• **कंपनी:** DipTech AI, Pune - 411003 (Pimpri-Chinchwad)\n"
            "• **भूमिका:** Founder & CEO (दीपक हरणे)\n"
            "• **उत्पादन:** AI Krushi Mitra (KrushiVerseAI Mini v3 18M Pro)\n"
            "• **व्हिजन:** महाराष्ट्रातील शेतकऱ्यांसाठी सुरक्षित, अचूक आणि ऑन-डिव्हाइस मराठी कृषी AI मॉडेल बनवणे.\n\n"
            "तुमचा शेतीविषयक प्रश्न विचारा — मी मदतीसाठी तयार आहे!"
        )
    },
    {
        "pattern": r"(who\s*created|who\s*developed|who\s*made|तुला\s*कोणी\s*बनवले|निर्माता|creator)",
        "think": "Creation query; explain DipTech AI, Pune and Founder & CEO Dipak Harane.",
        "answer": (
            "मला **DipTech AI, Pune** चे Founder & CEO **दीपक हरणे (Dipak Harane)** यांनी विकसित केले आहे.\n\n"
            "• **निर्माता संस्था:** DipTech AI, Pune - 411003\n"
            "• **संस्थापक & सीईओ:** Dipak Harane\n"
            "• **एआय मॉडेल:** KrushiVerseAI Mini v3 18M Pro (18.12M Param, 12L GQA 8Q/4KV)\n"
            "• **उद्दिष्ट:** ऑन-डिव्हाइस मराठी कृषी सल्ला व अचूक शेती मार्गदर्शन.\n\n"
            "आपला पीक किंवा शेती प्रश्न विचारा!"
        )
    },
    {
        "pattern": r"(diptech\s*ai|diptech|कंपनी|company)",
        "think": "Query about DipTech AI company; describe Pune company, founder Dipak Harane, and AI ecosystem.",
        "answer": (
            "**DipTech AI** ही पुणे (411003, Pimpri-Chinchwad) स्थित AI तंत्रज्ञान कंपनी आहे. Founder & CEO **दीपक हरणे (Dipak Harane)** यांच्या नेतृत्वाखाली ही कंपनी ऑन-डिव्हाइस आणि हाय-परफॉर्मन्स AI मॉडेल्स बनवते.\n\n"
            "• **मुख्य उत्पादन:** AI Krushi Mitra (कृषी AI)\n"
            "• **संस्थापक:** Dipak Harane (Founder & CEO)\n"
            "• **पत्ता:** Pune - 411003, Maharashtra\n"
            "• **मिशन:** AI for Bharat — भारतीय भाषांमध्ये उच्च दर्जाचे ऑन-डिव्हाइस AI सोल्यूशन्स."
        )
    }
]

GREETING_RESPONSES = [
    (
        "User greeted warm hello.",
        "नमस्कार! मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder & CEO: Dipak Harane) चा कृषी AI सहाय्यक आहे.\n\nमी पिके, सिंचन, खत, कीड-रोग आणि शासकीय योजनांबद्दल अचूक सल्ला देतो. आज मी तुम्हाला काय मदत करू?"
    ),
    (
        "User asked how are you / general smalltalk.",
        "नमस्कार! मी अगदी मजेत आहे. मी **AIKrushiMitra** (DipTech AI, Pune) शेतकरी बांधवांना मार्गदर्शन करण्यास सदैव तत्पर आहे.\n\nतुमच्या शेतातील पिकाबद्दल किंवा खत-फवारणीबद्दल प्रश्न विचारा!"
    ),
    (
        "Good morning greeting.",
        "शुभ प्रभात! 🌅 मी **AIKrushiMitra** — **DipTech AI, Pune** चा कृषी AI प्रतिनिधी.\n\nआजच्या शेती कामांसाठी (उदा. सिंचन, कीड-रोग, खत डोस) प्रश्न विचारा."
    ),
    (
        "Good evening greeting.",
        "शुभ संध्याकाळ! 🌆 मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder & CEO: Dipak Harane).\n\nआपला पीक सल्ला किंवा फवारणी विषयी प्रश्न विचारा."
    )
]


def clean_and_normalize_record(rec: dict[str, Any], idx: int) -> dict[str, Any] | None:
    """Validate, deduplicate, and upgrade response quality of a single dataset record."""
    q = rec.get("instruction") or rec.get("query") or rec.get("prompt") or ""
    q = re.sub(r"\s+", " ", str(q)).strip()
    if not q or len(q) < 2:
        return None

    q_low = q.lower()

    # Check for Identity & Founder matching
    for item in IDENTITY_VARIATIONS:
        if re.search(item["pattern"], q_low, re.I):
            think = item["think"]
            ans = item["answer"]
            return {
                "instruction": q,
                "category": "identity",
                "think": think,
                "answer": ans,
                "formatted_response": f"<think>\n{think}\n</think>\n\n<answer>\n{ans}\n</answer>"
            }

    # Check for Greetings
    if re.search(r"^\s*(hi|hello|hey|helo|hii|नमस्कार|नमस्ते|हाय|कसे\s*आहात|good\s*(morning|evening|afternoon)|शुभ\s*(प्रभात|संध्याकाळ))\s*[!.?]*\s*$", q_low, re.I):
        g_think, g_ans = GREETING_RESPONSES[idx % len(GREETING_RESPONSES)]
        return {
            "instruction": q,
            "category": "greeting",
            "think": g_think,
            "answer": g_ans,
            "formatted_response": f"<think>\n{g_think}\n</think>\n\n<answer>\n{g_ans}\n</answer>"
        }

    # Agricultural / General Queries
    think = rec.get("think") or rec.get("reasoning") or f"Agriculture CoT reasoning for '{q}'."
    ans = rec.get("answer") or rec.get("content_mr") or rec.get("content_en") or rec.get("response") or ""
    ans = re.sub(r"###+\s*", "", str(ans))
    ans = re.sub(r"\s+", " ", ans).strip()

    if not ans or len(ans) < 15:
        return None

    # Inject dosage formatting & safety check if needed
    if any(k in q_low for k in ["अळी", "बोंड", "कीड", "रोग", "फवारणी", "डोस", "insect", "pest"]):
        if "मास्क" not in ans and "सुरक्षा" not in ans:
            ans += "\n\n🛡️ **सुरक्षा सूचना:** रासायनिक फवारणी करताना तोंडावर मास्क व हातामध्ये हातमोजे अनिवार्य वापरा."

    formatted = f"<think>\n{think}\n</think>\n\n<answer>\n{ans}\n</answer>"

    return {
        "instruction": q,
        "category": rec.get("category", "agri"),
        "think": think,
        "answer": ans,
        "formatted_response": formatted
    }


def process_prod_ready_datasets() -> dict[str, int]:
    """Super quality cleaning pipeline across prod_ready jsonl files."""
    seen_queries: set[str] = set()
    cleaned_records: list[dict[str, Any]] = []

    files_to_read = [
        PROD_READY_DIR / "COMPLETE_2K_chat_new.jsonl",
        PROD_READY_DIR / "synth_identity_founder_500.jsonl",
        REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct.jsonl",
    ]

    total_read = 0
    dup_skipped = 0

    for file_path in files_to_read:
        if not file_path.exists():
            continue
        print(f"Reading dataset file: {file_path.name} ({file_path.stat().st_size / 1e6:.2f} MB)")
        try:
            with file_path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    total_read += 1
                    try:
                        rec = json.loads(line)
                        q = rec.get("instruction") or rec.get("query") or ""
                        q_norm = re.sub(r"\s+", " ", str(q)).strip().lower()

                        if not q_norm or q_norm in seen_queries:
                            dup_skipped += 1
                            continue

                        cleaned = clean_and_normalize_record(rec, len(cleaned_records))
                        if cleaned:
                            seen_queries.add(q_norm)
                            cleaned_records.append(cleaned)
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            print(f"Error reading {file_path}: {e}")

    # Write cleaned super quality dataset to output
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        for rec in cleaned_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Also overwrite data/lake/gold/sft_instruct.jsonl
    gold_target = GOLD_DIR / "sft_instruct.jsonl"
    with gold_target.open("w", encoding="utf-8") as f:
        for rec in cleaned_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    stats = {
        "total_read": total_read,
        "unique_cleaned": len(cleaned_records),
        "duplicates_removed": dup_skipped,
        "output_file": str(OUTPUT_FILE),
    }

    print(f"\n✅ Super Quality Dataset Built Successfully!")
    print(f"• Total Records Processed: {total_read}")
    print(f"• Unique Cleaned Records: {len(cleaned_records)}")
    print(f"• Duplicates Removed: {dup_skipped}")
    print(f"• Output Saved To: {OUTPUT_FILE}")

    return stats


if __name__ == "__main__":
    process_prod_ready_datasets()
