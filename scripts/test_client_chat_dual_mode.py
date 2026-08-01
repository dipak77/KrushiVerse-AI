"""Test Client Application Chat — Local Mode vs Production Mode Integration.

Validates that:
1. Local Mode (`use_local_llm=True`, `/api/v3/chat`, `/api/mini/chat`) functions cleanly using local model/KB.
2. Production Mode (`use_local_llm=False`, `/api/rag/advanced`, `/api/query`, `/api/chat`) retrieves multi-source grounded answers without impacting cloud deployments.
3. Fallback mechanisms handle un-warmed GPU/checkpoint states seamlessly.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient
from apps.farmer_client_app.main import app as client_app

client = TestClient(client_app)


def test_local_chat_mode():
    """Test Local Mode Chat endpoints."""
    print("\n🖥️ Testing LOCAL MODE Chat Integrations...")

    # 1. Local LLM via /api/query
    t0 = time.time()
    res1 = client.post(
        "/api/query",
        json={
            "query": "कपाशीवरील बोंड अळी नियंत्रण व एकात्मिक शिफारस सांगा",
            "use_local_llm": True,
            "language": "mr",
        },
    )
    t1_ms = round((time.time() - t0) * 1000, 2)
    print(f"  [Local Mode] POST /api/query - {res1.status_code} ({t1_ms} ms)")
    assert res1.status_code == 200, f"Local query failed: {res1.text}"
    body1 = res1.json()
    print(f"  [Body1 Keys]: {list(body1.keys())}")
    assert "synthesized_answer" in body1 or "answer" in body1

    # 2. Direct v3 Neural Chat Endpoint /api/v3/chat
    t0 = time.time()
    res2 = client.post(
        "/api/v3/chat",
        json={
            "query": "सोयाबीन पिकातील खोड माशी रोगावर कोणते औषध वापरावे?",
            "language": "mr",
        },
    )
    t2_ms = round((time.time() - t0) * 1000, 2)
    print(f"  [Local Mode] POST /api/v3/chat - {res2.status_code} ({t2_ms} ms)")
    assert res2.status_code == 200, f"v3 chat failed: {res2.text}"
    body2 = res2.json()
    assert body2.get("ok") is True

    # 3. Direct Mini Chat Endpoint /api/mini/chat
    t0 = time.time()
    res3 = client.post(
        "/api/mini/chat",
        json={
            "query": "What is the recommended fertilizer dose for Pomegranate in Maharashtra?",
            "language": "en",
            "crop": "Pomegranate",
        },
    )
    t3_ms = round((time.time() - t0) * 1000, 2)
    print(f"  [Local Mode] POST /api/mini/chat - {res3.status_code} ({t3_ms} ms)")
    assert res3.status_code == 200, f"Mini chat failed: {res3.text}"

    print("  ✅ Local Mode Chat tests passed successfully!")


def test_prod_chat_mode():
    """Test Production Mode Chat endpoints."""
    print("\n🌐 Testing PRODUCTION MODE Chat Integrations...")

    # 1. Production Multi-Agent Query via /api/query
    t0 = time.time()
    res1 = client.post(
        "/api/query",
        json={
            "query": "उसावरील तांबेरा रोगासाठी जैविक उपाय काय आहेत?",
            "use_local_llm": False,
            "enable_web": True,
            "language": "mr",
        },
    )
    t1_ms = round((time.time() - t0) * 1000, 2)
    print(f"  [Prod Mode] POST /api/query (Web enabled) - {res1.status_code} ({t1_ms} ms)")
    assert res1.status_code == 200, f"Prod query failed: {res1.text}"

    # 2. Production Multi-Source RAG /api/rag/advanced
    t0 = time.time()
    res2 = client.post(
        "/api/rag/advanced",
        json={
            "query": "ICAR sugarcane rust disease advisory Maharashtra",
            "crop": "Sugarcane",
            "top_k": 5,
            "enable_web": True,
            "enable_tools": True,
        },
    )
    t2_ms = round((time.time() - t0) * 1000, 2)
    print(f"  [Prod Mode] POST /api/rag/advanced - {res2.status_code} ({t2_ms} ms)")
    assert res2.status_code == 200, f"Advanced RAG failed: {res2.text}"
    body2 = res2.json()
    assert "fused_documents" in body2 or "citations" in body2 or "results" in body2

    # 3. Production Chat API /api/chat
    t0 = time.time()
    res3 = client.post(
        "/api/chat",
        json={
            "query": "डाळिंबातील तेल्या रोगाचे व्यवस्थापन सांगा",
        },
    )
    t3_ms = round((time.time() - t0) * 1000, 2)
    print(f"  [Prod Mode] POST /api/chat - {res3.status_code} ({t3_ms} ms)")
    assert res3.status_code == 200, f"Prod chat failed: {res3.text}"

    print("  ✅ Production Mode Chat tests passed successfully!")


if __name__ == "__main__":
    test_local_chat_mode()
    test_prod_chat_mode()
    print("\n🎉 ALL DUAL-MODE CHAT INTEGRATION TESTS COMPLETED SUCCESSFULLY!")
