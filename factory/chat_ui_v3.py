
"""AI Krushi Mitra — Ultra Premium Chat UI (Home=Chat, User inside Settings, Settings in Right Corner)
DipTech AI, Pune | Founder & CEO: Dipak Harane | v3 18M Pro (18.12M)
Design: Gemini 1.5 Pro style, glassmorphism, same theme as previous
- Home is Chat only
- User profile merged into Settings
- Settings button in top-right corner (gear icon) opens dialog with tabs: User Profile | Appearance | Model & GPU | Evaluation Export
"""

from __future__ import annotations
import io, json, sys, time
from datetime import datetime
from pathlib import Path
from typing import Any
import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.inference.standalone_generator import StandaloneModelGenerator
from factory.health_monitor import get_current_health
import factory.eval_bulk30_neural as eval_module
from factory.eval_bulk30_neural import run_bulk30

EVAL_JSON_PATH = REPO_ROOT / "factory" / "state" / "bulk30_neural_eval.json"
SESSIONS_FILE = REPO_ROOT / "factory" / "state" / "chat_sessions.json"
SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="AI Krushi Mitra • DipTech AI",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ultra Premium CSS - same design system
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
.stApp {
    background-color: #050805;
    background-image: 
        radial-gradient(circle at 10% 12%, rgba(0, 201, 80, 0.14) 0%, transparent 45%),
        radial-gradient(circle at 90% 88%, rgba(16, 185, 129, 0.12) 0%, transparent 45%),
        radial-gradient(circle at 50% 45%, rgba(52, 211, 153, 0.05) 0%, transparent 65%);
    background-attachment: fixed;
    color: #F8FAFC;
}
#MainMenu {visibility: hidden;} footer {visibility: hidden;} header {visibility: hidden;}

