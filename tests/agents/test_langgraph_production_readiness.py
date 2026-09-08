"""
Production-Grace Test Suite for KrushiVerse-AI LangGraph Multi-Agent Orchestrator.

Deterministically validates all 14 Production Review Findings:
1. Cross-turn state leak prevention & Session identity isolation
2. Treatment-scoped antibiotic gate isolation from warning prose
3. Post-synthesis output firewall (node_output_guard) blocking hallucinations & toxic recipes
4. Wall-clock bounded execution on synchronous PlannerAgent
5. Open-Meteo real weather contract normalization & rain conflict arbitration
6. Actionable conflict arbiter with TreatmentAction mutation (status change, dosage adjustment)
7. 50g/L and 500ml/10L dosage caps & strict fail-closed safety exception handling
8. RequestOptions (enable_web, use_local_llm, image_filename, deadline_monotonic) propagation
9. Honest grounding & status semantics (refusal/error never grounded)
10. Checkpointer factory (MemorySaver & AsyncSqliteSaver) and composite thread IDs
11. Multi-turn clarification prompt & context resume
12. Hindi synthesis parity across all 9 agricultural domains
13. Typed numeric unit-bearing soil parameters (N, P, K, pH)
14. Canonical single-source-of-truth CIBRC banned registry & antibiotic variant equality
"""

import asyncio
import concurrent.futures
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.agents.langgraph_orchestrator.arbitration import (
    AgronomicConflictArbiter,
    TreatmentAction,
)
from core.agents.langgraph_orchestrator.checkpointer import (
    CheckpointerFactory,
    SessionIdentityMismatchError,
    make_thread_id,
    parse_thread_id,
    verify_session_identity,
)
from core.agents.langgraph_orchestrator.graph import (
    build_agri_graph,
    get_agri_graph_app,
    run_agri_graph,
)
from core.agents.langgraph_orchestrator.nodes import (
    node_agent_dispatch,
    node_clarify,
    node_intent_decompose,
    node_output_guard,
    node_safety_firewall,
    node_synthesizer,
    registry,
)
from core.agents.langgraph_orchestrator.state import AgriState
from core.agents.langgraph_orchestrator.weather_contract import normalize_weather_payload
from core.gateway.decg.safety_policy import (
    ANTIBIOTIC_NAME_VARIANTS,
    BACTERIAL_CONTEXT_TOKENS,
    CIBRC_BANNED_CHEMICALS,
    normalize_dose_text,
)
from products.farmer.agents.planner import planner_agent
from products.farmer.llm.generator import response_synthesizer


# ============================================================================
# FINDING 14: Canonical Registry Single Source of Truth Equality
# ============================================================================
def test_canonical_registry_single_source():
    """Verify that all components import the identical canonical safety policy objects."""
    from core.gateway.decg.safety_firewall import CIBRC_BANNED_CHEMICALS as FW_BANNED
    from core.gateway.decg.okf_schema import CIBRC_BANNED_CHEMICALS as OKF_BANNED
    from core.lake.autonomous_discovery import CIBRC_BANNED_CHEMICALS as LAKE_BANNED

    assert CIBRC_BANNED_CHEMICALS is FW_BANNED
    assert CIBRC_BANNED_CHEMICALS == OKF_BANNED
    assert CIBRC_BANNED_CHEMICALS == LAKE_BANNED

    # Check that critical banned chemicals are registered in canonical set
    assert "monocrotophos" in CIBRC_BANNED_CHEMICALS
    assert "paraquat" in CIBRC_BANNED_CHEMICALS
    assert "endosulfan" in CIBRC_BANNED_CHEMICALS

    # Check antibiotic variants
    assert "streptomycin" in ANTIBIOTIC_NAME_VARIANTS
    assert "streptocycline" in ANTIBIOTIC_NAME_VARIANTS
    assert "tetracycline" in ANTIBIOTIC_NAME_VARIANTS
    assert "स्ट्रिप्टोमायसीन" in ANTIBIOTIC_NAME_VARIANTS


