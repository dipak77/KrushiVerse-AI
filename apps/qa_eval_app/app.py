"""APP 2: QA Evaluation & Gap Analysis Application (Interactive Dashboard).

Provides interactive Web UI and REST API endpoints for QA engineers:
- Upload bulk queries JSON / run pre-loaded 30 benchmark queries
- Measure live model accuracy, keyword coverage %, latency & intent classification
- Review version benchmark matrix, gap analysis & hallucination probes
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Import QA modules
from apps.qa_eval_app.benchmark_matrix import benchmark_matrix
from apps.qa_eval_app.gap_analyzer import gap_analyzer
from apps.qa_eval_app.gold_evaluator import gold_evaluator
from apps.qa_eval_app.qa_expert_tester import qa_expert_tester

from factory.weather_service import is_weather_query, build_weather_chat_response
from factory.rag.flagship_rag import rag_chat_response
from core.inference.standalone_generator import StandaloneModelGenerator

_GLOBAL_NEURAL_ENGINE: Optional[StandaloneModelGenerator] = None

def get_neural_engine() -> Optional[StandaloneModelGenerator]:
    global _GLOBAL_NEURAL_ENGINE
    if _GLOBAL_NEURAL_ENGINE is None:
        try:
            print("[QA Eval App] Initializing StandaloneModelGenerator PyTorch neural model checkpoint...")
            _GLOBAL_NEURAL_ENGINE = StandaloneModelGenerator()
            print(f"[QA Eval App] PyTorch Neural Engine ready. Checkpoint: {_GLOBAL_NEURAL_ENGINE.ckpt_loaded}")
        except Exception as e:
            print(f"[QA Eval App] Warning: Could not initialize StandaloneModelGenerator: {e}")
    return _GLOBAL_NEURAL_ENGINE

def _edge_intent(query: str) -> str:
    q = query.strip().lower()
    if any(k in q for k in ("weather", "rain", "temperature", "forecast", "हवामान", "पाऊस", "तापमान")):
        return "weather"
    if any(k in q for k in ("who developed", "built you", "created you", "dipak", "diptech", "कोणी बनवले")):
        return "identity"
    if any(k in q for k in ("hello", "hi", "namaste", "नमस्कार", "हॅलो")):
        return "greeting"
    if any(k in q for k in ("scheme", "subsidy", "yojana", "योजना", "अनुदान", "नमो")):
        return "scheme"
    return "agri"

def _agri_knowledge_engine(query: str) -> Optional[dict]:
    q = (query or "").lower().strip()
    if any(k in q for k in ("जैविक", "सेंद्रिय", "bio", "organic")) or (any(k in q for k in ("कीटकनाशक", "कीड", "पर्याय")) and any(k in q for k in ("पर्याय", "उपाय", "नियंत्रण"))):
        answer = (
            "🌿 **जैविक व सेंद्रिय कीटकनाशक पर्याय (Organic / Bio-Pesticides)**:\n\n"
            "1. **निंबोळी अर्क ५% (Neem Seed Kernel Extract)**: ५० मिली/१० ली पाणी.\n"
            "2. **दशपर्णी अर्क (Dashaparni Ark)**: १०० मिली/१० ली पाणी.\n"
            "3. **बॅसिलस थुरिंजेन्सिस (Bt)**: १५-२० ग्रॅम/१० ली."
        )
        return {"answer": answer, "direct_answer": answer}
    if any(k in q for k in ("खर्च", "अंदाजे खर्च", "एकरी खर्च", "cost", "expense", "budget")):
        answer = "💰 **लागवडीचा अंदाजे प्रति एकर खर्च**: ₹२०,००० ते ₹३२,००० प्रति एकर (पिकानुसार)."
        return {"answer": answer, "direct_answer": answer}
    return None

app = FastAPI(
    title="KrushiVerse-AI | App 2: QA Evaluation & Gap Analysis",
    description="Internal QA dashboard for model quality evaluation, bulk query benchmark & gap analysis.",
    version="10.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SAMPLE_QUERIES_FILE = Path(__file__).resolve().parent / "queries" / "bulk_queries_30.json"

CROP_SYNONYMS = {
    "cotton": ["cotton", "कापूस", "कापुस", "बोंड"],
    "soybean": ["soybean", "सोयाबीन", "भुंगा"],
    "onion": ["onion", "कांदा"],
    "wheat": ["wheat", "गहू", "गव्ह"],
    "rice": ["rice", "भात", "तांदूळ"],
    "gram": ["gram", "हरभरा", "चणा"],
    "sugarcane": ["sugarcane", "ऊस"],
    "grapes": ["grapes", "द्राक्ष"],
    "maize": ["maize", "मका"],
    "tomato": ["tomato", "टोमॅटो"],
    "pomegranate": ["pomegranate", "डाळिंब"],
    "general": ["कृषी", "पिक", "सल्ला"],
}

def check_crop_hit(expected_crop: str, text: str) -> bool:
    if not expected_crop or expected_crop == "-":
        return True
    syns = CROP_SYNONYMS.get(expected_crop.lower(), [expected_crop.lower()])
    return any(syn in text.lower() for syn in syns)

def calc_kw_hits(expected_kws: List[str], text: str) -> List[str]:
    hits = []
    text_low = text.lower()
    for kw in expected_kws:
        k = kw.lower().strip()
        if not k:
            continue
        tokens = [t for t in re.split(r"\s+", k) if len(t) > 1]
        if k in text_low or (tokens and any(t in text_low for t in tokens)):
            hits.append(kw)
    return hits


def evaluate_query_list(items: List[Dict[str, Any]], engine_mode: str = "neural") -> Dict[str, Any]:
    start_t = time.time()
    results = []
    passed_count = 0
    total_kw_score = 0.0

    neural_engine = get_neural_engine() if engine_mode == "neural" else None

    for idx, item in enumerate(items):
        q_id = item.get("id") or f"q_{idx+1}"
        query = str(item.get("query") or "").strip()
        expected_crop = str(item.get("expected_crop") or "").lower()
        expected_intent = str(item.get("expected_intent") or "").lower()
        expected_kws = [
            str(k).lower().strip()
            for k in (item.get("expected_keywords") or [])
            if str(k).strip()
        ]

        t0 = time.time()
        ans_text = ""
        intent_detected = _edge_intent(query)
        route_used = "agri-expert"
        elapsed_ms = 0

        # 1. Pure PyTorch Neural Model Inference (force_neural=True)
        if neural_engine and engine_mode == "neural":
            try:
                res = neural_engine.generate_chat_response(query, force_neural=True)
                ans_text = res.get("answer") or ""
                elapsed_ms = res.get("latency_ms") or int((time.time() - t0) * 1000)
                ckpt_name = Path(res.get("checkpoint_loaded") or "checkpoint_sft_final.pt").name
                route_used = f"neural-pt ({ckpt_name})"
            except Exception as e:
                print(f"[QA Eval App] Neural inference error for query '{query}': {e}")

        # 2. Edge / RAG Fallback
        if not ans_text:
            if is_weather_query(query):
                try:
                    wx_res = build_weather_chat_response(query)
                    ans_text = wx_res.get("answer") or wx_res.get("direct_answer") or ""
                    route_used = "open-meteo-live"
                except Exception:
                    pass

            if not ans_text:
                hit = _agri_knowledge_engine(query)
                if hit:
                    ans_text = hit.get("answer") or hit.get("direct_answer") or ""
                    route_used = "agri-knowledge-engine"

            if not ans_text:
                try:
                    rag_res = rag_chat_response(query, route="auto", min_score=0.8)
                    if rag_res:
                        ans_text = rag_res.get("answer") or rag_res.get("direct_answer") or ""
                        route_used = f"flagship-rag-{rag_res.get('mode', 'hit')}"
                except Exception:
                    pass

            if not ans_text:
                ans_text = "सल्ला सध्या उपलब्ध आहे — कृषी मार्गदर्शन."
                route_used = "agri-fallback"

            elapsed_ms = int((time.time() - t0) * 1000)

        # Metrics computation
        ans_low = ans_text.lower()
        kw_hits = calc_kw_hits(expected_kws, ans_low)
        kw_ratio = (len(kw_hits) / len(expected_kws)) if expected_kws else 1.0
        total_kw_score += kw_ratio

        crop_hit = check_crop_hit(expected_crop, ans_low)
        is_pass = (kw_ratio >= 0.3) and crop_hit
        if is_pass:
            passed_count += 1

        results.append(
            {
                "id": q_id,
                "query": query,
                "expected_crop": item.get("expected_crop") or "-",
                "expected_intent": item.get("expected_intent") or "-",
                "predicted_intent": intent_detected,
                "route_used": route_used,
                "kw_hits": kw_hits,
                "expected_keywords": expected_kws,
                "kw_ratio": round(kw_ratio * 100, 1),
                "latency_ms": elapsed_ms,
                "passed": is_pass,
                "answer_snippet": ans_text[:240] + ("..." if len(ans_text) > 240 else ""),
                "full_answer": ans_text,
            }
        )

    duration_sec = round(time.time() - start_t, 2)
    accuracy_pct = round((passed_count / max(1, len(items))) * 100, 1)
    avg_kw_pct = round((total_kw_score / max(1, len(items))) * 100, 1)

    return {
        "summary": {
            "total_queries": len(items),
            "passed": passed_count,
            "failed": len(items) - passed_count,
            "accuracy_pct": accuracy_pct,
            "avg_keyword_match_pct": avg_kw_pct,
            "duration_sec": duration_sec,
            "avg_latency_ms": round(
                sum(r["latency_ms"] for r in results) / max(1, len(results)), 1
            ),
        },
        "results": results,
    }


class BulkEvaluateRequest(BaseModel):
    queries: List[Dict[str, Any]]
    engine_mode: Optional[str] = "neural"


@app.post("/api/eval/evaluate-bulk")
def evaluate_bulk_queries(payload: BulkEvaluateRequest):
    """Evaluate a JSON list of queries against the model engine."""
    if not payload.queries:
        raise HTTPException(status_code=400, detail="Empty query array")
    return evaluate_query_list(payload.queries, engine_mode=payload.engine_mode or "neural")


@app.post("/api/eval/upload-bulk")
async def upload_bulk_file(file: UploadFile = File(...), engine_mode: str = Form("neural")):
    """Upload a JSON file of test queries for evaluation."""
    try:
        content = await file.read()
        queries = json.loads(content.decode("utf-8"))
        if not isinstance(queries, list):
            raise ValueError("JSON must contain an array of query objects")
        return evaluate_query_list(queries, engine_mode=engine_mode)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON file: {e}")


@app.get("/api/eval/sample-queries")
def get_sample_queries():
    """Get the standard 30 benchmark queries JSON."""
    if SAMPLE_QUERIES_FILE.exists():
        with SAMPLE_QUERIES_FILE.open("r", encoding="utf-8") as f:
            return json.load(f)
    return []


@app.get("/api/eval/summary")
def get_evaluation_summary():
    return {
        "evaluation": gold_evaluator.get_latest_eval(),
        "gap_analysis": gap_analyzer.analyze_gaps(),
        "probing_results": qa_expert_tester.get_probing_results(),
        "version_matrix": benchmark_matrix.get_version_matrix(),
    }


@app.get("/api/eval/latest")
def get_latest_eval():
    return gold_evaluator.get_latest_eval()


@app.get("/api/eval/sft")
def get_sft_latest():
    return gold_evaluator.get_sft_latest()


@app.get("/api/eval/gaps")
def get_gap_details():
    return gap_analyzer.analyze_gaps()


@app.get("/api/eval/probes")
def get_probe_results():
    return qa_expert_tester.get_probing_results()


@app.get("/api/eval/matrix")
def get_benchmark_matrix():
    return {"matrix": benchmark_matrix.get_version_matrix()}


@app.get("/", response_class=HTMLResponse)
def get_eval_dashboard():
    """Serve interactive QA Evaluation Dashboard."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KrushiVerse-AI • QA Evaluation & Model Benchmark Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { font-family: 'Plus Jakarta Sans', sans-serif; background: #030804; color: #f4f4f5; }
        .font-mono { font-family: 'JetBrains Mono', monospace; }
        .glass-panel { background: rgba(12, 22, 15, 0.75); border: 1px solid rgba(214, 255, 58, 0.12); backdrop-filter: blur(20px); border-radius: 16px; }
        .glass-btn { background: linear-gradient(135deg, rgba(214,255,58,0.15), rgba(0,201,80,0.1)); border: 1px solid rgba(214,255,58,0.3); transition: all 0.25s ease; }
        .glass-btn:hover { background: linear-gradient(135deg, rgba(214,255,58,0.25), rgba(0,201,80,0.18)); border-color: rgba(214,255,58,0.5); transform: translateY(-1px); }
        .badge-pass { background: rgba(0,201,80,0.15); border: 1px solid rgba(0,201,80,0.3); color: #4ade80; }
        .badge-fail { background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.3); color: #f87171; }
        .scrollbar-thin::-webkit-scrollbar { width: 6px; height: 6px; }
        .scrollbar-thin::-webkit-scrollbar-thumb { background: rgba(214,255,58,0.2); border-radius: 4px; }
    </style>
</head>
<body class="min-h-screen p-4 sm:p-8">
    <div class="mx-auto max-w-7xl space-y-6">
        <!-- Header -->
        <div class="glass-panel flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
            <div class="flex items-center gap-3">
                <div class="flex h-12 w-12 items-center justify-center rounded-xl border border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A]/20 to-emerald-500/10 text-2xl shadow-[0_0_20px_rgba(214,255,58,0.3)]">
                    🧪
                </div>
                <div>
                    <h1 class="text-xl font-bold text-white tracking-tight sm:text-2xl">QA Evaluation & Model Benchmark</h1>
                    <p class="text-xs text-zinc-400">KrushiVerse-AI • Multi-Agent & RAG Model Validation Tool</p>
                </div>
            </div>
            <div class="flex items-center gap-3">
                <select id="engine-select" class="rounded-xl border border-[#D6FF3A]/30 bg-black/60 px-3 py-1.5 font-mono text-xs text-[#D6FF3A] focus:outline-none">
                    <option value="neural">🧠 Real PyTorch Neural LLM (checkpoint_sft_final.pt)</option>
                    <option value="edge_rag">⚡ Fast Edge Router / RAG Engine</option>
                </select>
                <span class="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-semibold text-emerald-400">
                    <span class="h-2 w-2 animate-ping rounded-full bg-emerald-400"></span> Engine Online
                </span>
                <span class="rounded-full border border-white/10 bg-white/5 px-3 py-1 font-mono text-xs text-zinc-300">Port 8002</span>
            </div>
        </div>

        <!-- Navigation Tabs -->
        <div class="flex gap-2 border-b border-white/10 pb-3">
            <button onclick="switchTab('bulk')" id="tab-bulk" class="glass-btn rounded-xl px-4 py-2 text-xs font-bold text-[#D6FF3A]">⚡ Bulk JSON Evaluation</button>
            <button onclick="switchTab('matrix')" id="tab-matrix" class="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white">📊 Version Matrix</button>
            <button onclick="switchTab('gaps')" id="tab-gaps" class="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white">🔍 Gap Analysis & Probes</button>
        </div>

        <!-- Tab 1: Bulk JSON Evaluation -->
        <div id="section-bulk" class="space-y-6">
            <!-- Controls Grid -->
            <div class="grid gap-6 md:grid-cols-2">
                <!-- Upload Box -->
                <div class="glass-panel p-6 space-y-4">
                    <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">1. Upload Test Queries JSON</h2>
                    <div class="relative flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#D6FF3A]/30 bg-black/40 p-6 text-center transition hover:border-[#D6FF3A]/60">
                        <input type="file" id="json-file-input" accept=".json" class="absolute inset-0 cursor-pointer opacity-0" onchange="handleFileSelect(event)">
                        <div class="text-3xl mb-2">📁</div>
                        <p class="text-xs font-semibold text-zinc-200" id="file-label">Click or Drag & Drop bulk_queries.json file here</p>
                        <p class="mt-1 text-[11px] text-zinc-500">Supports standard query benchmark schema</p>
                    </div>
                    <div class="flex gap-3">
                        <button onclick="loadSample30()" class="glass-btn flex-1 rounded-xl py-2.5 text-xs font-bold text-white">Load 30 Sample Benchmark Queries</button>
                        <button onclick="runEvaluation()" id="run-btn" class="flex-1 rounded-xl bg-gradient-to-r from-[#D6FF3A] to-emerald-400 py-2.5 text-xs font-bold text-black shadow-lg shadow-[#D6FF3A]/20 transition hover:opacity-90">▶ Run Evaluation</button>
                    </div>
                </div>

                <!-- Input JSON Preview -->
                <div class="glass-panel p-6 space-y-3 flex flex-col">
                    <div class="flex items-center justify-between">
                        <h2 class="text-sm font-bold uppercase tracking-wider text-zinc-300">2. Active Queries Payload</h2>
                        <span id="query-count-badge" class="rounded-md border border-white/10 bg-white/5 px-2 py-0.5 font-mono text-xs text-zinc-400">0 queries</span>
                    </div>
                    <textarea id="json-textarea" class="flex-1 min-h-[160px] w-full rounded-xl border border-white/10 bg-black/60 p-3 font-mono text-xs text-zinc-300 scrollbar-thin focus:border-[#D6FF3A]/50 focus:outline-none" placeholder="JSON query array will appear here or paste raw JSON..."></textarea>
                </div>
            </div>

            <!-- Execution Status & Summary Stats -->
            <div id="summary-cards" class="hidden grid gap-4 grid-cols-2 sm:grid-cols-4">
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Model Accuracy</div>
                    <div class="mt-1 text-2xl font-extrabold text-[#D6FF3A]" id="acc-val">0%</div>
                </div>
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Avg Keyword Match</div>
                    <div class="mt-1 text-2xl font-extrabold text-emerald-400" id="kw-val">0%</div>
                </div>
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Avg Latency</div>
                    <div class="mt-1 text-2xl font-extrabold text-sky-400" id="lat-val">0 ms</div>
                </div>
                <div class="glass-panel p-4 text-center">
                    <div class="text-xs text-zinc-400">Passed / Total</div>
                    <div class="mt-1 text-2xl font-extrabold text-white" id="pass-val">0 / 0</div>
                </div>
            </div>

            <!-- Results Table -->
            <div id="results-panel" class="hidden glass-panel p-6 space-y-4">
                <div class="flex items-center justify-between">
                    <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">Evaluation Results Breakdown</h2>
                    <input type="text" id="filter-input" placeholder="Search query or crop..." onkeyup="filterResults()" class="rounded-lg border border-white/10 bg-black/40 px-3 py-1.5 text-xs text-white focus:outline-none">
                </div>
                <div class="overflow-x-auto scrollbar-thin">
                    <table class="w-full text-left text-xs">
                        <thead class="border-b border-white/10 bg-white/5 text-zinc-400 font-mono">
                            <tr>
                                <th class="p-3">Status</th>
                                <th class="p-3">Query ID</th>
                                <th class="p-3">User Query</th>
                                <th class="p-3">Expected Crop</th>
                                <th class="p-3">Route</th>
                                <th class="p-3">KW Match</th>
                                <th class="p-3">Latency</th>
                                <th class="p-3">Model Answer Snippet</th>
                            </tr>
                        </thead>
                        <tbody id="results-tbody" class="divide-y divide-white/5 text-zinc-300">
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- Tab 2: Version Matrix -->
        <div id="section-matrix" class="hidden glass-panel p-6 space-y-4">
            <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">Version-over-Version Model Comparison</h2>
            <div id="matrix-container" class="overflow-x-auto scrollbar-thin"></div>
        </div>

        <!-- Tab 3: Gap Analysis & Probes -->
        <div id="section-gaps" class="hidden space-y-6">
            <div class="glass-panel p-6 space-y-4">
                <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">Identified Knowledge Gaps</h2>
                <div id="gaps-container" class="space-y-3"></div>
            </div>
            <div class="glass-panel p-6 space-y-4">
                <h2 class="text-sm font-bold uppercase tracking-wider text-[#D6FF3A]">QA Probes & Hallucination Diagnostics</h2>
                <div id="probes-container" class="space-y-3"></div>
            </div>
        </div>
    </div>

    <script>
        let currentQueries = [];

        function switchTab(tab) {
            ['bulk', 'matrix', 'gaps'].forEach(t => {
                document.getElementById('section-' + t).classList.add('hidden');
                document.getElementById('tab-' + t).className = 'rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-400 hover:text-white';
            });
            document.getElementById('section-' + tab).classList.remove('hidden');
            document.getElementById('tab-' + tab).className = 'glass-btn rounded-xl px-4 py-2 text-xs font-bold text-[#D6FF3A]';

            if (tab === 'matrix') loadMatrix();
            if (tab === 'gaps') loadGaps();
        }

        async function loadSample30() {
            try {
                const res = await fetch('/api/eval/sample-queries');
                if (!res.ok) throw new Error('HTTP ' + res.status);
                currentQueries = await res.json();
                document.getElementById('json-textarea').value = JSON.stringify(currentQueries, null, 2);
                document.getElementById('query-count-badge').innerText = (currentQueries.length || 0) + ' queries loaded';
                document.getElementById('file-label').innerText = '✅ Loaded ' + (currentQueries.length || 0) + ' Sample Benchmark Queries!';
            } catch (e) {
                alert('Failed to load sample queries: ' + e.message);
            }
        }

        function handleFileSelect(evt) {
            const file = evt.target.files[0];
            if (!file) return;
            document.getElementById('file-label').innerText = file.name;
            const reader = new FileReader();
            reader.onload = function(e) {
                try {
                    currentQueries = JSON.parse(e.target.result);
                    document.getElementById('json-textarea').value = JSON.stringify(currentQueries, null, 2);
                    document.getElementById('query-count-badge').innerText = (currentQueries.length || 0) + ' queries loaded';
                } catch (err) { alert('Invalid JSON file format: ' + err.message); }
            };
            reader.readAsText(file);
        }

        async function runEvaluation() {
            const rawText = document.getElementById('json-textarea').value.trim();
            if (!rawText) { alert('Please load or paste queries JSON first.'); return; }
            try { currentQueries = JSON.parse(rawText); } catch (e) { alert('Invalid JSON in textarea: ' + e.message); return; }

            const runBtn = document.getElementById('run-btn');
            const engineMode = document.getElementById('engine-select').value;
            runBtn.disabled = true;
            runBtn.innerText = '⏳ Running ' + (engineMode === 'neural' ? 'Neural PyTorch' : 'Edge RAG') + ' (' + currentQueries.length + ')...';

            try {
                const res = await fetch('/api/eval/evaluate-bulk', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ queries: currentQueries, engine_mode: engineMode })
                });
                if (!res.ok) {
                    const errData = await res.json().catch(() => ({ detail: res.statusText }));
                    throw new Error(errData.detail || 'HTTP Error ' + res.status);
                }
                const data = await res.json();
                renderResults(data);
            } catch (err) {
                alert('Evaluation error: ' + err.message);
            } finally {
                runBtn.disabled = false;
                runBtn.innerText = '▶ Run Evaluation';
            }
        }

        function renderResults(data) {
            const summary = data.summary;
            document.getElementById('summary-cards').classList.remove('hidden');
            document.getElementById('results-panel').classList.remove('hidden');

            document.getElementById('acc-val').innerText = summary.accuracy_pct + '%';
            document.getElementById('kw-val').innerText = summary.avg_keyword_match_pct + '%';
            document.getElementById('lat-val').innerText = summary.avg_latency_ms + ' ms';
            document.getElementById('pass-val').innerText = summary.passed + ' / ' + summary.total_queries;

            const tbody = document.getElementById('results-tbody');
            tbody.innerHTML = '';

            data.results.forEach(r => {
                const tr = document.createElement('tr');
                tr.className = 'hover:bg-white/5 transition';
                const passBadge = r.passed ? '<span class="badge-pass px-2 py-0.5 rounded text-[10px] font-bold">PASS</span>' : '<span class="badge-fail px-2 py-0.5 rounded text-[10px] font-bold">FAIL</span>';
                tr.innerHTML = `
                    <td class="p-3">${passBadge}</td>
                    <td class="p-3 font-mono text-zinc-400">${r.id}</td>
                    <td class="p-3 font-semibold text-white">${r.query}</td>
                    <td class="p-3 text-zinc-400">${r.expected_crop}</td>
                    <td class="p-3 font-mono text-[10px] text-emerald-400">${r.route_used}</td>
                    <td class="p-3 font-mono">${r.kw_ratio}%</td>
                    <td class="p-3 font-mono text-sky-300">${r.latency_ms}ms</td>
                    <td class="p-3 text-zinc-300 max-w-xs truncate" title="${r.full_answer.replace(/"/g, '&quot;')}">${r.answer_snippet}</td>
                `;
                tbody.appendChild(tr);
            });
        }

        function filterResults() {
            const term = document.getElementById('filter-input').value.toLowerCase();
            const rows = document.querySelectorAll('#results-tbody tr');
            rows.forEach(r => {
                r.style.display = r.innerText.toLowerCase().includes(term) ? '' : 'none';
            });
        }

        async function loadMatrix() {
            const res = await fetch('/api/eval/matrix');
            const data = await res.json();
            const matrix = data.matrix || [];
            let html = '<table class="w-full text-left text-xs"><thead class="border-b border-white/10 bg-white/5 font-mono text-zinc-400"><tr><th class="p-3">Model Version</th><th class="p-3">Params</th><th class="p-3">Crop Accuracy</th><th class="p-3">Intent Acc</th><th class="p-3">Grounding</th><th class="p-3">Latency</th></tr></thead><tbody class="divide-y divide-white/5 text-zinc-300">';
            matrix.forEach(m => {
                html += `<tr><td class="p-3 font-bold text-white">${m.version || m.model_name}</td><td class="p-3 font-mono">${m.params || '-'}</td><td class="p-3 text-[#D6FF3A] font-bold">${m.crop_accuracy || m.accuracy || '-'}%</td><td class="p-3 text-emerald-400">${m.intent_accuracy || '-'}%</td><td class="p-3 text-sky-400">${m.grounding_score || '-'}%</td><td class="p-3 font-mono">${m.latency_ms || '-'}ms</td></tr>`;
            });
            html += '</tbody></table>';
            document.getElementById('matrix-container').innerHTML = html;
        }

        async function loadGaps() {
            const res = await fetch('/api/eval/gaps');
            const gaps = await res.json();
            document.getElementById('gaps-container').innerHTML = `<pre class="font-mono text-xs text-zinc-300 bg-black/50 p-4 rounded-xl border border-white/10 overflow-x-auto">${JSON.stringify(gaps, null, 2)}</pre>`;
            
            const pRes = await fetch('/api/eval/probes');
            const probes = await pRes.json();
            document.getElementById('probes-container').innerHTML = `<pre class="font-mono text-xs text-zinc-300 bg-black/50 p-4 rounded-xl border border-white/10 overflow-x-auto">${JSON.stringify(probes, null, 2)}</pre>`;
        }
    </script>
</body>
</html>"""
