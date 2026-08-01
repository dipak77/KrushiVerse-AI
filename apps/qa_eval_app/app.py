"""APP 2: QA Evaluation & Gap Analysis Application.

Provides API endpoints for QA engineers to review:
- Real model evaluation results from mini/eval/EVAL_LATEST.json
- Gap analysis and improvement areas from factory/gap_evaluator
- QA probe and hallucination detection results
- Version-over-version benchmark comparison from real checkpoint metadata
"""

from __future__ import annotations

from fastapi import FastAPI

from apps.qa_eval_app.gold_evaluator import gold_evaluator
from apps.qa_eval_app.gap_analyzer import gap_analyzer
from apps.qa_eval_app.qa_expert_tester import qa_expert_tester
from apps.qa_eval_app.benchmark_matrix import benchmark_matrix

app = FastAPI(
    title="KrushiVerse-AI | App 2: QA Evaluation & Gap Analysis",
    description="Internal QA dashboard for model quality evaluation, gap analysis, and version benchmarking.",
    version="10.2.0",
)


@app.get("/")
def read_root():
    return {
        "app": "App 2: QA Evaluation & Gap Analysis",
        "status": "online",
    }


@app.get("/api/eval/summary")
def get_evaluation_summary():
    """Full evaluation summary: gold eval + gaps + probes + version matrix."""
    return {
        "evaluation": gold_evaluator.get_latest_eval(),
        "gap_analysis": gap_analyzer.analyze_gaps(),
        "probing_results": qa_expert_tester.get_probing_results(),
        "version_matrix": benchmark_matrix.get_version_matrix(),
    }


@app.get("/api/eval/latest")
def get_latest_eval():
    """Latest gold evaluation metrics."""
    return gold_evaluator.get_latest_eval()


@app.get("/api/eval/sft")
def get_sft_latest():
    """Latest SFT training metadata."""
    return gold_evaluator.get_sft_latest()


@app.get("/api/eval/gaps")
def get_gap_details():
    """Gap analysis and improvement areas."""
    return gap_analyzer.analyze_gaps()


@app.get("/api/eval/probes")
def get_probe_results():
    """QA probe and hallucination detection results."""
    return qa_expert_tester.get_probing_results()


@app.get("/api/eval/probes/questions")
def get_probe_questions():
    """Probe question set for inspection."""
    return {"probes": qa_expert_tester.get_hallucination_probes()}


@app.get("/api/eval/matrix")
def get_benchmark_matrix():
    """Version-over-version benchmark comparison."""
    return {"matrix": benchmark_matrix.get_version_matrix()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
