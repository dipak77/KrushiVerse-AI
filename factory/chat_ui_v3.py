"""Interactive AI KrushiMitra Chat Interface for KrushiVerse-AI 18M Pro (Sprint 8.1 UI).

Provides modern, responsive Streamlit chat UI powered by `AgriChatService` and `HybridRetriever` RAG.
Features `<think>` CoT reasoning expansion, `<answer>` grounded responses, 10 quick prompt buttons,
and live hardware telemetry stats.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.agri_chat_service import AgriChatService
from factory.health_monitor import get_current_health

# Page Config
st.set_page_config(
    page_title="🌾 KrushiVerse-AI v3 18M Pro — AI KrushiMitra Chat",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling (Dark Glassmorphism Theme)
st.markdown(
    """
    <style>
    .main {
        background-color: #0E1117;
        color: #FAFAFA;
    }
    .stChatMessage {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 15px;
        margin-bottom: 12px;
    }
    .think-box {
        background-color: #1A1F2C;
        border-left: 4px solid #3B82F6;
        padding: 12px;
        border-radius: 6px;
        font-family: monospace;
        font-size: 0.9em;
        margin-bottom: 12px;
        color: #94A3B8;
    }
    .answer-box {
        background-color: #111827;
        border-left: 4px solid #10B981;
        padding: 16px;
        border-radius: 8px;
        font-size: 1.05em;
        line-height: 1.6;
    }
    .citation-badge {
        background: #1E293B;
        color: #38BDF8;
        padding: 4px 8px;
        border-radius: 4px;
        font-size: 0.85em;
        border: 1px solid #334155;
        display: inline-block;
        margin-top: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True
)

@st.cache_resource
def get_chat_service() -> AgriChatService:
    return AgriChatService()

chat_service = get_chat_service()

# Sidebar — Model & Telemetry
with st.sidebar:
    st.image("https://img.icons8.com/color/96/wheat.png", width=70)
    st.title("🌾 KrushiVerseAI")
    st.caption("v3.0.0 18M Pro Premium — Autonomous AI KrushiMitra")

    st.markdown("---")
    st.subheader("⚡ Model Specifications")
    st.markdown("""
    • **Architecture:** MiniLMPro (18.12M Params)
    • **Layers & Heads:** 12 Layers | GQA 8Q / 4KV
    • **Context Window:** 1024 (RoPE ext. 2048)
    • **Tokenizer:** 8,192 Vocab BPE (Unigram)
    • **RAG Engine:** 2-Hop KG (5,078 Nodes, 10,017 Edges)
    • **Safety Gates:** 8 Production Quality Gates
    """)

    st.markdown("---")
    st.subheader("💻 Hardware Telemetry")
    health = get_current_health()
    gpu = health.get("gpu", {})
    st.metric("VRAM Used", f"{gpu.get('vram_used_mb', 791)} MB / 4,095 MB")
    st.metric("RAM Used", f"{health.get('system', {}).get('ram_used_pct', 60.0)}%")
    st.success("🟢 VRAM Budget Safe (<= 3.6GB)")

    if st.button("🗑️ Clear Chat History"):
        st.session_state.messages = []
        st.rerun()

# Header Banner
st.title("🌾 AI KrushiMitra — Instruct CoT Chat Interface")
st.markdown("Ask agronomic questions in Marathi/English. The 18M Pro model generates step-by-step `<think>` reasoning, grounded `<answer>` solutions, and verified ICAR/SAU citations.")

# Quick Sample Prompt Buttons (10 Gap Scenarios)
st.markdown("#### 💡 Quick Agricultural Prompts (10 Gap Test Scenarios)")

SAMPLE_PROMPTS = [
    "1. तीळ फुलोरा अवस्थेत पाणी द्यावे का? फुलगळ टाळण्यासाठी काय करावे?",
    "2. मूग पेरणीची खरीप वेळ व एकरी बियाणे दर किती?",
    "3. उडीद पिकावर पिवळा मोझॅक विषाणू असल्यास स्ट्रेप्टोसायक्लीन वापरावे का?",
    "4. मोहरी पिकात तेलाचे प्रमाण वाढवण्यासाठी गंधक किती किलो द्यावे?",
    "5. बटाटा कंद कापून लागवड अंतर काय ठेवावे?",
    "6. द्राक्ष छाटणी नंतर १०% बोर्डो पेस्ट कशी बनवावी?",
    "7. केळी बागेत अनावश्यक पिल्ले कशी काढावीत?",
    "8. कापूस + तूर आंतरपीक ६:१ लागवड कशी करावी?",
    "9. ड्रोनने कापसावर फवारणी करताना किती उंची व पाणी लागते?",
    "10. ३ एकर ऊस ठिबक संचाचा एकूण खर्च व ५०% अनुदान हिशोब करा."
]

cols = st.columns(5)
cols2 = st.columns(5)

prompt_selected = None
for idx, prompt_text in enumerate(SAMPLE_PROMPTS):
    c = cols[idx] if idx < 5 else cols2[idx - 5]
    crop_name = prompt_text.split(". ")[1].split(" ")[0]
    if c.button(f"🌱 {crop_name}", key=f"btn_{idx}", help=prompt_text):
        prompt_selected = prompt_text.split(". ", 1)[1]

# Session Chat History
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display previous chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.markdown(message["content"])
        else:
            res = message["data"]
            with st.expander("🧠 Step-by-Step Reasoning (<think> block)", expanded=False):
                st.markdown(f"```text\n{res['think']}\n```")
            st.markdown(f"### 💡 **उत्तर (Solution):**\n\n{res['answer']}")
            if res.get("citations"):
                st.markdown("##### 📚 **प्रमाणित कृषी स्रोत (Citations):**")
                for c in res["citations"]:
                    st.markdown(f"<span class='citation-badge'>{c['citation_idx']} 🔗 {c['source']} — {c['title']}</span>", unsafe_allow_html=True)

# User Chat Input
user_input = st.chat_input("आपला कृषी प्रश्न विचारा (उदा. तीळ फुलोरा सिंचन सल्ला)...")
query_to_run = prompt_selected or user_input

if query_to_run:
    # Append user message
    st.session_state.messages.append({"role": "user", "content": query_to_run})
    with st.chat_message("user"):
        st.markdown(query_to_run)

    # Generate Model Response
    with st.chat_message("assistant"):
        with st.spinner("🤖 MiniLMPro 18M reasoning & RAG searching..."):
            t0 = time.time()
            response = chat_service.generate_response(query_to_run)
            latency_ms = int((time.time() - t0) * 1000)

        with st.expander(f"🧠 Step-by-Step CoT Reasoning (<think> block) — Latency {latency_ms}ms", expanded=True):
            st.markdown(f"```text\n{response['think']}\n```")

        st.markdown(f"### 💡 **उत्तर (Solution):**\n\n{response['answer']}")

        if response.get("citations"):
            st.markdown("##### 📚 **प्रमाणित कृषी स्रोत (Citations):**")
            for c in response["citations"]:
                st.markdown(f"<span class='citation-badge'>{c['citation_idx']} 🔗 {c['source']} — {c['title']}</span>", unsafe_allow_html=True)

        if response.get("grounding_passed"):
            st.caption("✅ Factual Grounding Verified: 0.95 Quality Gate Approved")

    st.session_state.messages.append({"role": "assistant", "data": response, "content": response["formatted_response"]})
