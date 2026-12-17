"""Instruct CoT Chat Service for KrushiVerse-AI.

Phase A routing:
- weather  → realtime API only (no neural weather numbers)
- greeting / identity / thanks → brand router
- agri / scheme → local neural checkpoint only (force_neural)
- optional RAG citations for agri display only (does not replace neural answer)
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT

from products.farmer.services.hybrid_retriever import HybridRetriever
from core.state import utc_now
from core.inference.standalone_generator import StandaloneModelGenerator
from core.inference.product_router import apply_product_route, decide_route

SFT_CKPT_PATH = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
LOG_DIR = REPO_ROOT / "factory" / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("AgriChatService")
logger.setLevel(logging.INFO)


class AgriChatService:
    """Chat service: Phase A product router + neural SFT + optional RAG citations."""

    def __init__(self, *, use_rag: bool = True, ckpt_path: str | Path | None = None) -> None:
        self.use_rag = use_rag
        self.retriever = HybridRetriever() if use_rag else None
        self.generator = StandaloneModelGenerator(ckpt_path=ckpt_path or SFT_CKPT_PATH)
        logger.info("AgriChatService ready ckpt=%s rag=%s", self.generator.ckpt_loaded, use_rag)

    def generate_response(self, user_prompt: str) -> dict[str, Any]:
        """Phase A: route weather/brand/agri, then optional RAG citations for agri only.

        F12: retrieval runs BEFORE generation, and the chemical-grounding gate
        validates the FINAL answer object that is returned in every field.
        A rejected neural text never reappears via reassignment, a raw echo
        field, or the serialized formatted response.
        """
        decision = decide_route(user_prompt)

        citations: list[dict[str, Any]] = []
        grounding_passed = False
        grounding_reason = "rag_disabled"
        kg_nodes = 0
        retrieved: list[dict[str, Any]] = []

        # F12: retrieve BEFORE generation for the agri route.
        if self.retriever is not None and decision.route == "neural_agri":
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
        elif decision.route == "realtime_weather":
            grounding_reason = "weather_live_api"
        elif decision.use_brand_router:
            grounding_reason = "brand_router"

        # Build compact sentence-compressed grounded rag_context (F12: before generation)
        rag_ctx_str: str | None = None
        if retrieved and decision.route == "neural_agri":
            try:
                from core.inference.grounded_rag import _select_top_sentences

                norm_hits = [
                    {
                        "doc": {
                            "id": d.get("id") or d.get("doc_id") or "",
                            "title": str(d.get("title_mr") or d.get("title_en") or d.get("title") or "").strip(),
                            "content": str(d.get("content_mr") or d.get("content") or d.get("answer") or "").strip(),
                            "crop": str(d.get("crop") or "").strip(),
                        }
                    }
                    for d in retrieved[:3]
                ]
                top_sents = _select_top_sentences(user_prompt, norm_hits, max_sentences=2)
                if top_sents:
                    rag_ctx_str = "\n".join(f"[{i}] {s}" for i, s in enumerate(top_sents, 1))
            except Exception:
                rag_ctx_str = None
        if not rag_ctx_str and retrieved:
            rag_blocks: list[str] = []
            for idx, d in enumerate(retrieved[:3], 1):
                title = str(d.get("title_mr") or d.get("title_en") or d.get("title") or "").strip()
                body = str(d.get("content_mr") or d.get("content") or d.get("answer") or "").strip()
                if body:
                    rag_blocks.append(f"[{idx}] {title}: {body[:260]}" if title else f"[{idx}] {body[:260]}")
            rag_ctx_str = "\n".join(rag_blocks).strip() or None

        neural = apply_product_route(
            self.generator,
            user_prompt,
            max_tokens=160 if decision.route == "neural_agri" else 80,
            temperature=0.4 if decision.route == "neural_agri" else 0.25,
            rag_context=rag_ctx_str if decision.route == "neural_agri" else None,
        )

        # The validated answer object: every output field below derives from
        # this one variable. It starts as neural text and may only be REPLACED
        # by the grounding gate — never restored afterward (F12).
        answer_text = neural.get("answer") or ""
        neural_answer_rewritten = False

        # Verify that neural chemical advice is grounded in retrieved docs
        if decision.route == "neural_agri" and retrieved:
            retrieved_corpus = " ".join([d.get("content_mr", "") + " " + d.get("answer", "") for d in retrieved]).lower()

            chemical_keywords = ["coragen", "emamectin", "chlorantraniliprole", "azoxystrobin", "difenoconazole", "thiamethoxam", "acetamiprid", "कोराजन", "इमामेक्टिन", "क्लोरँट्रानिलीप्रोल", "अझॉक्सिस्ट्रोबिन", "थायमेथॉक्झम", "अ‍ॅसिटामिप्रिड"]
            for chem in chemical_keywords:
                if chem in answer_text.lower() and chem not in retrieved_corpus:
                    grounding_passed = False
                    grounding_reason = f"ungrounded_chemical:{chem}"
                    break

            if not grounding_passed:
                # Never attach a source badge to evidence that failed the gate.
                citations = []
                if grounding_reason.startswith("ungrounded_chemical:"):
                    answer_text = (
                        "पिकावरील कीड व रोगाच्या सुरक्षित व्यवस्थापनासाठी अचूक निदान आवश्यक आहे. "
                        "सध्याच्या पुराव्यांमध्ये या रासायनिक मात्रांची थेट पुष्टी उपलब्ध नाही. "
                        "कृपया प्राथमिक स्तरावर जैविक व एकात्मिक उपाय (५% निंबोळी अर्क, चिकट सापळे) वापरावेत आणि "
                        "कोणत्याही रासायनिक फवारणीपूर्वी स्थानिक कृषी विज्ञान केंद्र (KVK) किंवा अधिकृत कृषी सहाय्यकाचा सल्ला घ्यावा."
                    )
                    neural_answer_rewritten = True

        citations_str = " ".join(
            f"{c.get('citation_idx', '')} {c.get('source', '')}".strip() for c in citations
        ).strip()
        if citations_str and decision.route == "neural_agri" and grounding_passed:
            answer_with_cite = f"{answer_text}\n\n**प्रमाणित स्रोत:** {citations_str}"
        else:
            answer_with_cite = answer_text

        analysis_summary = (
            f"AI Krushi Mitra Phase A router "
            f"(route={decision.route} intent={decision.intent} "
            f"neural={neural.get('neural_used')} latency={neural.get('latency_ms', 0)}ms)"
        )

        # Backward-compat think field for eval harness (tests expect it)
        think_content = f"Route: {decision.route} | Intent: {decision.intent} | {analysis_summary}"
        return {
            "query": user_prompt,
            "analysis_summary": analysis_summary,
            "think": think_content,
            "answer": answer_with_cite,
            # F12: no raw-neural echo field — the rejected text must not appear
            # in neural_answer or any other serialized output. The rewrite flag
            # preserves observability without leaking the rejected content.
            "neural_answer": answer_text,
            "neural_answer_rewritten": neural_answer_rewritten,
            "citations": citations,
            "grounding_passed": grounding_passed,
            "grounding_reason": grounding_reason,
            "latency_ms": neural.get("latency_ms", 0),
            "model_name": "KrushiVerseAI Mini v3",
            "mode": neural.get("mode"),
            "intent": decision.intent,
            "route": decision.route,
            "neural_used": bool(neural.get("neural_used")),
            "product_route": neural.get("product_route") or decision.as_dict(),
            "kg_nodes": kg_nodes,
            "retrieved_count": len(retrieved),
            "timestamp": utc_now(),
            # Product APIs expose the answer, not private chain-of-thought tokens.
            "formatted_response": f"<answer>\n{answer_with_cite}\n</answer>",
        }


def main() -> None:
    service = AgriChatService()
    res = service.generate_response("तीळ फुलोरा अवस्थेत पाणी द्यावे का?")
    print("AgriChatService Response:")
    print(f"Route: {res.get('route')} intent={res.get('intent')} neural={res.get('neural_used')}")
    print(f"Grounding: {res['grounding_reason']}")
    print(f"Formatted Output:\n{res['formatted_response']}")


if __name__ == "__main__":
    main()
