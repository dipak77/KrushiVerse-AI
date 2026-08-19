from __future__ import annotations

from factory import knowledge_graph


def test_unverified_graph_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ENABLE_UNVERIFIED_AGRONOMY_KG", raising=False)

    assert knowledge_graph.get_grounded_response("chilli anthracnose") is None


def test_experimental_graph_discloses_evidence_status(monkeypatch):
    monkeypatch.setenv("ENABLE_UNVERIFIED_AGRONOMY_KG", "true")

    response = knowledge_graph.get_grounded_response("chilli anthracnose", "en")

    assert response is not None
    assert response["evidence_status"] == "unverified_experimental"
    assert "Unverified experimental corpus" in response["reference"]


def test_graph_has_no_absolute_outcome_claims():
    forbidden = ("१००%", "100%", "खात्रीशीर", "समूळ", "पूर्णपणे", "पूर्ण थांब")

    for node in knowledge_graph.get_all_grounded_nodes():
        text = " ".join(
            [node.direct_summary, *(category.content for category in node.categories)]
        )
        assert not any(claim in text for claim in forbidden), node.entity_id
