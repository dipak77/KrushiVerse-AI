"""Generic chunked SFT: N-step chunks, cool-down, RAM/GPU monitor.

Usage:
  python factory/scripts/sft_chunked_generic.py \\
    --data data/lake/gold/phase_c/sft_instruct_3k_gap_super.jsonl \\
    --chunk-steps 1500 --chunks 2 --sleep-sec 120 --batch 2 --lr 5e-5
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from factory.state import atomic_write_json, utc_now

LOG = REPO / "factory" / "logs" / "sft_chunked_generic.log"
STATE = REPO / "factory" / "state" / "sft_chunked_generic.json"


def mem_snapshot() -> dict:
    info: dict = {"ts": utc_now()}
    try:
        import psutil

        vm = psutil.virtual_memory()
        info["ram_used_gb"] = round(vm.used / 1e9, 2)
        info["ram_pct"] = vm.percent
    except Exception as e:
        info["ram_err"] = str(e)
    try:
        import torch

        if torch.cuda.is_available():
            info["cuda"] = torch.cuda.get_device_name(0)
            try:
                out = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=memory.used,memory.total,temperature.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=10,
                ).strip()
                parts = [p.strip() for p in out.split(",")]
                if len(parts) >= 3:
                    info["vram_used_mb"] = float(parts[0])
                    info["vram_total_mb"] = float(parts[1])
                    info["gpu_temp_c"] = float(parts[2])
            except Exception:
                info["vram_alloc_mb"] = round(torch.cuda.memory_allocated() / 1e6, 1)
        else:
            info["cuda"] = None
    except Exception as e:
        info["cuda_err"] = str(e)
    return info


def run_chunk(data: Path, steps: int, batch: int, lr: float) -> int:
    cmd = [
        sys.executable,
        "-m",
        "factory.sft_18M_pro",
        "--data",
        str(data),
        "--steps",
        str(steps),
        "--batch",
        str(batch),
        "--lr",
        str(lr),
    ]
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n===== {utc_now()} steps={steps} data={data} =====\n")
        log.flush()
        return subprocess.call(cmd, cwd=str(REPO), stdout=log, stderr=subprocess.STDOUT)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--chunk-steps", type=int, default=1500)
    ap.add_argument("--chunks", type=int, default=2, help="Number of chunks to run")
    ap.add_argument("--sleep-sec", type=int, default=120)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--lr", type=float, default=5e-5)
    args = ap.parse_args()

    data = args.data if args.data.is_absolute() else REPO / args.data
    if not data.exists():
        print(f"Missing data: {data}")
        return 2

    state = {
        "started_at": utc_now(),
        "data": str(data),
        "chunk_steps": args.chunk_steps,
        "chunks_planned": args.chunks,
        "sleep_sec": args.sleep_sec,
        "chunks": [],
    }
    print(f"[chunked] data={data} chunks={args.chunks}x{args.chunk_steps} sleep={args.sleep_sec}s")

    for i in range(1, args.chunks + 1):
        pre = mem_snapshot()
        print(f"\n[chunked] CHUNK {i}/{args.chunks} +{args.chunk_steps} | mem={pre}")
        rc = run_chunk(data, args.chunk_steps, args.batch, args.lr)
        post = mem_snapshot()
        rec = {
            "chunk": i,
            "steps": args.chunk_steps,
            "rc": rc,
            "mem_before": pre,
            "mem_after": post,
            "ts": utc_now(),
        }
        state["chunks"].append(rec)
        state["updated_at"] = utc_now()
        atomic_write_json(STATE, state)
        print(f"[chunked] chunk {i} rc={rc} mem={post}")
        if rc != 0:
            print("[chunked] ABORT")
            return rc
        if i < args.chunks:
            print(f"[chunked] cooling {args.sleep_sec}s …")
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            time.sleep(args.sleep_sec)
            cool = mem_snapshot()
            print(f"[chunked] after cool mem={cool}")
            state["chunks"][-1]["mem_after_cool"] = cool
            atomic_write_json(STATE, state)

    state["status"] = "COMPLETED"
    state["finished_at"] = utc_now()
    state["final_mem"] = mem_snapshot()
    atomic_write_json(STATE, state)
    atomic_write_json(REPO / "factory" / "state" / "sft_chunked_3k_summary.json", state)
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
