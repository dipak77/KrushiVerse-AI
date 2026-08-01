"""Flagship JSON RAG — extreme-fast keyword lookup (no vector DB)."""

from factory.rag.flagship_rag import (
    FlagshipRAG,
    get_flagship_rag,
    rag_chat_response,
)

__all__ = ["FlagshipRAG", "get_flagship_rag", "rag_chat_response"]
