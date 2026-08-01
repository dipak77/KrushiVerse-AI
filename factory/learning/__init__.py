"""Continuous learning loop (MWF Phase 3): feedback → delta → SFT/LoRA → compare → promote."""

from factory.learning.feedback import append_feedback, list_feedback, feedback_stats
from factory.learning.delta import build_sft_delta
from factory.learning.compare import compare_to_production

__all__ = [
    "append_feedback",
    "list_feedback",
    "feedback_stats",
    "build_sft_delta",
    "compare_to_production",
]
