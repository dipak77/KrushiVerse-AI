"""QA Expert Agent Tester.

Runs a comprehensive test of 30 queries (10 Basic, 10 Mid, 10 High Complexity)
to evaluate the KrushiVerse Super Premium pipeline and Parallel Search Agent.
Generates a detailed evaluation report.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from products.farmer.agents.parallel_search_agent import ParallelSearchAgent

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("QAExpert")

QUERIES = {
    "Basic": [
        "What is the best temperature for growing wheat?",
        "How much water does a tomato plant need daily?",
        "What is NPK fertilizer?",
        "When is the best time to harvest soybeans?",
        "What is the common pest for cotton?",
        "How to prepare soil for planting onions?",
        "What are the symptoms of nitrogen deficiency in plants?",
        "Can I grow potatoes in summer?",
        "What is a cover crop?",
        "How long does it take for corn to mature?"
    ],
    "Mid": [
        "What is the exact dose of urea per acre for sugarcane in Maharashtra?",
        "How do I identify and treat early blight in tomatoes organically?",
        "Compare the yield of drip irrigation vs flood irrigation for cotton.",
        "What is the current market price trend for onions in Pune?",
        "Explain the lifecycle of the fall armyworm and how to disrupt it.",
        "What are the best companion plants for pest control in a cabbage field?",
        "Calculate the amount of DAP needed for a 5-hectare wheat farm.",
        "How does soil pH affect nutrient absorption in grapevines?",
        "What are the latest government subsidies for solar water pumps?",
        "How to manage whitefly infestation during the flowering stage of soybeans?"
    ],
    "High": [
        "I have a 10-acre farm with heavy clay soil, slightly alkaline (pH 7.8), and a history of root rot. What is the optimal crop rotation strategy to restore soil health while maintaining profitability?",
        "Analyze the cost-benefit ratio of switching from traditional chemical farming to precision agriculture using drone spraying for a medium-sized pomegranate orchard.",
        "My cotton leaves are curling upwards, turning red at the edges, and dropping prematurely during the boll formation stage. I applied Imidacloprid two weeks ago. What is the diagnosis and immediate corrective action?",
        "Explain the biochemical process by which Trichoderma viride acts as a biocontrol agent against soil-borne pathogens like Fusarium wilt.",
        "Given the current El Niño predictions for the upcoming Kharif season, what drought-resistant millet varieties should farmers in the Marathwada region prioritize, and what should be their contingency irrigation plan?",
        "How do you implement a completely closed-loop aquaponics system integrated with a greenhouse for year-round vegetable production, detailing the nitrogen cycle balancing?",
        "What are the specific molecular mechanisms of herbicide resistance in Amaranthus palmeri, and what integrated weed management practices prevent its spread?",
        "Design a 5-year transition plan for a conventional grape farm to achieve organic certification, including soil amendment schedules and compliance with NPOP standards.",
        "Evaluate the impact of high-density planting (HDP) on the microclimate, disease incidence, and total yield of mango orchards compared to traditional spacing.",
        "Synthesize a customized fertigation schedule (in ppm) for hydroponic strawberries for the vegetative, flowering, and fruiting stages, adjusting for a base water EC of 0.5."
    ]
}

def evaluate_response(query: str, complexity: str, result: dict) -> dict:
    """QA Expert logic to score the response."""
    score = 0
    feedback = []
    
    # Check if grounding was successful
    if result.get("status") == "success":
        score += 40
        feedback.append("Successfully retrieved live grounding context.")
    else:
        feedback.append("Failed to retrieve live web context.")
        
    # Check for <think> reasoning block structure
    prompt = result.get("structured_prompt_prefix", "")
    if "<think>" in prompt:
        score += 30
        feedback.append("Properly utilized <think> reasoning structure.")
    else:
        feedback.append("Missing <think> reasoning block.")
        
    # Complexity bonus
    if complexity == "Basic":
        score += 30 # Basics are easy to satisfy
    elif complexity == "Mid":
        score += 25 if result.get("results_count", 0) >= 2 else 10
    elif complexity == "High":
        score += 20 if result.get("results_count", 0) >= 3 else 5
        
    if score >= 90:
        grade = "PASS - Excellent"
    elif score >= 70:
        grade = "PASS - Acceptable"
    else:
        grade = "FAIL"
        
    return {
        "query": query,
        "complexity": complexity,
        "score": score,
        "grade": grade,
        "feedback": " | ".join(feedback)
    }

def run_tests():
    agent = ParallelSearchAgent()
    report = {
        "summary": {"Basic": {"PASS": 0, "FAIL": 0}, "Mid": {"PASS": 0, "FAIL": 0}, "High": {"PASS": 0, "FAIL": 0}},
        "details": []
    }
    
    total = sum(len(q) for q in QUERIES.values())
    logger.info(f"Starting QA Expert Evaluation for {total} queries...")
    
    for complexity, queries in QUERIES.items():
        logger.info(f"Testing {complexity} complexity tier...")
        for query in queries:
            result = agent.execute_search_grounding(query)
            evaluation = evaluate_response(query, complexity, result)
            
            report["details"].append(evaluation)
            if "PASS" in evaluation["grade"]:
                report["summary"][complexity]["PASS"] += 1
            else:
                report["summary"][complexity]["FAIL"] += 1
                
    report_path = REPO_ROOT / "factory" / "logs" / "qa_expert_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info(f"Evaluation complete. Report saved to {report_path}")
    
    # Print high level summary
    for c, stats in report["summary"].items():
         logger.info(f"{c}: {stats['PASS']} PASS, {stats['FAIL']} FAIL")

if __name__ == "__main__":
    run_tests()
