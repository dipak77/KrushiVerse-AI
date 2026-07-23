"""Phase 8 Acceptance Tests — UI Chat Interface and 10 Chat Proof Validation."""

import json
from pathlib import Path
import pytest

from app.services.agri_chat_service import AgriChatService
from eval.generate_10_chat_proofs import generate_10_proofs

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_10_chat_proof_generation():
    proofs = generate_10_proofs()
    assert len(proofs) == 10

    for proof in proofs:
        assert proof["num"] >= 1
        assert proof["query"]
        assert proof["think"]
        assert proof["answer"]
        assert len(proof["citations"]) > 0
        assert proof["grounding_passed"] is True

    md_report = REPO_ROOT / "docs" / "10_CHAT_PROOF_RESULTS.md"
    json_report = REPO_ROOT / "factory" / "state" / "10_CHAT_PROOF_RESULTS.json"
    assert md_report.exists()
    assert json_report.exists()


def test_chat_ui_v3_file_exists():
    chat_ui_file = REPO_ROOT / "factory" / "chat_ui_v3.py"
    assert chat_ui_file.exists()