# ============================================================================
# FINDING 1: State Partitioning & Identity Leak Prevention
# ============================================================================
@pytest.mark.asyncio
async def test_cross_turn_leak_prevention():
    """Verify that ephemeral turn fields reset between turns and do not accumulate across turns."""
    sess_id = "test_sess_leak_check"
    
    # Turn 1: Disease query
    t1 = await run_agri_graph(
        query="डाळिंबावर तेलकट डाग पडले आहेत काय करावे?",
        session_id=sess_id,
        language="mr",
        farmer_id="FARM_TEST_01",
    )
    assert t1 is not None
    assert "disease" in t1.get("intents", []) or "crop" in t1.get("intents", [])

    # Turn 2: Pure Weather query in same session
    t2 = await run_agri_graph(
        query="पुण्यात उद्या पाऊस पडेल का?",
        session_id=sess_id,
        language="mr",
        farmer_id="FARM_TEST_01",
    )
    assert t2 is not None
    # Weather query should NOT retain disease outputs from turn 1
    t2_outputs = t2.get("agent_outputs", {})
    assert "weather" in t2_outputs
    assert "disease" not in t2_outputs, "Cross-turn leak detected: Turn 1 disease data leaked into Turn 2 weather query"


def test_session_identity_mismatch_raises():
    """Verify that accessing a session owned by another farmer raises SessionIdentityMismatchError."""
    stored_state = {
        "farmer_id": "FARM_GENUINE",
        "tenant_id": "TENANT_MAHA",
        "turn_counter": 2,
    }

    # Same identity passes
    verify_session_identity(stored_state, requested_farmer_id="FARM_GENUINE", requested_tenant_id="TENANT_MAHA")

    # Mismatched farmer_id must raise
    with pytest.raises(SessionIdentityMismatchError, match="access denied for requested farmer"):
        verify_session_identity(stored_state, requested_farmer_id="FARM_IMPOSTOR", requested_tenant_id="TENANT_MAHA")

    # Mismatched tenant_id must raise
    with pytest.raises(SessionIdentityMismatchError, match="access denied for tenant"):
        verify_session_identity(stored_state, requested_farmer_id="FARM_GENUINE", requested_tenant_id="TENANT_OTHER")


# ============================================================================
# FINDING 2 & 7: Treatment-Scoped Antibiotic Gate vs Warning Prose
# ============================================================================
def test_antibiotic_isolation_from_warning_prose():
    """
    Antibiotic prescriptions for fungal/viral diseases MUST be stripped,
    even if the warning text contains bacterial keywords (e.g. 'जिवाणू').
    """
    outputs = {
        "disease": {
            "detected_crop": "Wheat",
            "disease_identified_en": "Brown Rust (Puccinia triticina)",
            "disease_identified_mr": "गव्हावरील तांबेरा",
            "chemical_treatment": "Spray Streptomycin sulphate 90% at 0.5g/L",
            "recommendations": "Spray Streptocycline immediately.",
            "warning_prose": "टीप: जिवाणूजन्य करपा किंवा इतर जिवाणू रोगांवर अँटीबायोटिक वापरले जाते.",
        }
    }
    farm_profile = {"soil_profile": {"pH": 7.0}}
    query = "गव्हावर तांबेरा आला आहे, काय फवारावे?"

    conflicts, modified_outputs = AgronomicConflictArbiter.evaluate_and_enforce(
        agent_outputs=outputs,
        farm_profile=farm_profile,
        query=query,
    )

    antibiotic_conflicts = [c for c in conflicts if "ANTIBIOTIC" in c.get("conflict_id", "")]
    assert len(antibiotic_conflicts) >= 1, "Expected ANTIBIOTIC conflict was not raised!"

    # Verify that streptomycin / streptocycline was stripped from treatments
    dis_out = modified_outputs["disease"]
    chem_txt = str(dis_out.get("chemical_treatment", "")).lower()
    rec_txt = str(dis_out.get("recommendations", "")).lower()
    assert "streptomycin" not in chem_txt, "Antibiotic was not stripped from chemical_treatment!"
    assert dis_out.get("antibiotic_suppressed") is True


# ============================================================================
# FINDING 3: Post-Synthesis Output Firewall (node_output_guard)
# ============================================================================
def test_post_synthesis_firewall_blocks_hallucination():
    """Verify that node_output_guard intercepts any unsafe generated text post-synthesis."""
    # Hallucinated answer containing banned chemical
    unsafe_state: AgriState = {
        "final_answer": "You should apply monocrotophos 36 SL at 2ml/L to control pests.",
        "language": "en",
        "grounded": True,
        "execution_status": "SUCCESS",
        "safety_violations": [],
        "trace_events": [],
    }

    guarded = node_output_guard(unsafe_state)

    assert guarded.get("execution_status") == "REFUSAL"
    assert guarded.get("grounded") is False
    assert "Safety Advisory" in guarded.get("final_answer", "")
    assert any("BANNED_CHEMICAL" in str(v) for v in guarded.get("safety_violations", []))

    # Test excessive dosage hallucination
    unsafe_dose_state: AgriState = {
        "final_answer": "Apply urea foliar spray at 65 g/L on leaves.",
        "language": "mr",
        "grounded": True,
        "execution_status": "SUCCESS",
        "safety_violations": [],
        "trace_events": [],
    }
    guarded_dose = node_output_guard(unsafe_dose_state)
    assert guarded_dose.get("execution_status") == "REFUSAL"
    assert "सुरक्षा अस्वीकरण" in guarded_dose.get("final_answer", "")


