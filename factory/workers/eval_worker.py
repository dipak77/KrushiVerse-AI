"""Eval Expert: benchmark model performance, accuracy, grounding, and SFT health."""

from __future__ import annotations

from typing import Any

from factory.state import atomic_write_json, utc_now
from factory.workers.base_worker import MiniAdapterWorker, module_main


class EvalWorker(MiniAdapterWorker):
    mini_worker_id = "W-EVAL"
    needs_gpu = True

    def _is_18m_pro(self) -> bool:
        engine = str(self.task_args.get("engine") or "").lower()
        cfg = str(self.task_args.get("config_path") or "").lower()
        return engine == "18m_pro" or "18m_pro" in cfg or "eval_v3" in self.task_id

    def execute(self, *, dry_run: bool = False) -> tuple[bool, list[str], dict[str, Any], str]:
        if not self._is_18m_pro():
            return super().execute(dry_run=dry_run)

        if dry_run:
            return True, [], {"dry_run": True, "engine": "18m_pro"}, "Eval v3 18M Pro dry run ok"

        self.heartbeat(message="Running 18M Pro bulk30 neural eval + held-out gap12 eval...")
        from factory.eval_bulk30_neural import run_bulk30
        from factory.eval_gold_sft import run_eval as run_gap_eval

        limit = self.task_args.get("limit")
        max_tokens = int(self.task_args.get("max_tokens") or 200)
        temperature = float(self.task_args.get("temperature") or 0.3)

        bulk_rep = run_bulk30(
            limit=int(limit) if limit is not None else None,
            max_tokens=max_tokens,
            temperature=temperature,
            force_neural=True,
        )
        gap_rep = run_gap_eval(max_tokens=min(160, max_tokens), temperature=temperature)

        require_content = bool(self.task_args.get("require_content_pass", False))
        infra_ok = bool(bulk_rep.get("infra_pass", False))
        content_ok = bool(bulk_rep.get("content_pass", False))
        ok = content_ok if require_content else infra_ok

        report = {
            "timestamp": utc_now(),
            "engine": "18m_pro",
            "infra_pass": infra_ok,
            "content_pass": content_ok,
            "bulk30_metrics": bulk_rep.get("metrics") or {},
            "gap12_metrics": {k: v for k, v in gap_rep.items() if k != "rows"},
        }
        report_path = self.factory_dir / "EVAL_V3_REPORT.json"
        atomic_write_json(report_path, report)

        bm = report["bulk30_metrics"]
        msg = (
            f"Eval v3 18M Pro: infra_pass={infra_ok} content_pass={content_ok} "
            f"kw={bm.get('avg_keyword_score')} pass_rate={bm.get('pass_rate_pct')}%"
        )
        return ok, [str(report_path)], report, msg


if __name__ == "__main__":
    raise SystemExit(module_main(EvalWorker))
