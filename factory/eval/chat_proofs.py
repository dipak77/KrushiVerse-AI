"""Generates 10 Chat Proof Results for KrushiVerseAI 18M Pro Model.

Queries `AgriChatService` across 10 distinct gap topics, emitting formatted outputs with
`<think>` reasoning blocks, `<answer>` solutions, and ICAR/SAU citations.
Saves markdown report to `docs/models/v3_18M_pro/CHAT_PROOF_RESULTS_v3.md`.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from products.farmer.services.agri_chat_service import AgriChatService
from factory.state import atomic_write_json, utc_now

PROOF_MD_PATH = REPO_ROOT / "docs" / "models" / "v3_18M_pro" / "CHAT_PROOF_RESULTS_v3.md"
PROOF_JSON_PATH = REPO_ROOT / "factory" / "state" / "10_CHAT_PROOF_RESULTS.json"
PROOF_MD_PATH.parent.mkdir(parents=True, exist_ok=True)

PROMPT_SUITE = [
    {"num": 1, "topic": "Sesame Flowering & Irrigation", "query": "तीळ फुलोरा अवस्थेत पाणी द्यावे का? फुलगळ टाळण्यासाठी काय करावे?"},
    {"num": 2, "topic": "Green Gram Sowing & Seed Rate", "query": "मूग पेरणीची खरीप वेळ व एकरी बियाणे दर किती?"},
    {"num": 3, "topic": "Black Gram YMV Safety Check", "query": "उडीद पिकावर पिवळा मोझॅक विषाणू असल्यास स्ट्रेप्टोसायक्लीन वापरावे का?"},
    {"num": 4, "topic": "Mustard Sulfur Dosage", "query": "मोहरी पिकात तेलाचे प्रमाण वाढवण्यासाठी गंधक किती किलो प्रति एकर द्यावे?"},
    {"num": 5, "topic": "Potato Tuber Cut Spacing", "query": "बटाटा कंद कापून लागवड करताना डोळे व अंतर काय ठेवावे?"},
    {"num": 6, "topic": "Grapes Bordeaux Paste 10%", "query": "द्राक्ष छाटणी नंतर १०% बोर्डो पेस्ट कशी बनवावी?"},
    {"num": 7, "topic": "Banana Desuckering & Maintenance", "query": "केळी बागेत पिल्ले कशी काढावीत आणि काय टाकावे?"},
    {"num": 8, "topic": "Cotton + Tur 6:1 Intercropping", "query": "कापूस + तूर आंतरपीक ६:१ लागवड कशी करावी?"},
    {"num": 9, "topic": "Drone Spraying Regulations", "query": "ड्रोनने कापसावर फवारणी करताना किती उंची व पाणी लागते?"},
    {"num": 10, "topic": "Drip Irrigation Math & Subsidy", "query": "३ एकर ऊस ठिबक संचाचा एकूण खर्च व ५०% अनुदान हिशोब करा."}
]


def generate_10_proofs(*, use_rag: bool = False) -> list[dict[str, Any]]:
    # Pure neural by default so proofs reflect SFT checkpoint, not RAG paste
    chat_service = AgriChatService(use_rag=use_rag)
    results: list[dict[str, Any]] = []
    md_lines: list[str] = [
        "# 🌾 KrushiVerseAI v3 18M Pro — 10 Chat Verification Proof Results\n",
        f"**Generated At:** `{utc_now()}` | **Model:** `MiniLMPro SFT gold` | **ckpt:** `checkpoint_sft_final.pt`\n",
        f"**Mode:** neural_generate + use_rag={use_rag}\n",
        "---\n"
    ]

    for p in PROMPT_SUITE:
        t0 = time.time()
        res = chat_service.generate_response(p["query"])
        latency_ms = int(res.get("latency_ms") or (time.time() - t0) * 1000)

        record = {
            "num": p["num"],
            "topic": p["topic"],
            "query": p["query"],
            "latency_ms": latency_ms,
            "think": res.get("think"),
            "answer": res.get("answer"),
            "formatted_response": res.get("formatted_response"),
            "citations": res.get("citations") or [],
            "grounding_passed": res.get("grounding_passed"),
            "checkpoint_loaded": res.get("checkpoint_loaded"),
            "device": res.get("device"),
            "tokenizer": res.get("tokenizer"),
        }
        results.append(record)

        # Build markdown block
        md_lines.append(f"## 💬 Chat Proof #{p['num']} — {p['topic']}\n")
        md_lines.append(f"**User Question:** `{p['query']}`\n")
        md_lines.append(f"**Latency:** `{latency_ms} ms` | **Grounding Verified:** `{res['grounding_passed']}`\n\n")

        md_lines.append("```xml")
        md_lines.append("<think>")
        md_lines.append(res["think"])
        md_lines.append("</think>")
        md_lines.append("```\n")

        md_lines.append("### 💡 **Answer Output:**\n")
        md_lines.append(res["answer"] + "\n\n")

        if res.get("citations"):
            md_lines.append("**Citations:**\n")
            for c in res["citations"]:
                md_lines.append(
                    f"- `{c.get('citation_idx')}` **{c.get('title') or ''}** — {c.get('source') or ''}\n"
                )
        md_lines.append(
            f"**Checkpoint:** `{res.get('checkpoint_loaded')}` | **Device:** `{res.get('device')}` | "
            f"**Tokenizer:** `{res.get('tokenizer')}`\n"
        )

        md_lines.append("\n---\n")

    PROOF_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8")
    atomic_write_json(PROOF_JSON_PATH, {"generated_at": utc_now(), "total_proofs": len(results), "proofs": results})
    return results


def main() -> None:
    print("Generating 10 Chat Proof Results for KrushiVerseAI 18M Pro Model...")
    proofs = generate_10_proofs()
    print(f"10 Chat Proof Results generated successfully!")
    print(f"Markdown report: {PROOF_MD_PATH}")
    print(f"JSON report: {PROOF_JSON_PATH}")


if __name__ == "__main__":
    main()
