"""Scheme intent parity across routing layers (Node gateway, graph planner,
classic query understanding): Marathi inflections + PM-Kisan spellings."""

import pytest


@pytest.mark.parametrize("query", [
    "PM-Kisan योजनेची माहिती द्या",
    "योजनेसाठी अर्ज कसा करावा",
    "योजनेचा लाभ कोणाला मिळतो",
    "pm-kisan benefits",
    "pmkisan status",
    "पीक विमा योजना माहिती हवी",
])
def test_graph_planner_routes_scheme_forms(query):
    from core.agents.langgraph_orchestrator.planner_node import decide_planner

    d = decide_planner(
        query, {"crops": [], "locations": []}, {"known": False}, {"enable_web": True}
    )
    assert "scheme" in d.intents, query
    assert "schemes" in d.selected_tools, query


@pytest.mark.parametrize("query", [
    "PM-Kisan योजनेची माहिती द्या",
    "योजनेसाठी अर्ज कसा करावा",
    "pmkisan status",
    "पीक विमा योजना माहिती हवी",
])
def test_classic_query_understanding_routes_scheme_forms(query):
    from products.farmer.knowledge.query_understanding import query_understanding

    plan = query_understanding.understand(query)
    assert "scheme" in plan.intents, (query, plan.intents)


@pytest.mark.parametrize("query,expected", [
    ("pavsa nantar favarani karavi ka", "disease"),
    ("paus padel ka", "weather"),
    ("kapus rog niyantran", "disease"),
])
def test_graph_planner_routes_romanized_queries(query, expected):
    from core.agents.langgraph_orchestrator.planner_node import decide_planner

    d = decide_planner(
        query, {"crops": [], "locations": []}, {"known": False}, {"enable_web": True}
    )
    assert expected in d.intents, (query, d.intents)


@pytest.mark.parametrize("query,expected", [
    ("pavsa nantar favarani karavi ka", "disease"),
    ("kapus rog niyantran", "disease"),
])
def test_classic_query_understanding_routes_romanized(query, expected):
    from products.farmer.knowledge.query_understanding import query_understanding

    plan = query_understanding.understand(query)
    assert expected in plan.intents, (query, plan.intents)
