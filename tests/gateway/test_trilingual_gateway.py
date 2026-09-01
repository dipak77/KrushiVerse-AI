"""
Tests for Dual-Engine Context Gateway (DECG 2.0) — Trilingual Resolution & Language Specificity (HI, MR, EN).
"""

import pytest
import asyncio
from core.gateway.decg.gateway import DualEngineContextGateway
from core.gateway.decg.lang_detect import detect_query_language, LanguageCode
from core.gateway.decg.okf_router import OKFGraphRouter


def test_language_detector_accuracy():
    """Verify precise language classification between Hindi, Marathi, and English."""
    # Hindi queries
    assert detect_query_language("कपास में गुलाबी सुंडी का नियंत्रण कैसे करें?") == LanguageCode.HI
    assert detect_query_language("सोयाबीन में पीला मोजेक रोग का इलाज क्या है?") == LanguageCode.HI
    assert detect_query_language("प्याज में थ्रिप्स के लिए कौन सी दवाई छिड़कें?") == LanguageCode.HI
    assert detect_query_language("टमाटर की फसल में खाद प्रबंधन कैसे करें?") == LanguageCode.HI

    # Marathi queries
    assert detect_query_language("कापूस पिकावरील गुलाबी बोंड अळीचे नियंत्रण सांगा") == LanguageCode.MR
    assert detect_query_language("सोयाबीन पिवळा मोझॅक रोगावर काय उपाय आहे?") == LanguageCode.MR
    assert detect_query_language("डाळिंब तेल्या रोगासाठी कोणती फवारणी करावी?") == LanguageCode.MR
    assert detect_query_language("कांदा पिकातील फुलकिडे व करपा व्यवस्थापन") == LanguageCode.MR

    # English queries
    assert detect_query_language("How to control pink bollworm in cotton crop?") == LanguageCode.EN
    assert detect_query_language("What is the fertilizer schedule for sugarcane?") == LanguageCode.EN
    assert detect_query_language("Symptoms and dosage for soybean yellow mosaic") == LanguageCode.EN
    assert detect_query_language("गेहूं का भाव") == LanguageCode.HI
    assert detect_query_language("कपास में गुलाबी सुंडी का नियंत्रण कैसे करें?") == LanguageCode.HI


@pytest.mark.asyncio
async def test_hindi_query_returns_hindi_content():
    """Verify that a Hindi query returns purely Hindi SOP content and title without Marathi words."""
    gateway = DualEngineContextGateway()
    res = await gateway.route_and_retrieve("कपास में गुलाबी सुंडी का नियंत्रण कैसे करें?")

    assert res.is_fully_grounded
    assert len(res.context_payload) > 0
    top_doc = res.context_payload[0]

    # Verify that content is in Hindi
    assert "गुलाबी सुंडी" in top_doc.title or "गुलाबी सुंडी" in top_doc.content
    assert "छिड़काव" in top_doc.content or "प्रति एकड़" in top_doc.content or "फेरोमोन" in top_doc.content
    # Ensure Marathi unique words are not present in Hindi response
    assert "बोंडअळी" not in top_doc.title
    assert "लावावेत" not in top_doc.content
    assert "करावीत" not in top_doc.content


@pytest.mark.asyncio
async def test_marathi_query_returns_marathi_content():
    """Verify that a Marathi query returns Marathi SOP content and title."""
    gateway = DualEngineContextGateway()
    res = await gateway.route_and_retrieve("कापूस गुलाबी बोंड अळी नियंत्रण उपाय")

    assert res.is_fully_grounded
    assert len(res.context_payload) > 0
    top_doc = res.context_payload[0]

    assert "बोंडअळी" in top_doc.title or "बोंडअळी" in top_doc.content or "गुलाबी बोंड" in top_doc.title
    assert "फवारणी" in top_doc.content or "सापळे" in top_doc.content


@pytest.mark.asyncio
async def test_english_query_returns_english_content():
    """Verify that an English query returns English SOP content and title."""
    gateway = DualEngineContextGateway()
    res = await gateway.route_and_retrieve("cotton pink bollworm management and chemical spray")

    assert res.is_fully_grounded
    assert len(res.context_payload) > 0
    top_doc = res.context_payload[0]

    assert "Pink Bollworm" in top_doc.title or "Pink Bollworm" in top_doc.content
    assert "Profenofos" in top_doc.content or "traps" in top_doc.content.lower()


@pytest.mark.asyncio
async def test_sop_requires_crop_match():
    router = OKFGraphRouter()
    docs = await router.fetch_canonical("generic spray treatment dosage")
    assert docs == []


@pytest.mark.asyncio
async def test_american_bollworm_not_collapsed_to_pink():
    from core.gateway.decg.vernacular_trie import VernacularAgriTrie

    trie = VernacularAgriTrie()
    ids = [e["entity_id"] for e in trie.extract_entities("अमेरिकन सुंडी")]
    assert "american_bollworm" in ids
    assert "pink_bollworm" not in ids


def test_hindi_liter_overdose_is_blocked():
    from core.gateway.decg.safety_firewall import AgronomicSafetyFirewall
    from core.gateway.decg.types import RetrievedDocument

    firewall = AgronomicSafetyFirewall()
    doc = RetrievedDocument(
        id="hi_overdose",
        title="गलत सलाह",
        content="प्रोफेनोफॉस 50 मिली प्रति लीटर पानी का छिड़काव करें।",
        source_type="hybrid_rag",
    )
    is_valid, violations = firewall.validate_document(doc)
    assert is_valid is False
    assert any("LETHAL_OVERDOSE" in v.code for v in violations)


def test_template_synthesize_hindi_chrome():
    from core.inference.fallback import template_synthesize

    result = template_synthesize(
        query="कपास में गुलाबी सुंडी का नियंत्रण कैसे करें?",
        intent="disease",
        crops=["cotton"],
        context_text="गुलाबी सुंडी के लिए फेरोमोन ट्रैप लगाएं।",
        citations=[{"title": "ICAR-CICR SOP", "content": "छिड़काव शाम को करें"}],
        language="hi",
    )
    assert "Cotton - Advisory" not in result["answer"]
    assert "कपास" in result["answer"] or "विशेषज्ञ" in result["answer"]
    assert "### 🩺 **cotton" not in result["answer"].lower()
