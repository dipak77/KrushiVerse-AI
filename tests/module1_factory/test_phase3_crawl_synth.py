"""Phase 3 Acceptance Tests — Truth Crawler, PDF/Paper Parser, and 30k Synthetic Expansion Generator."""

import json
from pathlib import Path
import pytest

from core.workers.synthetic_pro import SyntheticProGenerator
from products.farmer.workers.research_paper_parser import ResearchPaperParser
from products.farmer.workers.truth_crawler import TruthCrawler

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_truth_crawler_whitelist_and_raw_lake():
    crawler = TruthCrawler()

    # Whitelist test
    whitelist_res = crawler.test_whitelist_domains()
    assert whitelist_res["total_domains"] >= 20
    assert whitelist_res["whitelist_pass_rate"] >= 0.95

    # Crawl and save to raw lake
    items = crawler.crawl_icar_disease_packages()
    assert len(items) >= 9

    count = crawler.save_crawled_items_to_lake(items)
    assert count >= 9

    raw_dir = REPO_ROOT / "data" / "lake" / "raw"
    assert raw_dir.exists()

    raw_files = list(raw_dir.glob("*.json"))
    assert len(raw_files) >= 18  # files + meta files


def test_research_paper_parser_chunking_and_parsed_lake():
    parser = ResearchPaperParser()

    # Intent classification test
    assert parser.classify_intent("द्राक्षावरील भुरी रोग बुरशीनाशक") == "disease"
    assert parser.classify_intent("युरिया व एसएसपी खत डोस") == "fertilizer"
    assert parser.classify_intent("बाजारभाव लातूर मंडी दर") == "market"
    assert parser.classify_intent("ड्रोन फवारणी अंतर सोप") == "innovation"

    # Chunking test
    sample_text = "word " * 500
    chunks = parser.chunk_text(sample_text, chunk_size_words=300, overlap_words=40)
    assert len(chunks) == 2

    # Parse raw lake items
    parsed_count = parser.parse_all_raw_lake_items()
    assert parsed_count >= 9

    parsed_dir = REPO_ROOT / "data" / "lake" / "parsed"
    assert parsed_dir.exists()
    assert len(list(parsed_dir.glob("*.json"))) >= 9


def test_synthetic_pro_generator():
    generator = SyntheticProGenerator()

    batch = generator.generate_qa_batch(count=12)
    assert len(batch) >= 10

    for item in batch:
        assert item["id"].startswith("synth_pro_")
        assert item["crop"]
        assert "<think>" in item["content_mr"]
        assert "</think>" in item["content_mr"]
        assert "<answer>" in item["content_mr"]
        assert "</answer>" in item["content_mr"]
        assert item["passed_gate"] is False
        assert item["training_eligible"] is False
        assert item["evidence_status"] == "unverified_template"

    path_full, path_sample = generator.save_synthetic_dataset(batch)
    assert path_full.exists()
    assert path_sample.exists()
