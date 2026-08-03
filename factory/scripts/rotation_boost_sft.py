"""Rotation micro-boost + one 1500-step SFT chunk + cool-down + c04/diff30 check."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROT = REPO / "data" / "lake" / "gold" / "phase_c" / "rotation_gold.jsonl"
BASE = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_3k_gap_super.jsonl"
OUT = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_rotation_boost.jsonl"
LOG = REPO / "factory" / "logs" / "sft_rotation_boost.log"


def build_mix(oversample: int = 40) -> int:
    rows = []
    for line in ROT.open(encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        for i in range(oversample):
            x = dict(r)
            x["id"] = f"{r['id']}_o{i}"
            q = r["instruction"]
            if i % 5 == 1:
                q = "कृपया 3 मुद्दे: " + r["instruction"]
            elif i % 5 == 2:
                q = "Think step-by-step: " + r["instruction"]
            elif i % 5 == 3:
                q = r["instruction"] + " -- ferpalat only"
            elif i % 5 == 4:
                q = "c04 rotation drill: " + r["instruction"]
            x["instruction"] = q
            x["question"] = q
            x["prompt"] = q
            x["formatted_response"] = (
                f"<think>\n{r.get('think', '')}\n</think>\n\n<answer>\n{r['answer']}\n</answer>"
            )
            rows.append(x)
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        if BASE.exists():
            with BASE.open(encoding="utf-8") as inp:
                for line in inp:
                    if line.strip():
                        f.write(line if line.endswith("\n") else line + "\n")
    return len(rows)


def mem() -> str:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=10,
        ).strip()
        return out
    except Exception as e:
        return str(e)


def main() -> int:
    n = build_mix(40)
    print(f"rotation_boost_rows={n} train={OUT}")
    print(f"pre mem: {mem()}")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "factory.sft_18M_pro",
        "--data",
        str(OUT),
        "--steps",
        "1500",
        "--batch",
        "2",
        "--lr",
        "4e-5",
    ]
    print("Running", " ".join(cmd))
    with LOG.open("w", encoding="utf-8") as log:
        rc = subprocess.call(cmd, cwd=str(REPO), stdout=log, stderr=subprocess.STDOUT)
    print(f"sft rc={rc} post mem: {mem()}")
    if rc != 0:
        return rc

    print("cooling 120s …")
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    time.sleep(120)
    print(f"after cool: {mem()}")

    # eval c04 + full diff30
    eval_cmd = [
        sys.executable,
        "-m",
        "apps.qa_eval_app.app",
        "--suite",
        "diff30",
        "--engine",
        "raw_neural",
        "--max-tokens",
        "160",
    ]
    print("Evaluating diff30 …")
    rc2 = subprocess.call(eval_cmd, cwd=str(REPO))
    return rc2


if __name__ == "__main__":
    raise SystemExit(main())
