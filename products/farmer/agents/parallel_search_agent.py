"""Parallel Google Search RAG Agent.

Provides an intelligent fallback for queries outside the core agricultural scope,
or when the base 18M model lacks confidence. Utilizes live web search (DuckDuckGo/Wiki)
and incorporates "smart thinking" (<think> blocks) for reasoned answers.
"""

from __future__ import annotations

import logging
from typing import Any

from apps.farmer_client_app.knowledge.web_search import WebSearchProvider

logger = logging.getLogger("ParallelSearchAgent")


class ParallelSearchAgent:
    """Agent that handles general queries using live web search and <think> reasoning."""

    def __init__(self) -> None:
        self.web_search = WebSearchProvider(timeout=5.0)

    def execute_search_grounding(self, query: str) -> dict[str, Any]:
        """Performs live search and structures the context for a smarter thinker response."""
        logger.info(f"Executing parallel search fallback for: '{query}'")
        
        try:
            # 1. Fetch live snippets
            search_results = self.web_search.search(query=query, max_results=3)
        except Exception as e:
            logger.error(f"Web search failed: {e}")
            search_results = []

        # 2. Format grounding context
        grounding_context = ""
        for i, res in enumerate(search_results, 1):
            title = res.get("title", "")
            snippet = res.get("snippet", "")
            source = res.get("source", "")
            grounding_context += f"[{i}] {title}: {snippet} (Source: {source})\n"

        if not grounding_context:
            grounding_context = "No live search results available."

        # 3. Construct the 'Smart Thinker' prompt structure
        # The actual generation would be handled by the LLM inference engine,
        # but the Agent constructs the highly optimized, structured prompt.
        prompt = (
            f"You are a highly intelligent KrushiVerse AI expert. "
            f"A user asked a general or live question. Use the following live search context to answer.\n\n"
            f"<grounding_context>\n{grounding_context}\n</grounding_context>\n\n"
            f"User Query: {query}\n\n"
            f"Before answering, you MUST reason step-by-step inside a <think> block.\n"
            f"Think Process:\n"
            f"1. Analyze the user's intent.\n"
            f"2. Extract facts from the <grounding_context>.\n"
            f"3. Formulate a balanced, perfectly grounded response.\n\n"
            f"<think>\n" # This primes the model to start reasoning
        )

        return {
            "query": query,
            "status": "success" if search_results else "fallback_no_results",
            "search_results": search_results,
            "grounding_context": grounding_context,
            "structured_prompt_prefix": prompt,
            "results_count": len(search_results)
        }

if __name__ == "__main__":
    # Test execution
    agent = ParallelSearchAgent()
    print(agent.execute_search_grounding("What is the current weather pattern affecting Indian agriculture?"))
