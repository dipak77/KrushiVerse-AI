"""Phase 5 Acceptance Tests — Knowledge Graph V3 & Hybrid Grounded Retriever."""

import json
from pathlib import Path
import pytest

from mini.kg.builder import KnowledgeGraphV3Builder
from app.services.hybrid_retriever import HybridRetriever

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_kg_v3_builder_nodes_and_edges():
    builder = KnowledgeGraphV3Builder()
    n_nodes, n_edges = builder.build_graph()

    assert n_nodes >= 2500
    assert n_edges >= 8000

    p1, p2, p3 = builder.save_graph()
    assert p1.exists()
    assert p2.exists()
    assert p3.exists()

    # Test 1-hop neighbors
    neighbors = builder.get_1hop_neighbors("crop_sesame")
    assert len(neighbors) > 0

    # Test 2-hop subgraph
    subgraph = builder.get_2hop_subgraph("Sesame")
    assert len(subgraph["nodes"]) > 0
    assert len(subgraph["edges"]) > 0


def test_hybrid_retriever_grounding():
    retriever = HybridRetriever()
    res = retriever.retrieve("Sesame तीळ पिकात फुलोरा सिंचन", top_k=3)

    assert "Sesame" in res["detected_crops"]
    assert res["kg_nodes_count"] > 0
    assert len(res["retrieved_documents"]) > 0
    assert len(res["citations"]) > 0
    assert res["grounding_passed"] is True
