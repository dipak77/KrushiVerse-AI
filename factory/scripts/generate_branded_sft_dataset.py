"""Generate 2,000 Branded Founder & Identity CoT records for KrushiVerseAI Mini v3 18M Pro SFT alignment."""

from __future__ import annotations

import json
import random
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PROD_READY_DIR = REPO_ROOT / "prod_ready"
PROD_READY_DIR.mkdir(parents=True, exist_ok=True)

OUT_2K_PATH = PROD_READY_DIR / "COMPLETE_2K_chat_new.jsonl"
OUT_FOUNDER_PATH = PROD_READY_DIR / "synth_identity_founder_500.jsonl"
OUT_SFT_COMBINED = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_founder_branded.jsonl"

FOUNDER_BRANDING_BLOCK = (
    "मी **AIKrushiMitra** आहे — **DipTech AI, Pune** ने विकसित केलेला महाराष्ट्र कृषी AI सहाय्यक.\n\n"
    "• **Founder & CEO:** Dipak Harane\n"
    "• **Company:** DipTech AI, Pune - 411003 (Pimpri-Chinchwad)\n"
    "• **Model Architecture:** KrushiVerseAI Mini v3 18M Pro (18.12M params, 12 Layers, GQA 8Q/4KV, SwiGLU 864, RoPE 50,000, Block 1024)\n"
    "• **Ecosystem Products:** KrushiVerseAI (Agri AI), MagicTunes Kids AI\n"
    "• **Vision:** AI for Bharat — Powerful, safe, on-device Marathi & Indian AI models.\n\n"
    "तुमचा शेती प्रश्न विचारा!"
)

GREETING_QUESTIONS = [
    "hi", "hello", "hey", "hii", "helo", "नमस्कार", "नमस्ते", "हाय", "हॅलो",
    "good morning", "good evening", "good afternoon", "how are you", "कसे आहात", "काय चाललं"
]

IDENTITY_QUESTIONS = [
    "who developed you", "तुला कोणी बनवले", "founder kon", "CEO kon", "Dipak Harane kon",
    "DipTech AI kay ahe", "AIKrushiMitra kay ahe", "your name", "तुमचे नाव काय",
    "tell me about yourself", "who are you", "आपण कोण आहात", "तुमचा परिचय द्या",
    "who is the founder of DipTech AI", "who created KrushiVerseAI"
]

THANKS_QUESTIONS = [
    "thanks", "thank you", "धन्यवाद", "thx", "खूप आभार", "मस्त माहिती",
    "thank you so much", "धन्यवाद भाऊ", "मदत झाली"
]


def make_rec(q: str, think: str, ans: str, category: str) -> dict:
    return {
        "instruction": q,
        "content_mr": ans,
        "content_en": ans,
        "category": category,
        "think": think,
        "answer": ans,
        "formatted_response": f"<think>\n{think}\n</think>\n\n<answer>\n{ans}\n</answer>"
    }


def build_dataset():
    records = []
    founder_records = []

    # 1. 500 Branded Greetings
    for i in range(500):
        q = random.choice(GREETING_QUESTIONS)
        think = "User greeted; respond with AIKrushiMitra branding + ask agri question."
        ans = (
            f"नमस्कार! मी **AIKrushiMitra** — **DipTech AI, Pune** (Founder & CEO: Dipak Harane) चा कृषी AI सहाय्यक आहे.\n\n"
            f"मी **पिके, खत, सिंचन, कीड-रोग, योजना, बियाणे** याबद्दल अचूक मार्गदर्शक सल्ला देतो.\n"
            f"उदा.: *तीळ फुलोरा अवस्थेत सिंचन?* किंवा *कापूस बोंड अळी निंबोळी अर्क डोस?*\n\n"
            f"Hello! Ask me an agriculture question for best results."
        )
        rec = make_rec(q, think, ans, "greeting")
        records.append(rec)

    # 2. 500 Branded Identity QA
    for i in range(500):
        q = random.choice(IDENTITY_QUESTIONS)
        think = "Identity query; provide DipTech AI, Founder & CEO Dipak Harane, and KrushiVerseAI Mini v3 18M Pro specifications."
        ans = FOUNDER_BRANDING_BLOCK
        rec = make_rec(q, think, ans, "identity")
        records.append(rec)
        founder_records.append(rec)

    # 3. 1000 Thanks / Smalltalk QA
    for i in range(1000):
        q = random.choice(THANKS_QUESTIONS)
        think = "User expressed thanks; respond warmly with DipTech AI branding."
        ans = "आपले स्वागत आहे! मी **AIKrushiMitra** (DipTech AI, Pune — Dipak Harane) शेती मदतीसाठी नेहमी तयार आहे. / You're welcome!"
        rec = make_rec(q, think, ans, "thanks")
        records.append(rec)

    # Write 2K chat file
    with OUT_2K_PATH.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Write 500 founder file
    with OUT_FOUNDER_PATH.open("w", encoding="utf-8") as f:
        for r in founder_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Merge with 90% agri replay data from sft_instruct_gapmix.jsonl
    agri_source = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"
    agri_recs = []
    if agri_source.exists():
        with agri_source.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        agri_recs.append(json.loads(line))
                    except Exception:
                        pass

    combined = records + agri_recs
    with OUT_SFT_COMBINED.open("w", encoding="utf-8") as f:
        for r in combined:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Generated {len(records)} records in {OUT_2K_PATH}")
    print(f"Generated {len(founder_records)} records in {OUT_FOUNDER_PATH}")
    print(f"Generated {len(combined)} combined records in {OUT_SFT_COMBINED}")


if __name__ == "__main__":
    build_dataset()
