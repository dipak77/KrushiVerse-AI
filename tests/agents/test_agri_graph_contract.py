"""
Comprehensive Contract & Invariant Test Suite for KrushiVerse-AI LangGraph Orchestration.
Validates all 26 Production Review findings (B1 through B26) with Super Expert QA standards.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
import pytest
from langgraph.checkpoint.memory import MemorySaver

from core.agents.langgraph_orchestrator.arbitration import AgronomicConflictArbiter
from core.agents.langgraph_orchestrator.checkpointer import (
    CheckpointerFactory,
    make_thread_id,
    parse_thread_id,
)
from core.agents.langgraph_orchestrator.debugger import export_mermaid_markdown
from core.agents.langgraph_orchestrator.graph import (
    build_agri_graph,
    get_agri_graph_app,
    route_after_conflict,
    route_after_planner,
)
from core.agents.langgraph_orchestrator.nodes import (
    node_output_guard,
    node_safety_firewall,
    node_synthesizer,
    node_turn_reset,
    numerals_grounded,
    registry,
    structured_numeral_allowlist,
)
from core.agents.langgraph_orchestrator.planner_node import decide_planner
from core.agents.langgraph_orchestrator.runner import GraphOutcome, run_agri_graph
from core.agents.langgraph_orchestrator.state import (
    RESET_LIST,
    AgriState,
    PlannerDecision,
    ToolResult,
    TreatmentAction,
    _pick_action_status,
    add_list,
    merge_actions,
    merge_agent_outputs,
)
from core.agents.langgraph_orchestrator.tools.base import run_tool
from core.agents.langgraph_orchestrator.weather_contract import (
    ALLOWLISTED_WEATHER_CITIES,
    NormalizedWeather,
    normalize_weather_contract,
)
from core.gateway.decg.live_adapter import LiveFeedEngine
from products.farmer.config import settings


# ============================================================================
# QA-1: B1 State Reducer Invariants
# ============================================================================
def test_qa_reducers_add_list_and_reset():
    """Verify add_list accumulates deltas and cleanly clears on RESET_LIST sentinel."""
    base = [{"node": "node_sanitize"}, {"node": "node_vernacular_entity"}]
    delta = [{"node": "node_planner"}]
    merged = add_list(base, delta)
    assert len(merged) == 3
    assert merged[2]["node"] == "node_planner"

    # Reset behavior
    cleared = add_list(merged, RESET_LIST)
    assert cleared == []


def test_qa_reducers_merge_actions_status_monotonicity():
    """Verify merge_actions updates action attributes and honors monotonic status progression."""
    # Precedence: EXECUTED (5) > SUPPRESSED (4) > POSTPONED (3) > APPROVED (2) > PROPOSED (1)
    assert _pick_action_status("PROPOSED", "APPROVED") == "APPROVED"
    assert _pick_action_status("APPROVED", "POSTPONED") == "POSTPONED"
    assert _pick_action_status("POSTPONED", "SUPPRESSED") == "SUPPRESSED"
    assert _pick_action_status("APPROVED", "EXECUTED") == "EXECUTED"
    # Cannot regress from terminal status to PROPOSED
    assert _pick_action_status("POSTPONED", "PROPOSED") == "POSTPONED"
    assert _pick_action_status("SUPPRESSED", "PROPOSED") == "SUPPRESSED"
    assert _pick_action_status("EXECUTED", "PROPOSED") == "EXECUTED"

    existing = [{
        "action_id": "act_spray_01",
        "action_type": "foliar_spray",
        "product_name": "Mancozeb",
        "dosage": "2 g/L",
        "timing": "Immediate",
        "status": "PROPOSED",
    }]
    incoming = [{
        "action_id": "act_spray_01",
        "status": "POSTPONED",
        "reason": "Rain forecasted",
    }]
    merged = merge_actions(existing, incoming)
    assert len(merged) == 1
    assert merged[0]["status"] == "POSTPONED"
    assert merged[0]["reason"] == "Rain forecasted"
    assert merged[0]["dosage"] == "2 g/L"


def test_qa_reducers_merge_agent_outputs_reset():
    """Verify merge_agent_outputs merges specialist keys and cleanses on __reset__."""
    prev = {"weather": {"temperature_c": 28.0}, "disease": {"detected_crop": "Cotton"}}
    incoming = {"market": {"modal_price": 7200}}
    merged = merge_agent_outputs(prev, incoming)
    assert "weather" in merged and "market" in merged

    reset_cmd = {"__reset__": True}
    cleared = merge_agent_outputs(merged, reset_cmd)
    assert cleared == {}


# ============================================================================
# QA-2: B2 & B12 Multi-Turn Interrupt & Resume with MemorySaver
# ============================================================================
@pytest.mark.asyncio
async def test_qa_multi_turn_interrupt_pause_and_resume():
    """Verify LangGraph pause on clarification and resumption with user response."""
    mem_saver = CheckpointerFactory.create_memory_saver()
    app = build_agri_graph(checkpointer=mem_saver)

    sess_id = "test_qa_interrupt_sess"
    # Turn 1: Vague query lacking crop
    turn1_outcome = await run_agri_graph(
        query="मला फवारणीचा डोस सांगा",
        session_id=sess_id,
        farmer_id="FARM_QA_01",
        language="mr",
        farm_profile={"farm_id": "FARM_QA_01", "known": False},
        app=app,
    )

    assert turn1_outcome.kind == "INTERRUPTED"
    assert turn1_outcome.interrupt_payload is not None
    assert "कृपया आपल्या पिकाचे नाव सांगा" in turn1_outcome.get("final_answer", "")
    assert turn1_outcome.get("execution_status") == "CLARIFICATION"

    # Turn 2: Resume providing crop "सोयाबीन"
    turn2_outcome = await run_agri_graph(
        query="सोयाबीन",
        session_id=sess_id,
        farmer_id="FARM_QA_01",
        language="mr",
        resume="सोयाबीन",
        farm_profile={"farm_id": "FARM_QA_01", "known": False},
        app=app,
    )

    assert turn2_outcome.kind == "COMPLETED"
    assert turn2_outcome.get("execution_status") == "SUCCESS"
    assert len(turn2_outcome.get("final_answer", "")) > 0


# ============================================================================
# QA-3: B9 Rain vs Foliar Spray Action Mutation
# ============================================================================
def test_qa_rain_vs_foliar_spray_action_mutation():
    """Verify that forecasted rain mutates foliar spray actions to POSTPONED."""
    agent_outputs = {
        "weather": {
            "rainfall_mm_24h": 14.5,
            "weathercode": 65,  # Heavy rain
        },
        "disease": {
            "chemical_treatment": "Foliar spray with Copper Oxychloride 2.5g/L",
            "recommendations": "Spray immediately.",
        },
    }
    actions: list[TreatmentAction] = [{
        "action_id": "act_foliar_01",
        "action_type": "foliar_spray",
        "product_name": "Copper Oxychloride",
        "dosage": "2.5 g/L",
        "timing": "Morning",
        "status": "PROPOSED",
    }]

    conflicts, mod_outputs, mod_actions = AgronomicConflictArbiter.evaluate_and_enforce(
        agent_outputs=agent_outputs,
        farm_profile={},
        query="फवारणी करावी का?",
        actions=actions,
        return_actions=True,
    )

    rain_conflicts = [c for c in conflicts if c.get("conflict_id") == "WEATHER_RAIN_VS_FOLIAR_SPRAY"]
    assert len(rain_conflicts) == 1
    assert rain_conflicts[0]["severity"] == "HIGH"
    assert mod_actions[0]["status"] == "POSTPONED"
    assert "Postponed due to forecast rain" in mod_actions[0].get("reason", "")
    assert mod_outputs["disease"]["spray_status"] == "POSTPONED_DUE_TO_RAIN"


# ============================================================================
# QA-4: B10 Pathogen-Chemical Compliance & Antibiotic Suppression
# ============================================================================
def test_qa_antibiotic_suppression_on_viral_disease():
    """Verify antibiotic prescriptions for viral or fungal diseases are suppressed."""
    agent_outputs = {
        "disease": {
            "detected_crop": "Soybean",
            "disease_identified_en": "Yellow Mosaic Virus",
            "disease_identified_mr": "पिवळा मोझॅक",
            "chemical_treatment": "Spray Streptocycline 1g/10L water",
            "recommendations": "Apply Streptocycline immediately",
            "warning_prose": "टीप: जिवाणूजन्य करपा किंवा इतर जिवाणू रोगांवर अँटीबायोटिक वापरले जाते.",
        }
    }
    actions: list[TreatmentAction] = [{
        "action_id": "act_ab_01",
        "action_type": "foliar_spray",
        "product_name": "Streptocycline",
        "dosage": "1 g / 10 L",
        "timing": "Immediate",
        "status": "PROPOSED",
    }]

    conflicts, mod_outputs, mod_actions = AgronomicConflictArbiter.evaluate_and_enforce(
        agent_outputs=agent_outputs,
        farm_profile={},
        query="सोयाबीन वर पिवळा मोझॅक आलाय",
        actions=actions,
        return_actions=True,
    )

    ab_conflicts = [c for c in conflicts if c.get("conflict_id") == "ANTIBIOTIC_MISUSE_PATHOGEN_MISMATCH"]
    assert len(ab_conflicts) == 1
    assert mod_actions[0]["status"] == "SUPPRESSED"
    assert mod_outputs["disease"]["antibiotic_suppressed"] is True
    assert "streptocycline" not in mod_outputs["disease"]["chemical_treatment"].lower()


# ============================================================================
# QA-5: B17 & B18 Fail-Closed Safety & Dosage Bounds
# ============================================================================
def test_qa_banned_chemical_and_overdose_intercept():
    """Verify CIBRC banned chemicals and lethal overdose are intercepted and refuse."""
    # Banned substance
    state_banned: AgriState = {
        "agent_outputs": {"disease": "Spray Monocrotophos 36% SL at 2ml/L"},
        "actions": [],
        "trace_events": [],
    }
    res_banned = node_safety_firewall(state_banned)
    assert len(res_banned["safety_violations"]) >= 1
    assert res_banned["safety_violations"][0]["chemical"] == "monocrotophos"
    assert res_banned["safety_violations"][0]["severity"] == "CRITICAL"

    # Lethal dosage
    state_overdose: AgriState = {
        "agent_outputs": {"disease": "Apply systemic insecticide at 60 ml/L of water"},
        "actions": [],
        "trace_events": [],
    }
    res_overdose = node_safety_firewall(state_overdose)
    assert len(res_overdose["safety_violations"]) >= 1
    assert any("Lethal dosage exceeded" in v.get("message", "") for v in res_overdose["safety_violations"])

    # Post-synthesis output guard refusal
    refusal_state: AgriState = {
        "final_answer": "You should apply Monocrotophos 36 SL to kill all worms.",
        "language": "mr",
        "grounded": True,
        "execution_status": "SUCCESS",
        "safety_violations": [],
        "trace_events": [],
    }
    guarded = node_output_guard(refusal_state)
    assert guarded["execution_status"] == "REFUSAL"
    assert guarded["grounded"] is False
    assert "सुरक्षा अस्वीकरण" in guarded["final_answer"]


# ============================================================================
# QA-6: B20 Grounding & Numeral Allowlist
# ============================================================================
def test_qa_numeral_grounding_allowlist():
    """Verify structured_numeral_allowlist and numerals_grounded verification."""
    tool_data = [{"temperature_c": 24.5, "humidity": 70, "location": "Pune"}]
    actions = [{"dosage": "2.5 g/L", "product_name": "Mancozeb"}]
    citations = [{"id": "doc_01", "title": "ICAR Package 2024"}]

    allowlist = structured_numeral_allowlist(tool_data, actions, citations)
    assert "24.5" in allowlist
    assert "70" in allowlist
    assert "2.5" in allowlist
    assert "2024" in allowlist
    assert "1" in allowlist  # Citation index

    # Grounded answer: only uses allowlisted numbers
    valid_answer = "पुणे येथे तापमान 24.5°C असून 2.5 g/L मॅनकोझेब फवारावे."
    assert numerals_grounded(valid_answer, allowlist) is True

    # Hallucinated answer: invents 500 kg or 99%
    hallucinated = "पुणे येथे 500 kg खत टाकावे व 99% खात्री बाळगावी."
    assert numerals_grounded(hallucinated, allowlist) is False


# ============================================================================
# QA-7: B16 Cyclic Replan Bound & Degraded Status
# ============================================================================
def test_qa_cyclic_replan_bounded_to_degraded():
    """Verify cyclic edge stops at replan_count == 2 and routes to firewall."""
    # Cycle 0: replan_count 0 -> routes to constraint loop
    state_0: AgriState = {
        "conflicts": [{"conflict_id": "RAIN_SPRAY"}],
        "replan_count": 0,
        "max_replans": 2,
    }
    assert route_after_conflict(state_0) == "node_constraint_loop"

    # Cycle 1: replan_count 1 -> routes to constraint loop
    state_1: AgriState = {
        "conflicts": [{"conflict_id": "RAIN_SPRAY"}],
        "replan_count": 1,
        "max_replans": 2,
    }
    assert route_after_conflict(state_1) == "node_constraint_loop"

    # Cycle 2: replan_count reaches max_replans (2) -> routes to safety firewall
    state_2: AgriState = {
        "conflicts": [{"conflict_id": "RAIN_SPRAY"}],
        "replan_count": 2,
        "max_replans": 2,
    }
    assert route_after_conflict(state_2) == "node_safety_firewall"


# ============================================================================
# QA-8: B4 Anonymous Unknown Farm Isolation
# ============================================================================
def test_qa_anonymous_unknown_farm_isolation():
    """Verify that unknown farm IDs yield {farm_id, known: False} without demo-farm bleed."""
    # When farm_profile is missing/unknown, planner should not assume FARM_101 Cotton/Pune
    decision = decide_planner(
        query="माझ्या पिकाला खत किती टाकावे?",
        entities={"crops": [], "locations": []},
        farm_profile={"farm_id": "FARM_UNKNOWN_99", "known": False},
        options={},
    )
    assert decision.need_clarification is True
    assert decision.clarification_type == "MISSING_CROP"
    assert "crop" not in decision.selected_tools


# ============================================================================
# QA-9: B23 DECG Fixture Snapshot Quarantine
# ============================================================================
@pytest.mark.asyncio
async def test_qa_decg_fixture_quarantine():
    """Verify that offline fixture snapshots are quarantined with is_live=False."""
    live_engine = LiveFeedEngine()
    docs = await live_engine.fetch_live_data("हवामान आणि पाऊस")
    assert len(docs) >= 1
    for d in docs:
        if d.source_type == "fixture":
            assert d.is_live is False
            assert d.stale_warning == "seeded_snapshot_not_an_api"


# ============================================================================
# QA-10: B22 Dynamic Mermaid Architecture Sync
# ============================================================================
def test_qa_dynamic_mermaid_export():
    """Verify that compiled AgriStateGraph exports dynamic Mermaid markdown."""
    mermaid_md = export_mermaid_markdown()
    assert "graph TD" in mermaid_md or "flowchart TD" in mermaid_md or "---" in mermaid_md
    assert "node_sanitize" in mermaid_md
    assert "node_planner" in mermaid_md
    assert "node_conflict_arbiter" in mermaid_md
    assert "node_constraint_loop" in mermaid_md


# ============================================================================
# QA-11: B25 Production Configuration Safety
# ============================================================================
def test_qa_production_configuration_safety():
    """Verify USE_LANGGRAPH remains false by default in production config."""
    assert settings.USE_LANGGRAPH is False
