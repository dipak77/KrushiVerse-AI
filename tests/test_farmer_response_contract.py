from products.farmer.services.response_contract import (
    RESPONSE_SCHEMA_VERSION,
    build_chat_response,
    infer_response_kind,
)


def test_infer_response_kind_prioritizes_disease_and_fertilizer() -> None:
    assert infer_response_kind("soybean mosaic disease", ["Disease Agent"]) == "crop_disease"
    assert infer_response_kind("soybean NPK schedule", ["Fertilizer Agent"]) == "fertilizer"


def test_disease_contract_has_safe_progressive_modules() -> None:
    response = build_chat_response(
        query="टोमॅटो करपा रोग उपाय",
        answer="प्रभावित पाने तपासा आणि निदान निश्चित करा.",
        language="mr",
        crop="Tomato",
        citations=[{"title": "ICAR-IIHR", "url": "https://example.test/icar"}],
        active_agents=["Disease Agent", "Vision Agent"],
        latency_ms=12,
    )

    assert response["schema_version"] == RESPONSE_SCHEMA_VERSION
    assert response["kind"] == "crop_disease"
    assert response["summary"]["confidence"]["basis"] == "sources_retrieved"
    assert response["grounded"] is False
    assert {module["type"] for module in response["modules"]} >= {
        "action_plan", "stage_gallery", "nutrition_plan"
    }
    gallery = next(module for module in response["modules"] if module["type"] == "stage_gallery")
    assert all(stage["evidence"] == "guidance_only" for stage in gallery["stages"])
    assert response["safety"]["level"] == "caution"


def test_fertilizer_contract_exposes_inputs_and_calculation() -> None:
    response = build_chat_response(
        query="cotton fertilizer plan",
        answer="Use soil-test-based nutrition.",
        language="en",
        crop="Cotton",
        active_agents=["Fertilizer Agent"],
        extra={
            "agent_outputs": {
                "fertilizer": {
                    "recommended_fertilizer_bags": {"Urea_45kg_bags": 1.2}
                }
            }
        },
    )

    assert response["kind"] == "fertilizer"
    assert response["modules"][0]["type"] == "input_requirements"
    assert any(module["type"] == "nutrition_plan" for module in response["modules"])


def test_infer_response_kind_for_market() -> None:
    assert infer_response_kind("महाराष्ट्र की प्रमुख मंडियों में आज के सोयाबीन और कपास के भाव बताएं", ["Market Agent"]) == "market"
    assert infer_response_kind("अकोला बाजार समिती कापूस बाजारभाव", ["Market Agent"]) == "market"
    assert infer_response_kind("soybean mandi rates today", ["Market Agent"]) == "market"


def test_market_contract_formatting_and_safety() -> None:
    response = build_chat_response(
        query="महाराष्ट्र की प्रमुख मंडियों में आज के सोयाबीन और कपास के भाव बताएं",
        answer="| मंडी | न्यूनतम | अधिकतम |\n| :--- | :--- | :--- |\n| अकोला | ₹6900 | ₹7400 |",
        language="hi",
        crop="सोयाबीन, कपास",
        active_agents=["Market Agent"],
        latency_ms=15,
    )

    assert response["schema_version"] == RESPONSE_SCHEMA_VERSION
    assert response["kind"] == "market"
    assert response["summary"]["title"] == "सोयाबीन, कपास — मंडी भाव"
    assert response["safety"]["level"] == "standard"
    assert len(response["safety"]["notices"]) == 0
    # Mandi notice present, chemical PPE warning absent
    assert "मंडी भाव सूचना" in response["answer"]
    assert "सुरक्षा उपकरण" not in response["answer"]
    assert "पीपीई" not in response["answer"]
    assert any(m["type"] == "market_guidance" for m in response["modules"])

