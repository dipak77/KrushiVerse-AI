"""
Dual-Engine Context Gateway (DECG 2.0) — Phase 4: Token-Budget Extractive Compactor
Packs high-signal grounded evidence into prompt context while preserving exact numbers, units, and citations.
"""

from __future__ import annotations

import logging
import re
from copy import copy
from typing import List, Tuple

from core.gateway.decg.types import CitationSpan, RetrievedDocument

logger = logging.getLogger("DECG_Compactor")


class ExtractiveContextCompactor:
    """
    Compresses retrieved document payloads to strictly respect token budgets
    without generative rewriting or unit distortion.
    """

    def __init__(self, max_token_budget: int = 1500):
        self.max_token_budget = max_token_budget

    def _estimate_tokens(self, text: str) -> int:
        """
        Multilingual token estimate:
        Devanagari scripts use ~2.5 to 3 characters per subword token;
        English/Latin scripts use ~4 characters per token.
        """
        devanagari_chars = len(re.findall(r"[\u0900-\u097F]", text))
        latin_chars = len(re.findall(r"[a-zA-Z0-9]", text))
        other_chars = len(text) - devanagari_chars - latin_chars

        tokens = (devanagari_chars / 2.5) + (latin_chars / 4.0) + (other_chars / 3.0)
        return max(1, int(tokens))

    def compact(self, documents: List[RetrievedDocument]) -> Tuple[List[RetrievedDocument], List[CitationSpan], int]:
        """
        Selects top documents up to max_token_budget, generates citation spans,
        and computes total token usage.
        """
        compacted_docs: List[RetrievedDocument] = []
        citations: List[CitationSpan] = []
        current_tokens = 0

        for doc in documents:
            doc_tokens = self._estimate_tokens(f"{doc.title}\n{doc.content}")

            if current_tokens + doc_tokens <= self.max_token_budget:
                compacted_docs.append(doc)
                current_tokens += doc_tokens

                source_uri = doc.metadata.get("source", doc.metadata.get("uri", doc.source_type))
                authority = doc.metadata.get("authority", "ICAR/SAU")
                citations.append(
                    CitationSpan(
                        id=doc.id,
                        title=doc.title,
                        source_uri=str(source_uri),
                        authority=authority
                    )
                )
            else:
                # If budget is tight, test if we can include a trimmed version of the document
                remaining_budget = self.max_token_budget - current_tokens
                if remaining_budget > 80:
                    # Truncate content at sentence boundary
                    sentences = re.split(r"(?<=[.!?।\n])\s+", doc.content)
                    partial_content = []
                    partial_tokens = self._estimate_tokens(doc.title)

                    for s in sentences:
                        s_tokens = self._estimate_tokens(s)
                        if partial_tokens + s_tokens <= remaining_budget:
                            partial_content.append(s)
                            partial_tokens += s_tokens
                        else:
                            break

                    if partial_content:
                        trimmed = copy(doc)
                        trimmed.content = " ".join(partial_content) + " ... [trimmed to fit context budget]"
                        compacted_docs.append(trimmed)
                        current_tokens += partial_tokens

                        source_uri = doc.metadata.get("source", doc.source_type)
                        citations.append(
                            CitationSpan(
                                id=doc.id,
                                title=doc.title,
                                source_uri=str(source_uri),
                                authority=doc.metadata.get("authority", "ICAR/SAU")
                            )
                        )
                break

        return compacted_docs, citations, current_tokens
