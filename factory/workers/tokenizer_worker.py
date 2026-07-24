"""Tokenizer adapter — prod-ready with 8k vocab + new config support."""
from factory.workers.base_worker import MiniAdapterWorker, module_main

class TokenizerWorker(MiniAdapterWorker):
    mini_worker_id = "W-TOKEN"
    # Ensure config_path passed through for vocab_size 8192
    def execute(self, *, dry_run: bool):
        # Force vocab 8192 for prod
        self.task_args.setdefault("vocab_size", 8192)
        # Prefer v3 18M pro config when present
        if "config_path" not in self.task_args:
            for cand in (
                "configs/config_v3_18M_pro.json",
                "configs/config_v2_12M_fixed.json",
            ):
                from pathlib import Path
                if Path(cand).exists():
                    self.task_args["config_path"] = cand
                    break
        return super().execute(dry_run=dry_run)

if __name__ == "__main__":
    raise SystemExit(module_main(TokenizerWorker))
