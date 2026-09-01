"""
DECG 2.0 — OKF Graph Dataset Quality, Governance & Compilation Tests
"""

from __future__ import annotations

import pytest
from pathlib import Path

from core.gateway.decg.okf_ingest import OKFGraphCompiler
from core.gateway.decg.okf_router import OKFGraphRouter
from core.gateway.decg.okf_schema import ChemicalTreatment, OKFDocument, OKFQualityValidator


@pytest.fixture
def compiler():
    return OKFGraphCompiler()


def test_okf_markdown_registry_validation(compiler):
    """Verifies that all Markdown SOPs in data/okf_registry/ pass CIBRC safety validation."""
    docs, errors = compiler.load_and_validate_registry()
    assert len(docs) >= 5, f"Expected at least 5 curated OKF documents, found {len(docs)}"
    assert len(errors) == 0, f"Found validation errors in OKF registry: {errors}"


def test_okf_graph_compilation(compiler):
    """Compiles OKF documents into graph nodes, edges, and streaming triples."""
    nodes_file = compiler.kg_dir / "kg_v3_nodes.json"
    prior_nodes = 0
    if nodes_file.exists():
        import json
        prior = json.loads(nodes_file.read_text(encoding="utf-8"))
        prior_nodes = len(prior.get("nodes") or []) if isinstance(prior, dict) else 0

    compiler.load_and_validate_registry()
    num_nodes, num_edges, num_triples = compiler.compile_graph()

    assert num_nodes >= 5
    assert num_edges >= 5
    assert num_triples >= 3
    assert num_nodes >= prior_nodes, "OKF compile must merge into AgriKG v3, not replace it"

    # Check files exist on disk
    kg_dir = compiler.kg_dir
    assert (kg_dir / "kg_v3_nodes.json").exists()
    assert (kg_dir / "kg_v3_edges.json").exists()
    assert (kg_dir / "graph_triples.jsonl").exists()


def test_validator_catches_banned_chemical():
    """Ensures validator rejects prohibited chemicals like Monocrotophos."""
    bad_doc = OKFDocument(
        id="bad_sop_1",
        title="Banned Pesticide Advisory",
        title_mr="प्रतिबंधित कीटकनाशक",
        crop_id="crop_brinjal",
        crop_name_en="Brinjal",
        crop_name_mr="वांगी",
        domain="crop_protection",
        treatments=[
            ChemicalTreatment(
                chemical_name="Monocrotophos 36% SL",
                chemical_name_mr="मोनोक्रोटोफॉस ३६% एसएल",
                dosage="2 ml/L",
                dosage_per_10l="20 ml / 10L"
            )
        ]
    )
    errors = OKFQualityValidator.validate_document(bad_doc)
    assert len(errors) > 0
    assert any("banned chemical" in e.lower() for e in errors)


def test_validator_catches_lethal_overdose():
    """Ensures validator rejects dangerous dosages (>20 ml/L)."""
    overdose_doc = OKFDocument(
        id="bad_sop_2",
        title="Overdose Advisory",
        title_mr="अतिप्रमाण सल्ला",
        crop_id="crop_cotton",
        crop_name_en="Cotton",
        crop_name_mr="कापूस",
        domain="crop_protection",
        treatments=[
            ChemicalTreatment(
                chemical_name="Profenofos 50% EC",
                chemical_name_mr="प्रोफेनोफॉस ५०% ईसी",
                dosage="50 ml/L",  # Lethal overdose
                dosage_per_10l="500 ml / 10L"
            )
        ]
    )
    errors = OKFQualityValidator.validate_document(overdose_doc)
    assert len(errors) > 0
    assert any("toxic liquid dosage" in e.lower() for e in errors)


def test_validator_allows_antibiotic_on_bacterial_blight():
    """Ensures Streptocycline is permitted ONLY when target disease is bacterial."""
    valid_doc = OKFDocument(
        id="valid_blight",
        title="Bacterial Blight SOP",
        title_mr="जिवाणू करपा",
        title_hi="जीवाणु झुलसा",
        crop_id="crop_pomegranate",
        crop_name_en="Pomegranate",
        crop_name_mr="डाळिंब",
        domain="crop_protection",
        target_problem_en="Bacterial Blight",
        target_problem_mr="जिवाणू करपा",
        target_problem_hi="जीवाणु झुलसा",
        body_en="Apply streptocycline only for bacterial blight.",
        body_mr="स्ट्रेप्टोसायक्लिन फक्त जिवाणू करपासाठी.",
        body_hi="स्ट्रेप्टोसाइक्लिन केवल जीवाणु झुलसा के लिए।",
        treatments=[
            ChemicalTreatment(
                chemical_name="Streptocycline",
                chemical_name_mr="स्ट्रेप्टोसायक्लिन",
                dosage="0.5 g/L",
                dosage_per_10l="5 g / 10L"
            )
        ]
    )
    errors = OKFQualityValidator.validate_document(valid_doc)
    assert len(errors) == 0


@pytest.mark.asyncio
async def test_okf_router_loads_compiled_dataset():
    """Ensures OKFGraphRouter seamlessly retrieves facts from newly compiled dataset."""
    compiler = OKFGraphCompiler()
    compiler.load_and_validate_registry()
    compiler.compile_graph()

    router = OKFGraphRouter()
    docs = await router.fetch_canonical("डाळिंब तेल्या रोग किंवा जिवाणू करपा उपाय")
    assert len(docs) > 0
    assert "pomegranate" in docs[0].id.lower() or "blight" in docs[0].id.lower()
    assert docs[0].source_type == "okf_graph"