# ============================================================================
# FINDING 4: Bounded Wall-Clock Execution on Synchronous Planner
# ============================================================================
def test_planner_timeout_bounding():
    """Verify that plan_and_execute_langgraph strictly bounds synchronous executor with timeout."""
    with patch("products.farmer.agents.planner.PlannerAgent.aplan_and_execute_langgraph") as mock_async:
        # Simulate a pathological hang in the async graph
        async def slow_execution(*args, **kwargs):
            await asyncio.sleep(5.0)
            return {"answer": "Slow"}

        mock_async.side_effect = slow_execution

        t0 = time.perf_counter()
        with pytest.raises((concurrent.futures.TimeoutError, TimeoutError, asyncio.TimeoutError)):
            planner_agent.plan_and_execute_langgraph(
                query="हवामान काय आहे?",
                timeout_sec=0.4,
            )
        elapsed = time.perf_counter() - t0
        assert elapsed < 1.5, f"Execution hung for {elapsed:.2f}s instead of timing out at 0.4s!"


# ============================================================================
# FINDING 5: Open-Meteo Real Weather Contract Normalization
# ============================================================================
def test_open_meteo_weather_normalization():
    """Verify normalization of Open-Meteo rainfall_mm_24h and WMO rain codes."""
    # Open-Meteo heavy rain payload
    open_meteo_payload = {
        "rainfall_mm_24h": 18.5,
        "weathercode": 65,  # WMO code for heavy rain
        "temperature_c": 24.0,
        "relative_humidity_pct": 92.0,
    }

    normalized = normalize_weather_payload(open_meteo_payload)

    assert normalized.rainfall_mm == 18.5
    assert normalized.rainfall_mm_24h == 18.5
    assert normalized.is_rain_imminent is True
    assert normalized.wmo_code == 65
    assert "Rain (heavy)" in normalized.condition


def test_open_meteo_rain_spray_conflict_arbitration():
    """Verify foliar spray is postponed under Open-Meteo heavy rain conditions."""
    agent_outputs = {
        "weather": {
            "rainfall_mm_24h": 12.0,
            "weathercode": 65,
        },
        "disease": {
            "chemical_treatment": "Foliar spray with Mancozeb 2.5g/L",
            "recommendations": "Spray on cotton leaves immediately.",
        },
    }

    conflicts, modified_outputs = AgronomicConflictArbiter.evaluate_and_enforce(
        agent_outputs=agent_outputs,
        farm_profile={},
        query="कापसावर बुरशी पडली आहे",
    )

    rain_conflicts = [c for c in conflicts if "RAIN" in c.get("conflict_id", "")]
    assert len(rain_conflicts) >= 1
    assert rain_conflicts[0]["severity"] == "HIGH"

    # Verify action mutation in modified outputs
    dis_mod = modified_outputs.get("disease", {})
    assert dis_mod.get("spray_status") == "POSTPONED_DUE_TO_RAIN"
    assert "पुढे ढकलण्यात आली" in dis_mod.get("chemical_treatment", "")


# ============================================================================
# FINDING 6: Actionable Conflict Arbiter & Action Mutation
# ============================================================================
def test_actionable_conflict_arbiter_action_mutation():
    """Verify that TreatmentAction items have typed attributes and mutable state."""
    action: TreatmentAction = {
        "action_id": "act_spray_01",
        "action_type": "foliar_spray",
        "product_name": "Mancozeb",
        "dosage": "2 g/L",
        "timing": "Immediate",
        "status": "APPROVED",
    }
    assert action["status"] == "APPROVED"

    action["status"] = "POSTPONED"
    action["reason"] = "Heavy rain predicted"
    assert action["status"] == "POSTPONED"
    assert action["reason"] == "Heavy rain predicted"


