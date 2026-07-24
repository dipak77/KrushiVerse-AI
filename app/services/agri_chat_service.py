"""Instruct CoT Chat Service for KrushiVerse-AI.

Hybrid path:
- Neural answer from gold SFT MiniLMPro checkpoint (pure PyTorch generate)
- Optional RAG citations from HybridRetriever for grounding display
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.hybrid_retriever import HybridRetriever
from factory.state import utc_now
from mini.inference.standalone_generator import StandaloneModelGenerator

SFT_CKPT_PATH = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
LOG_DIR = REPO_ROOT / "factory" / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("AgriChatService")
logger.setLevel(logging.INFO)


class AgriChatService:
    """Chat service: neural SFT model + optional RAG citations."""

    def __init__(self, *, use_rag: bool = True, ckpt_path: str | Path | None = None) -> None:
        self.use_rag = use_rag
        self.retriever = HybridRetriever() if use_rag else None
        self.generator = StandaloneModelGenerator(ckpt_path=ckpt_path or SFT_CKPT_PATH)
        logger.info("AgriChatService ready ckpt=%s rag=%s", self.generator.ckpt_loaded, use_rag)

    def generate_response(self, user_prompt: str) -> dict[str, Any]:
        """Neural CoT generation; RAG used for citations / grounding metadata only."""
        neural = self.generator.generate_chat_response(user_prompt, max_tokens=160, temperature=0.4)

        citations: list[dict[str, Any]] = []
        grounding_passed = False
        grounding_reason = "rag_disabled"
        kg_nodes = 0
        retrieved: list[dict[str, Any]] = []

        if self.retriever is not None:
            try:
                rag_res = self.retriever.retrieve(user_prompt, top_k=2)
                citations = rag_res.get("citations") or []
                grounding_passed = bool(rag_res.get("grounding_passed"))
                grounding_reason = str(rag_res.get("grounding_reason") or "")
                kg_nodes = int(rag_res.get("kg_nodes_count") or 0)
                retrieved = rag_res.get("retrieved_documents") or []
            except Exception as exc:
                logger.warning("RAG retrieve failed: %s", exc)
                grounding_reason = f"rag_error:{exc}"

        citations_str = " ".join(
            f"{c.get('citation_idx', '')} {c.get('source', '')}".strip() for c in citations
        ).strip()
        answer_text = neural.get("answer") or ""
        if citations_str:
            answer_with_cite = f"{answer_text}\n\n**प्रमाणित स्रोत:** {citations_str}"
        else:
            answer_with_cite = answer_text

        think_block = (
            f"{neural.get('think') or ''}\n"
            f"[neural_ckpt={neural.get('checkpoint_loaded')} latency={neural.get('latency_ms')}ms "
            f"device={neural.get('device')} rag_docs={len(retrieved)} kg={kg_nodes} "
            f"grounding={grounding_reason}]"
        ).strip()

        formatted_response = (
            f"<think>\n{think_block}\n</think>\n\n"
            f"<answer>\n{answer_with_cite}\n</answer>"
        )

        return {
            "query": user_prompt,
            "think": think_block,
            "answer": answer_with_cite,
            "neural_answer": answer_text,
            "formatted_response": formatted_response,
            "citations": citations,
            "grounding_passed": grounding_passed,
            "checkpoint_loaded": neural.get("checkpoint_loaded"),
            "latency_ms": neural.get("latency_ms"),
            "device": neural.get("device"),
            "tokenizer": neural.get("tokenizer"),
            "timestamp": utc_now(),
        }


def main() -> None:
    service = AgriChatService()
    res = service.generate_response("तीळ फुलोरा अवस्थेत पाणी द्यावे का?")
    print("AgriChatService Response:")
    print(f"Grounding Passed: {res['grounding_passed']}")
    print(f"Formatted Output:\n{res['formatted_response']}")


if __name__ == "__main__":
    main()