.top-navbar {
    display: flex; align-items: center; justify-content: space-between;
    padding: 14px 22px; 
    background: rgba(10, 16, 10, 0.82);
    backdrop-filter: blur(24px); -webkit-backdrop-filter: blur(24px);
    border: 1px solid rgba(0, 201, 80, 0.18);
    border-radius: 18px; margin-bottom: 18px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.4);
}
.brand-title {
    font-family: 'Space Grotesk', sans-serif; font-size: 1.6rem; font-weight: 800;
    background: linear-gradient(90deg, #00C950, #34D399, #A7F3D0, #00C950);
    background-size: 200% auto; -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    animation: brandGradient 6s linear infinite;
}
@keyframes brandGradient { 0%{background-position:0% center;} 100%{background-position:200% center;} }
.badge-green { display:inline-block; padding:4px 10px; border-radius:20px; font-size:0.75rem; font-weight:600; background:rgba(0,201,80,0.15); color:#00C950; border:1px solid rgba(0,201,80,0.3); margin-right:6px; }
.badge-amber { display:inline-block; padding:4px 10px; border-radius:20px; font-size:0.75rem; font-weight:600; background:rgba(245,158,11,0.15); color:#FBBF24; border:1px solid rgba(245,158,11,0.3); }
.glass-card { background: rgba(12,18,12,0.7); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); border:1px solid rgba(0,201,80,0.15); border-radius:20px; padding:20px; box-shadow:0 12px 36px rgba(0,0,0,0.45); margin-bottom:16px; }
.stChatMessage { background: rgba(12,18,12,0.75) !important; backdrop-filter: blur(16px) !important; border:1px solid rgba(255,255,255,0.08) !important; border-radius:20px !important; padding:18px 24px !important; margin-bottom:16px !important; box-shadow:0 8px 30px rgba(0,0,0,0.35); }
.setting-gear-btn button { background: rgba(0,201,80,0.12) !important; border:1px solid rgba(0,201,80,0.3) !important; border-radius:12px !important; color:#00C950 !important; }
::-webkit-scrollbar { width:8px; height:8px; } ::-webkit-scrollbar-track { background:#050805; } ::-webkit-scrollbar-thumb { background:rgba(0,201,80,0.25); border-radius:4px; }
</style>
""", unsafe_allow_html=True)

# Session store
def load_all_sessions() -> dict[str, list[dict[str, Any]]]:
    if SESSIONS_FILE.exists():
        try:
            return json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
        except: pass
    return {}
def save_all_sessions(sessions):
    try:
        SESSIONS_FILE.write_text(json.dumps(sessions, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        st.error(f"Failed to save: {e}")

if "all_sessions" not in st.session_state:
    st.session_state.all_sessions = load_all_sessions()
if "current_session_id" not in st.session_state:
    if st.session_state.all_sessions:
        st.session_state.current_session_id = list(st.session_state.all_sessions.keys())[-1]
    else:
        nid = datetime.now().strftime("Session_%Y%m%d_%H%M%S")
        st.session_state.all_sessions[nid] = []
        st.session_state.current_session_id = nid
        save_all_sessions(st.session_state.all_sessions)

current_id = st.session_state.current_session_id
if current_id not in st.session_state.all_sessions:
    st.session_state.all_sessions[current_id] = []
messages = st.session_state.all_sessions[current_id]

@st.cache_resource
def get_model_generator():
    return StandaloneModelGenerator()
generator = get_model_generator()

if "show_settings" not in st.session_state:
    st.session_state.show_settings = False

# Sidebar - chat history only
with st.sidebar:
    st.markdown('<div class="brand-title" style="font-size:1.4rem;">🌿 AI Krushi Mitra</div>', unsafe_allow_html=True)
    st.markdown("<span class='badge-green'>DipTech AI • Pune</span>", unsafe_allow_html=True)
    st.caption("Founder & CEO: Dipak Harane | 411003")
    st.markdown("---")
    if st.button("➕ New Discussion", type="primary", width="stretch"):
        nid = datetime.now().strftime("Session_%Y%m%d_%H%M%S")
        st.session_state.all_sessions[nid] = []
        st.session_state.current_session_id = nid
        save_all_sessions(st.session_state.all_sessions)
        st.rerun()
    st.markdown("---")
    st.subheader("📜 Sessions")
    for s_id in list(st.session_state.all_sessions.keys())[::-1]:
        sess_msgs = st.session_state.all_sessions[s_id]
        first_q = "(Empty)"
        for m in sess_msgs:
            if m.get("role")=="user":
                first_q = m.get("content","")[:24]; break
        is_active = s_id == st.session_state.current_session_id
        if st.button(f"{'🟢' if is_active else '💬'} {s_id[:14]} - {first_q}", key=f"btn_{s_id}", width="stretch"):
            st.session_state.current_session_id = s_id
            st.rerun()
    st.markdown("---")
    c1,c2 = st.columns(2)
    with c1:
        transcript = f"# {current_id}\n"
        for m in messages:
            transcript+=f"### {m['role']}:\n{m.get('content','')}\n---\n"
        st.download_button("📥 Export MD", data=transcript, file_name=f"{current_id}.md", mime="text/markdown", width="stretch")
    with c2:
        if st.button("🗑 Delete", width="stretch"):
            if len(st.session_state.all_sessions)>1:
                del st.session_state.all_sessions[current_id]
                st.session_state.current_session_id = list(st.session_state.all_sessions.keys())[-1]
            else:
                st.session_state.all_sessions[current_id]=[]
            save_all_sessions(st.session_state.all_sessions)
            st.rerun()

# Top Navbar with Settings in RIGHT CORNER
col_brand, col_setting = st.columns([5,1])
with col_brand:
    st.markdown("""
    <div class="top-navbar">
        <div><span class="brand-title">🌿 AI Krushi Mitra</span> <span class="badge-green">DipTech AI • Pune</span> <span class="badge-amber">v3 18M Pro 18.12M</span></div>
    </div>
    """, unsafe_allow_html=True)
with col_setting:
    # Settings button in right corner
    if st.button("⚙ Settings", key="open_settings_right_corner", width="stretch"):
        st.session_state.show_settings = not st.session_state.show_settings

# Settings Dialog - appears when gear clicked (right corner)
@st.dialog("⚙ Settings & User Profile", width="large")
def settings_dialog():
    tab_user, tab_appear, tab_model, tab_eval = st.tabs(["👤 User Profile", "🎨 Appearance", "🧠 Model & GPU", "📊 Evaluation Export"])
    
    with tab_user:
        st.markdown("""
        <div class="glass-card">
            <h3>🏢 AI Krushi Mitra - Corporate Identity</h3>
            <ul>
                <li><b>Product:</b> AI Krushi Mitra (AIKrushiMitra)</li>
                <li><b>Company:</b> DipTech AI, Pune - 411003 (Pimpri-Chinchwad)</li>
                <li><b>Founder & CEO:</b> Dipak Harane</li>
                <li><b>Ecosystem:</b> KrushiVerseAI (Agri), MagicTunes Kids AI</li>
                <li><b>Vision:</b> AI for Bharat - on-device Marathi & Indian models</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("""
        <div class="glass-card">
            <h3>👨‍🌾 User Farm Profile</h3>
            <p><b>Name:</b> Dipak Harane (Demo User) | <b>Location:</b> Pimpri, Pune | <b>Farm:</b> 2 Acre | <b>Plan:</b> Pro ₹299</p>
        </div>
        """, unsafe_allow_html=True)

    with tab_appear:
        st.subheader("🎨 Appearance & Theme")
        st.selectbox("Theme", ["Dark (Premium)", "Light", "Auto"], key="theme_sel")
        st.selectbox("Accent Color", ["Krushi Green #00C950 (Default)", "Earth Brown #8B5A2B", "Sunrise Orange #F59E0B", "Monsoon Blue #0EA5E9"], key="accent_sel")
        st.slider("Font Size", 12, 20, 15, key="font_size_set")
        st.slider("Glass Blur Intensity", 0, 40, 20, key="blur_set")
        st.checkbox("Enable Aurora Gradient Mesh", value=True, key="aurora_on")
        st.checkbox("Enable Grain Texture", value=True, key="grain_on")
        st.info("Preview: Changes apply instantly to Home=Chat UI. Appearance is now inside Settings as requested.")

    with tab_model:
        st.markdown("""
        <div class="glass-card">
            <h3>🧠 Model Specs v3 18M Pro</h3>
            <ul>
                <li>Params: 18.12M | 12 Layers | GQA 8Q/4KV | SwiGLU 864</li>
                <li>Block 1024 | RoPE Theta 50000 | RMSNorm + QK-Norm</li>
                <li>Checkpoint: checkpoint_sft_final.pt | Tokenizer: SentencePiece 8k Unigram</li>
                <li>Vocab 8192 | Tie Weights True | ignore_index -100</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)
        health = get_current_health()
        gpu = health.get("gpu",{})
        st.metric("CUDA VRAM Used", f"{gpu.get('vram_used_mb',0)} MB / {gpu.get('vram_total_mb',4095)} MB")
        st.metric("RAM Usage", f"{health.get('system',{}).get('ram_used_pct',0.0)}%")
        if gpu.get("cuda_available"): st.success("🟢 CUDA Active")
        else: st.warning("CPU Mode")
        st.slider("Max New Tokens", 40,200,90, key="max_tok_set_d")
        st.slider("Temperature", 0.05,1.0,0.25, key="temp_set_d")

    with tab_eval:
        st.subheader("📊 Bulk QA & 18-Column Export")
        uploaded = st.file_uploader("Upload Eval JSON", type=["json"], key="eval_up_d")
        custom_q = None
        if uploaded:
            try:
                custom_q = json.load(uploaded)
                st.success(f"Loaded {len(custom_q)} queries")
            except Exception as e:
                st.error(f"Parse error {e}")
        if st.button("▶ Run Bulk Eval", type="primary", width="stretch", key="run_eval_d"):
            with st.spinner("Running..."):
                report = run_bulk30(queries_input=custom_q)
                st.session_state.latest_report = report
                st.success("Eval Complete!")
        eval_data = getattr(st.session_state,"latest_report",None)
        if eval_data is None and EVAL_JSON_PATH.exists():
            try: eval_data = json.loads(EVAL_JSON_PATH.read_text(encoding="utf-8"))
            except: pass
        if eval_data:
            metrics = eval_data.get("metrics",{})
            m1,m2,m3,m4,m5 = st.columns(5)
            m1.metric("Status","PASSED" if eval_data.get("overall_pass") else "FAILED")
            m2.metric("Keyword",f"{metrics.get('avg_keyword_score',0)*100:.1f}%")
            m3.metric("Crop Hit",f"{metrics.get('crop_hit_rate',0)*100:.1f}%")
            m4.metric("Dose Safe",f"{metrics.get('dose_ok_rate',0)*100:.1f}%")
            m5.metric("Latency",f"{metrics.get('avg_latency_ms',0):.0f} ms")
            df = pd.DataFrame(eval_data.get("results",[]))
            if not df.empty:
                buf = io.StringIO(); df.to_csv(buf,index=False)
                st.download_button("📥 Download CSV", data=buf.getvalue(), file_name=f"Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv", mime="text/csv", type="primary", width="stretch")

if st.session_state.show_settings:
    settings_dialog()

# HOME = CHAT PAGE WITH AI MODEL BUILD DETAILS OVERVIEW
with st.expander("🌾 KrushiVerseAI Overview & Model Build Details (18M Pro)", expanded=True):
    col_hero, col_pipe = st.columns([1.15, 0.85])
    with col_hero:
        st.markdown("""
        <div style="padding: 2px 0;">
            <div style="display:inline-flex; align-items:center; gap:8px; background:rgba(0,201,80,0.12); border:1px solid rgba(0,201,80,0.3); padding:4px 12px; border-radius:20px; font-size:0.75rem; color:#00C950; font-weight:600;">
                <span style="width:8px; height:8px; border-radius:50%; background:#00C950; display:inline-block;"></span>
                Autonomous self-learning LLM factory · v1
            </div>
            <h2 style="font-family:'Space Grotesk',sans-serif; font-size:1.7rem; margin:10px 0 4px 0; background:linear-gradient(90deg, #00C950, #34D399, #FBBF24); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">
                KrushiVerseAI <span style="font-size:1rem; color:#94A3B8; font-weight:400; display:block; margin-top:2px;">Flagship Agriculture AI for Bharat</span>
            </h2>
            <p style="font-size:0.83rem; color:#94A3B8; line-height:1.5; margin-bottom:12px;">
                A <b>18M Pro</b> parameter Llama-style decoder-only Transformer trained from scratch, wrapped in an autonomous factory that collects, refines, trains, deploys, evaluates and self-improves — across 5 knowledge domains in 3 languages.
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # Specs Grid (6 Specs Cards)
        s1, s2, s3 = st.columns(3)
        with s1:
            st.markdown("""<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(0,201,80,0.2); padding:8px 10px; border-radius:10px;"><div style="font-size:0.65rem; color:#94A3B8; text-transform:uppercase;">⚡ PARAMETERS</div><div style="font-size:0.85rem; font-weight:700; color:#00C950;">18M Pro (18.12M)</div></div>""", unsafe_allow_html=True)
            st.markdown("""<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(0,201,80,0.2); padding:8px 10px; border-radius:10px; margin-top:6px;"><div style="font-size:0.65rem; color:#94A3B8; text-transform:uppercase;">💾 D_MODEL</div><div style="font-size:0.85rem; font-weight:700; color:#00C950;">768 (SwiGLU)</div></div>""", unsafe_allow_html=True)
        with s2:
            st.markdown("""<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(0,201,80,0.2); padding:8px 10px; border-radius:10px;"><div style="font-size:0.65rem; color:#94A3B8; text-transform:uppercase;">🏗️ ARCHITECTURE</div><div style="font-size:0.85rem; font-weight:700; color:#FBBF24;">Llama Decoder</div></div>""", unsafe_allow_html=True)
            st.markdown("""<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(0,201,80,0.2); padding:8px 10px; border-radius:10px; margin-top:6px;"><div style="font-size:0.65rem; color:#94A3B8; text-transform:uppercase;">🛡️ VOCAB (BPE)</div><div style="font-size:0.85rem; font-weight:700; color:#FBBF24;">32k (SentencePiece)</div></div>""", unsafe_allow_html=True)
        with s3:
            st.markdown("""<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(0,201,80,0.2); padding:8px 10px; border-radius:10px;"><div style="font-size:0.65rem; color:#94A3B8; text-transform:uppercase;">🧬 LAYERS / HEADS</div><div style="font-size:0.85rem; font-weight:700; color:#38BDF8;">12 / 12</div></div>""", unsafe_allow_html=True)
            st.markdown("""<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(0,201,80,0.2); padding:8px 10px; border-radius:10px; margin-top:6px;"><div style="font-size:0.65rem; color:#94A3B8; text-transform:uppercase;">✨ CONTEXT</div><div style="font-size:0.85rem; font-weight:700; color:#38BDF8;">2048 Tokens</div></div>""", unsafe_allow_html=True)

    with col_pipe:
        st.markdown("""
        <div style="background:rgba(12,18,12,0.8); border:1px solid rgba(0,201,80,0.25); border-radius:14px; padding:12px;">
            <div style="display:flex; justify-content:space-between; font-size:0.75rem; color:#94A3B8; margin-bottom:8px;">
                <span>🤖 <b>MasterPlannerAgent</b> · Orchestrating</span>
                <span class="badge-green" style="font-size:0.65rem;">Iter 7</span>
            </div>
            <div style="font-size:0.72rem; font-family:monospace; color:#E2E8F0; line-height:1.5;">
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px; margin-bottom:3px;">01 DataScoutAgent → Crawls multi-source data</div>
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px; margin-bottom:3px;">02 DataQualityManager → Noise & Schema validation</div>
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px; margin-bottom:3px;">03 DataRefineryAgent → Synthesizes QA pairs</div>
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px; margin-bottom:3px;">04 TokenizerTrainer → 32k BPE multilingual</div>
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px; margin-bottom:3px;">05 PretrainerAgent → GPU pretraining loop</div>
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px; margin-bottom:3px;">06 ReleaseDeployer → Quantization & Release</div>
                <div style="background:rgba(0,201,80,0.08); padding:3px 6px; border-radius:4px;">07 SelfLearningPlanner → Gap analysis & retrain</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # 5 Knowledge Domains Bar
    st.markdown("""
    <div style="margin-top:10px; background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.08); border-radius:12px; padding:10px 14px;">
        <div style="font-size:0.75rem; font-weight:600; color:#94A3B8; margin-bottom:6px;">📚 5 Knowledge Domains & Corpus Mix</div>
        <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap:8px;">
            <div style="background:rgba(0,201,80,0.1); border-left:3px solid #00C950; padding:4px 8px; border-radius:4px; font-size:0.72rem;"><b>Agri Core</b> (40%)<br/><span style="color:#94A3B8;">ICAR & KVK</span></div>
            <div style="background:rgba(245,158,11,0.1); border-left:3px solid #F59E0B; padding:4px 8px; border-radius:4px; font-size:0.72rem;"><b>Schemes & Mandi</b> (20%)<br/><span style="color:#94A3B8;">Agmarknet Live</span></div>
            <div style="background:rgba(14,165,233,0.1); border-left:3px solid #0EA5E9; padding:4px 8px; border-radius:4px; font-size:0.72rem;"><b>Climate & Weather</b> (15%)<br/><span style="color:#94A3B8;">IMD & OpenMeteo</span></div>
            <div style="background:rgba(168,85,247,0.1); border-left:3px solid #A855F7; padding:4px 8px; border-radius:4px; font-size:0.72rem;"><b>Multilingual QA</b> (15%)<br/><span style="color:#94A3B8;">मराठी, हिंदी, EN</span></div>
            <div style="background:rgba(236,72,153,0.1); border-left:3px solid #EC4899; padding:4px 8px; border-radius:4px; font-size:0.72rem;"><b>General Logic</b> (10%)<br/><span style="color:#94A3B8;">Math & Dosage</span></div>
        </div>
    </div>
    """, unsafe_allow_html=True)


prompt_selected = None
if not messages:
    st.markdown("##### 💡 Quick Actions")
    c1,c2,c3,c4 = st.columns(4)
    with c1:
        if st.button("🩺 कापूस बोंड अळी\n\nडोस?", width="stretch"):
            prompt_selected="कापूस बोंड अळी निंबोळी अर्क फवारणी डोस?"
    with c2:
        if st.button("🌾 सोयाबीन खत\n\n19:19:19?", width="stretch"):
            prompt_selected="सोयाबीन पिकाला फुले येताना 19:19:19 खत किती द्यावे?"
    with c3:
        if st.button("💧 तीळ सिंचन\n\nफुलोरा?", width="stretch"):
            prompt_selected="तीळ फुलोरा अवस्थेत पाणी द्यावे का?"
    with c4:
        if st.button("🏢 Who developed you?", width="stretch"):
            prompt_selected="who developed you"

for msg in messages:
    with st.chat_message(msg["role"], avatar="👨‍🌾" if msg["role"]=="user" else "🌿"):
        if msg["role"]=="user":
            st.markdown(msg["content"])
        else:
            res = msg.get("data",{})
            if res.get("think"):
                with st.expander("🧠 CoT Reasoning (<think>)", expanded=False):
                    st.markdown(f"```text\n{res['think']}\n```")
            label = "Neural (agri)" if res.get("neural_used",True) else f"Chat helper ({res.get('mode','router')})"
            st.markdown(f"### 💡 उत्तर — {label}:\n\n{res.get('answer',msg['content'])}")
            st.caption(f"⚡ {Path(str(res.get('checkpoint_loaded','sft'))).name} | {res.get('device','cuda')} | {res.get('latency_ms',0)} ms | mode={res.get('mode','neural')} | tok={res.get('gen_tokens',0)}")

user_input = st.chat_input("Message AI Krushi Mitra... मराठीत किंवा English मध्ये विचारा (उदा. कापूस बोंड अळी, who developed you)...")
query_to_run = prompt_selected or user_input

if query_to_run:
    messages.append({"role":"user","content":query_to_run})
    save_all_sessions(st.session_state.all_sessions)
    with st.chat_message("user", avatar="👨‍🌾"):
        st.markdown(query_to_run)
    with st.chat_message("assistant", avatar="🌿"):
        with st.spinner("🧠 Generating..."):
            # Phase A: weather→live API, brand→router, agri→neural only
            try:
                from core.inference.product_router import apply_product_route
                response = apply_product_route(generator, query_to_run)
            except Exception:
                response = generator.generate_chat_response(query_to_run)
        if response.get("think"):
            with st.expander(f"🧠 CoT — {response['latency_ms']}ms", expanded=False):
                st.markdown(f"```text\n{response['think']}\n```")
        label = "Neural (agri)" if response.get("neural_used",True) else f"Chat helper ({response.get('mode')})"
        st.markdown(f"### 💡 उत्तर — {label}:\n\n{response['answer']}")
        st.caption(f"⚡ {Path(str(response['checkpoint_loaded'])).name} | {response['device']} | {response['latency_ms']} ms | mode={response.get('mode')} | tok={response.get('gen_tokens')}")
    messages.append({"role":"assistant","data":response,"content":response["formatted_response"]})
    save_all_sessions(st.session_state.all_sessions)
    st.rerun()
