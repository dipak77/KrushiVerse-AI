"""Feedback stats / optional seed for continuous loop (MWF Phase 3)."""

from __future__ import annotations

from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class FeedbackWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.learning.feedback import append_feedback, feedback_stats

        seed = bool(self.task_args.get("seed_demo", False))
        if dry_run:
            stats = feedback_stats()
            return True, [], {"dry_run": True, "stats": stats}, f"Dry-run feedback stats total={stats.get('total')}"

        if seed:
            append_feedback(
                query="कापूस बोंडअळीवर सेंद्रिय उपाय काय?",
                answer="निंबोळी अर्क 5% फवारणी",
                rating=2,
                correction=(
                    "🎯 बोंडअळी नियंत्रण: 5% निंबोळी अर्क (50 मिली/10 लिटर) + "
                    "कामगंध सापळे 5/एकर; आवश्यक असल्यास शिफारसीत कीटकनाशक तज्ञ सल्ल्याने."
                ),
                language="mr",
                source="seed_demo",
                model_version="production",
            )

        stats = feedback_stats()
        return True, [stats.get("path") or ""], stats, f"Feedback stats total={stats.get('total')} unused={stats.get('unused')}"


if __name__ == "__main__":
    raise SystemExit(module_main(FeedbackWorker))
