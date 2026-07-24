"""Pure PyTorch .pt Model Neural Chat Interface for KrushiVerse-AI 18M Pro.

Loads fine-tuned MiniLMPro (18.12M params) directly from `.pt` checkpoint file (`checkpoint_sft_final.pt`).
Executes pure neural network token generation (`model.generate()`) without external search/RAG systems.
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

from mini.inference.standalone_generator import StandaloneModelGenerator
from factory.health_monitor import get_current_health

# Page Config
st.set_page_config(
    page_title="🧠 Pure .pt Neural Model Chat — KrushiVerseAI 18M Pro",
    page_icon="🧠",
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
    </style>
    """,
    unsafe_allow_html=True
)

@st.cache_resource
def get_model_generator() -> StandaloneModelGenerator:
    return StandaloneModelGenerator()

generator = get_model_generator()

# Sidebar — Model & Telemetry
with st.sidebar:
    st.image("https://img.icons8.com/color/96/brain.png", width=70)
    st.title("🧠 Neural Model .pt Engine")
    st.caption("KrushiVerseAI 18M Pro — Pure Neural Inference")

    st.markdown("---")
    st.subheader("⚙️ Model Weights (.pt)")
    ckpt_name = Path(str(generator.ckpt_loaded)).name if generator.ckpt_loaded else "unknown"
    st.info(
        f"**Loaded Checkpoint:** `{ckpt_name}`\n\n"
        f"**Device:** `{generator.device}`\n\n"
        f"**Tokenizer:** `{'SentencePiece' if generator.sp is not None else 'word'}`\n\n"
        f"**Params:** `{generator.model.get_num_params()/1e6:.2f}M`"
    )
    max_tokens = st.slider("Max new tokens", 40, 160, 90, 10)
    temperature = st.slider("Temperature", 0.05, 0.9, 0.25, 0.05)

    st.markdown("---")
    st.subheader("💻 Hardware Telemetry")
    health = get_current_health()
    gpu = health.get("gpu", {})
    st.metric("CUDA VRAM Used", f"{gpu.get('vram_used_mb', 0)} MB / {gpu.get('vram_total_mb', 4095)} MB")
    st.metric("RAM Used", f"{health.get('system', {}).get('ram_used_pct', 0.0)}%")
    if gpu.get("cuda_available"):
        st.success("🟢 CUDA GPU Active")
    else:
        st.warning("CPU mode")

    if st.button("🗑️ Clear Chat History"):
        st.session_state.messages = []
        st.rerun()

# Header Banner
st.title("🧠 KrushiVerseAI 18M Pro — Pure PyTorch .pt Model Chat")
st.markdown(
    "This app uses a **small agri-only neural model** (`checkpoint_sft_final.pt` on CUDA). "
    "Greetings / “who are you” use a **chat helper**; farm questions use **neural generate**."
)

# Quick Sample Prompt Buttons (10 Gap Scenarios)
st.markdown("#### 💡 Quick Model Prompts (10 Gap Test Scenarios)")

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
            with st.expander("🧠 Model CoT Reasoning (<think> block)", expanded=False):
                st.markdown(f"```text\n{res['think']}\n```")
            st.markdown(f"### 💡 **उत्तर (Neural Model Output):**\n\n{res['answer']}")
            st.caption(f"⚡ Checkpoint: `{res['checkpoint_loaded']}` | Device: `{res['device']}` | Latency: `{res.get('latency_ms', 0)} ms`")

# User Chat Input
user_input = st.chat_input("आपला कृषी प्रश्न विचारा (उदा. तीळ फुलोरा सिंचन सल्ला)...")
query_to_run = prompt_selected or user_input

if query_to_run:
    st.session_state.messages.append({"role": "user", "content": query_to_run})
    with st.chat_message("user"):
        st.markdown(query_to_run)

    with st.chat_message("assistant"):
        with st.spinner(f"🧠 PyTorch MiniLMPro (.pt) generating tokens on {generator.device}..."):
            response = generator.generate_chat_response(
                query_to_run,
                max_tokens=int(max_tokens),
                temperature=float(temperature),
            )

        if response.get("think"):
            with st.expander(f"🧠 Model CoT Reasoning — Latency {response['latency_ms']}ms", expanded=False):
                st.markdown(f"```text\n{response['think']}\n```")

        mode = response.get("mode") or ("neural" if response.get("neural_used", True) else "router")
        label = "Neural (agri model)" if response.get("neural_used", True) else f"Chat helper ({mode})"
        st.markdown(f"### 💡 **उत्तर — {label}:**\n\n{response['answer']}")
        st.caption(
            f"⚡ `{Path(str(response['checkpoint_loaded'])).name}` | "
            f"{response['device']} | {response['latency_ms']} ms | "
            f"mode={mode} | tok={response.get('gen_tokens')} | {response.get('tokenizer')}"
        )

    st.session_state.messages.append({"role": "assistant", "data": response, "content": response["formatted_response"]})
