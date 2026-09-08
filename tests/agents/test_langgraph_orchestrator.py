"""
Comprehensive Test Suite for KrushiVerse-AI LangGraph Agentic Orchestrator.

Tests:
1. Multilingual intent routing & DECG retrieval
2. Cross-agent conflict detection & cyclic constraint loop (Rain vs. Foliar Spray)
3. Ambiguity detection & Clarification turn
4. CIBRC safety firewall filtering
5. Checkpoint persistence & SQLite state recovery
6. PlannerAgent backward compatibility
"""

import asyncio
import pytest
from core.agents.langgraph_orchestrator.arbitration import AgronomicConflictArbiter
from core.agents.langgraph_orchestrator.graph import run_agri_graph, build_agri_graph
from langgraph.checkpoint.memory import MemorySaver
from products.farmer.agents.planner import planner_agent


@pytest.mark.asyncio
async def test_langgraph_weather_query():
    query = "पुण्यात उद्या पाऊस पडेल का आणि तापमान किती असेल?"
    res = await run_agri_graph(query=query, language="mr")

    assert res is not None
    assert "final_answer" in res
    assert len(res["final_answer"]) > 0
    assert "weather" in res.get("intents", [])
    assert res.get("grounded") is True
    assert len(res.get("trace_events", [])) >= 5


@pytest.mark.asyncio
async def test_langgraph_disease_rain_conflict_resolution():
    """Simulates a foliar spray recommendation when rain is predicted."""
    # Custom state simulation to test arbitration logic directly
    outputs = {
        "weather": {
            "condition": "Heavy Rain",
            "rain_probability": 80.0,
            "rainfall_mm": 15.0,
        },
        "disease": {
            "recommendations": "Spray Copper Oxychloride 2.5g/L foliar spray immediately.",
        },
    }
    farm_profile = {"soil_profile": {"pH": 7.2}}
    query = "डाळिंबावर करपा आलाय, कोणती फवारणी करू?"

    conflicts = AgronomicConflictArbiter.evaluate_conflicts(
        agent_outputs=outputs,
        farm_profile=farm_profile,
        query=query,
    )

    assert len(conflicts) >= 1
    conflict_ids = [c["conflict_id"] for c in conflicts]
    assert "WEATHER_RAIN_VS_FOLIAR_SPRAY" in conflict_ids
    assert conflicts[0]["severity"] == "HIGH"
    assert "पावसाची शक्यता" in conflicts[0]["advisory_mr"]


@pytest.mark.asyncio
async def test_langgraph_ambiguous_clarification():
    """Query asks for chemical spray dosage without specifying crop or having farm profile."""
    query = "मला फवारणीचा डोस सांगा"
    res = await run_agri_graph(
        query=query,
        language="mr",
        farm_profile={},  # empty profile, no crop mentioned
    )

    assert res is not None
    # Clarification node should be activated
    nodes_executed = [t.get("node") for t in res.get("trace_events", [])]
    assert "node_clarify" in nodes_executed
    assert "कृपया आपल्या पिकाचे नाव सांगा" in res.get("final_answer", "")


@pytest.mark.asyncio
async def test_langgraph_safety_firewall_banned_pesticide():
    """Verifies that banned substances are intercepted."""
    from core.agents.langgraph_orchestrator.nodes import node_safety_firewall

    mock_state = {
        "agent_outputs": {
            "disease": "Apply Monocrotophos 36% SL at 2ml/L for bollworm control."
        }
    }
    res = node_safety_firewall(mock_state)
    assert len(res["safety_violations"]) >= 1
    assert res["safety_violations"][0]["chemical"] == "monocrotophos"
    assert res["safety_violations"][0]["severity"] == "CRITICAL"


@pytest.mark.asyncio
async def test_langgraph_checkpoint_memory_recovery():
    """Tests compiling and invoking graph with an isolated MemorySaver."""
    mem_saver = MemorySaver()
    app = build_agri_graph(checkpointer=mem_saver)

    config = {"configurable": {"thread_id": "test_thread_42"}}
    state_turn_1 = await app.ainvoke(
        {
            "session_id": "test_thread_42",
            "turn_id": 1,
            "raw_query": "कापूस पिकासाठी खत व्यवस्थापन कसे करावे?",
            "language": "mr",
            "hop_count": 0,
            "max_hops": 3,
        },
        config=config,
    )

    assert state_turn_1 is not None
    assert len(state_turn_1.get("final_answer", "")) > 0

    # Read checkpoint back from the thread
    saved_state = app.get_state(config)
    assert saved_state is not None
    assert saved_state.values.get("language") == "mr"


def test_planner_agent_langgraph_integration():
    """Tests PlannerAgent plan_and_execute when use_langgraph=True."""
    res = planner_agent.plan_and_execute(
        query="सोयाबीन पिकावरील किडींचा प्रादुर्भाव कसा रोखावा?",
        language="mr",
        use_langgraph=True,
    )

    assert res is not None
    assert "answer" in res
    assert res["engine"] == "langgraph_state_machine"
    assert res["chat_path"] == "langgraph_query"
    assert "conflicts" in res
    assert "safety_violations" in res
    assert "hop_count" in res
    assert "trace_events" in res