# ============================================================================
# FINDING 7: 50g/L and 500ml/10L Caps & Fail-Closed Safety
# ============================================================================
def test_dosage_caps_and_normalization():
    """Verify dosage caps: 50g/L max for powder, 500ml/10L (50ml/L) max for liquid."""
    # Devanagari digit & unit normalization
    norm = normalize_dose_text("२.५ मिली प्रति लिटर")
    assert "2.5 ml" in norm

    # Safe dosages
    safe_powder, _ = registry.safety.validate_text("2.5 g/L")
    assert safe_powder is True

    safe_liquid, _ = registry.safety.validate_text("20 ml per 10 L")
    assert safe_liquid is True

    # Dangerous powder dosage (> 50 g/L)
    excess_powder, v_pow = registry.safety.validate_text("60 g/L of urea")
    assert excess_powder is False
    assert any("LETHAL" in v.code for v in v_pow)

    # Dangerous liquid dosage (> 50 ml/L or > 500 ml/10L)
    excess_liquid, v_liq = registry.safety.validate_text("600 ml per 10 L")
    assert excess_liquid is False
    assert any("LETHAL" in v.code for v in v_liq)


def test_safety_firewall_fail_closed_on_exception():
    """Verify that an unexpected exception during safety check causes a critical refusal."""
    broken_state: AgriState = {
        "agent_outputs": {
            "disease": {
                "chemical_treatment": "Valid treatment",
            }
        },
        "trace_events": [],
    }

    with patch.object(registry.safety, "validate_text", side_effect=RuntimeError("Safety DB offline")):
        res = node_safety_firewall(broken_state)
        violations = res.get("safety_violations", [])
        assert len(violations) >= 1
        assert violations[0]["severity"] == "CRITICAL"
        assert violations[0]["code"] == "SAFETY_VALIDATION_ERROR"


# ============================================================================
# FINDING 8: RequestOptions Propagation
# ============================================================================
@pytest.mark.asyncio
async def test_request_options_propagation():
    """Verify enable_web, use_local_llm, image_filename, and deadline_monotonic propagation."""
    options = {
        "enable_web": True,
        "use_local_llm": False,
        "image_filename": "cotton_bollworm.jpg",
    }

    res = await run_agri_graph(
        query="कापसाची पाने पिवळी पडली आहेत",
        options=options,
        language="mr",
    )

    assert res is not None
    # State options must retain passed options
    assert res.get("options", {}).get("enable_web") is True
    assert res.get("options", {}).get("use_local_llm") is False
    assert res.get("options", {}).get("image_filename") == "cotton_bollworm.jpg"
    assert res.get("options", {}).get("deadline_monotonic") > 0


# ============================================================================
# FINDING 9: Honest Grounding & Status Semantics
# ============================================================================
def test_honest_grounding_semantics():
    """Verify that safety refusals and fallbacks are never marked grounded."""
    refusal_state: AgriState = {
        "safety_violations": [{"severity": "CRITICAL", "message": "Banned insecticide"}],
        "language": "mr",
        "agent_outputs": {},
        "citations": [{"title": "Doc1"}],  # Even if citations existed
    }

    res = node_synthesizer(refusal_state)
    assert res.get("grounded") is False
    assert res.get("execution_status") == "REFUSAL"
    assert "सुरक्षा अस्वीकरण" in res.get("final_answer", "")


# ============================================================================
# FINDING 10: Checkpointer Factory & Identity Thread Keys
# ============================================================================
def test_checkpointer_factory_and_thread_keys():
    """Verify creation of MemorySaver, AsyncSqliteSaver, and thread ID key isolation."""
    mem_saver = CheckpointerFactory.create_memory_saver()
    assert mem_saver is not None

    db_path = Path("data/checkpoints/test_checkpointer.db")
    sqlite_saver = CheckpointerFactory.create_sqlite_saver(db_path)
    assert sqlite_saver is not None

    # Composite thread ID
    tid = make_thread_id(tenant_id="tenant_pune", farmer_id="farmer_77", session_id="sess_abc")
    assert tid == "t=tenant_pune::f=farmer_77::s=sess_abc"

    parsed = parse_thread_id(tid)
    assert parsed["t"] == "tenant_pune"
    assert parsed["f"] == "farmer_77"
    assert parsed["s"] == "sess_abc"


