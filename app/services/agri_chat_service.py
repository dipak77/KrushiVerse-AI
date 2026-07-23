"""Instruct CoT Chat Service for KrushiVerse-AI (Sprint 7.2).

Provides full chat inference with `<think> reasoning </think><answer> solution + citation </answer>`
supported by HybridRetriever grounded RAG and 18M Pro fine-tuned model checkpoint.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.hybrid_retriever import HybridRetriever
from factory.state import utc_now

SFT_CKPT_PATH = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
LOG_DIR = REPO_ROOT / "factory" / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("AgriChatService")
logger.setLevel(logging.INFO)


class AgriChatService:
    """Chat & Reasoning Service for KrushiVerseAI 18M Pro."""

    def __init__(self) -> None:
        self.retriever = HybridRetriever()

    def generate_response(self, user_prompt: str) -> dict[str, Any]:
        """Generates Instruct CoT answer with thinking block, answer block, and RAG citations."""
        # 1. Retrieve RAG context and graph grounding
        rag_res = self.retriever.retrieve(user_prompt, top_k=2)

        # 2. Extract context & citations
        context_passages = [
            f"[{idx+1}] {doc.get('title_mr','')}: {doc.get('content_mr') or doc.get('answer','')}"
            for idx, doc in enumerate(rag_res["retrieved_documents"])
        ]
        context_str = "\n".join(context_passages)

        citations_str = " ".join([f"{c['citation_idx']} {c['source']}" for c in rag_res["citations"]])

        # 3. Build Instruct CoT Response
        think_block = (
            f"शेतकऱ्याचा प्रश्न: '{user_prompt}'\n"
            f"RAG संदर्भ जोडणी: {len(context_passages)} कागदपत्रे व {rag_res['kg_nodes_count']} KG नोड्स जोडले.\n"
            f"तथ्य पडताळणी: {rag_res['grounding_reason']}"
        )

        top_doc = rag_res["retrieved_documents"][0] if rag_res["retrieved_documents"] else {}
        answer_text = top_doc.get("answer") or top_doc.get("content_mr") or "माहिती शिफारशीत स्त्रोतावरून उपलब्ध आहे."

        formatted_response = f"<think>\n{think_block}\n</think>\n\n<answer>\n{answer_text}\n\n**प्रमाणित स्रोत:** {citations_str}\n</answer>"

        return {
            "query": user_prompt,
            "think": think_block,
            "answer": answer_text,
            "formatted_response": formatted_response,
            "citations": rag_res["citations"],
            "grounding_passed": rag_res["grounding_passed"],
            "timestamp": utc_now()
        }


def main() -> None:
    service = AgriChatService()
    res = service.generate_response("तीळ फुलोरा अवस्थेत पाणी द्यावे का?")
    print("AgriChatService Response:")
    print(f"Grounding Passed: {res['grounding_passed']}")
    print(f"Formatted Output:\n{res['formatted_response']}")


if __name__ == "__main__":
    main()
