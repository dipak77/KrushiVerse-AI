"""Poll PROGRESS every 5 min; print only on change or finish. Low token noise."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROG = ROOT / "factory" / "checkpoints" / "v3_18M_pro" / "PROGRESS.json"
SUM = ROOT / "factory" / "checkpoints" / "v3_18M_pro" / "pretrain_summary.json"
PLAN = ROOT / "factory" / "state" / "chunk_pretrain_plan.json"
INTERVAL = 300  # 5 minutes


def main() -> int:
    last = None
    while True:
        line = None
        try:
            if PROG.exists():
                p = json.loads(PROG.read_text(encoding="utf-8"))
                line = (
                    f"step={p.get('step')}/{p.get('steps')} "
                    f"loss={p.get('train_loss')} eta={p.get('eta_human')}"
                )
                if int(p.get("step") or 0) >= int(p.get("steps") or 10**9):
                    print(line, flush=True)
                    print("CHUNK_TARGET_REACHED", flush=True)
                    # still wait for summary
            if SUM.exists():
                s = json.loads(SUM.read_text(encoding="utf-8"))
                st = str(s.get("status") or "")
                ended = int(s.get("ended_step") or 0)
                # Finish when summary is COMPLETE/EARLY and ended >= target in PROGRESS
                target = 0
                if PROG.exists():
                    try:
                        target = int(json.loads(PROG.read_text(encoding="utf-8")).get("steps") or 0)
                    except Exception:
                        target = 0
                if any(k in st for k in ("COMPLETE", "EARLY")) and target and ended >= target - 5:
                    print(
                        f"SUMMARY status={st} ended={ended} loss={s.get('final_loss')} best_val={s.get('best_val_loss')}",
                        flush=True,
                    )
                    print("CHUNK_DONE", flush=True)
                    return 0
            if PLAN.exists():
                plan = json.loads(PLAN.read_text(encoding="utf-8"))
                statuses = {c["id"]: c["status"] for c in plan.get("chunks", [])}
                # all chunks completed
                if all(statuses.get(k) == "completed" for k in ("chunk1", "chunk2", "chunk3")):
                    print("PLAN all_chunks_completed", flush=True)
                    print("CHUNK_DONE", flush=True)
                    return 0

        except Exception as exc:  # noqa: BLE001
            line = f"watch_err={exc}"
        if line and line != last:
            print(line, flush=True)
            last = line
        time.sleep(INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