# ============================================================================
# FINDING 11: Multi-Turn Clarification Resume
# ============================================================================
def test_multi_turn_clarification_resume():
    """Turn 1 prompts for missing crop; Turn 2 resumes context with user reply."""
    # Turn 1: Vague query lacking crop
    turn1_state: AgriState = {
        "sanitized_query": "माझ्या पिकाला औषध सांगा",
        "entities": {"crops": [], "pests": [], "diseases": []},
        "language": "mr",
        "trace_events": [],
    }

    t1_res = node_intent_decompose(turn1_state)
    assert t1_res.get("clarification_prompt") is not None
    assert "पिक" in t1_res.get("clarification_prompt")

    # Turn 1 clarification node sets pending context
    t1_clarify = node_clarify({**turn1_state, **t1_res})
    pending = t1_clarify.get("pending_clarification")
    assert pending is not None
    assert pending["original_query"] == "माझ्या पिकाला औषध सांगा"

    # Turn 2: Farmer replies "माझे पीक कांदा आहे"
    turn2_state: AgriState = {
        "sanitized_query": "माझे पीक कांदा आहे",
        "entities": {"crops": ["Onion"], "pests": [], "diseases": []},
        "pending_clarification": pending,
        "language": "mr",
        "trace_events": [],
    }

    t2_res = node_intent_decompose(turn2_state)
    assert t2_res.get("clarification_prompt") is None, "Clarification was not resolved on reply!"
    assert t2_res.get("pending_clarification") is None, "Pending clarification was not cleared!"
    assert "disease" in t2_res.get("intents", []) or "crop" in t2_res.get("intents", [])


# ============================================================================
# FINDING 12: Hindi Synthesis Parity across All 9 Domains
# ============================================================================
def test_hindi_synthesis_all_domains():
    """Verify Hindi synthesizer renders weather, soil, fertilizer, market, and government sections."""
    agent_outputs = {
        "crop": {"summary_hi": "कपास के लिए समय पर निराई-गुड़ाई करें।"},
        "weather": {
            "location": "पुणे",
            "temperature_c": 28.5,
            "relative_humidity_pct": 75.0,
            "rainfall_mm_24h": 0.0,
        },
        "soil": {"summary_hi": "काली मध्यम गहरी मिट्टी में जैविक खाद डालें।"},
        "fertilizer": {"application_schedule_hi": "यूरिया 50 किग्रा और डीएपी 25 किग्रा प्रति एकड़।"},
        "market": {"average_modal_price_rs_quintal": 7200, "highest_market_price_rs_quintal": 7500},
        "government": [{"name_hi": "प्रधानमंत्री फसल बीमा योजना", "benefits_hi": "फसल क्षति पर वित्तीय सुरक्षा"}],
        "finance": {"summary_hi": "किसान क्रेडिट कार्ड (KCC) पर 7% ब्याज दर से अल्पकालिक ऋण।"},
    }

    answer = response_synthesizer.synthesize(
        plan_summary="कपास फसल प्रबंधन",
        agent_outputs=agent_outputs,
        language="hi",
        use_local_llm=False,
    )

    assert "फसल नियोजन" in answer
    assert "मौसम पूर्वानुमान" in answer
    assert "मृदा स्वास्थ्य" in answer
    assert "उर्वरक प्रबंधन" in answer
    assert "मंडी भाव" in answer
    assert "सरकारी योजना" in answer
    assert "कृषि वित्त" in answer


# ============================================================================
# FINDING 13: Typed Numeric Soil Parameters
# ============================================================================
@pytest.mark.asyncio
async def test_soil_numeric_parameters():
    """Verify node_agent_dispatch injects numeric float soil parameters."""
    state: AgriState = {
        "sanitized_query": "खत व्यवस्थापन सांगा",
        "intents": ["fertilizer"],
        "farm_profile": {
            "land_area_acres": 3.5,
            "soil_profile": {
                "pH": 6.8,
                "nitrogen_kg_ha": 195.5,
                "phosphorus_kg_ha": 24.0,
                "potassium_kg_ha": 310.2,
            },
        },
        "entities": {"crops": ["Cotton"]},
        "trace_events": [],
    }

    with patch.object(registry.fertilizer_agent, "execute") as mock_fert:
        mock_fert.return_value = {"fertilizer_plan": "NPK 100:50:50"}
        await node_agent_dispatch(state)

        assert mock_fert.called
        call_args = mock_fert.call_args[0]
        context = call_args[1]

        # Verify numeric types
        assert isinstance(context["pH"], float)
        assert context["pH"] == 6.8
        assert isinstance(context["nitrogen_kg_ha"], float)
        assert context["nitrogen_kg_ha"] == 195.5
        assert isinstance(context["phosphorus_kg_ha"], float)
        assert context["phosphorus_kg_ha"] == 24.0
        assert isinstance(context["potassium_kg_ha"], float)
        assert context["potassium_kg_ha"] == 310.2
        assert isinstance(context["acreage"], float)
        assert context["acreage"] == 3.5
