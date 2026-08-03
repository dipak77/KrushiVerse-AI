"""Oversample simple-math gold, short SFT, optional quick eval."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MATH = REPO / "data" / "lake" / "gold" / "phase_c" / "simple_math_gold.jsonl"
SUPER = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_c_super.jsonl"
OUT = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_math_boost.jsonl"


def build_mix() -> int:
    math_rows = []
    for line in MATH.open(encoding="utf-8"):
        if line.strip():
            math_rows.append(json.loads(line))

    boost = []
    for r in math_rows:
        heavy = "10" in r["instruction"] and "2" in r["instruction"]
        n = 30 if heavy else 14
        for i in range(n):
            x = dict(r)
            x["id"] = f"{r['id']}_o{i}"
            q = r["instruction"]
            if i % 4 == 1:
                q = f"कृपया फक्त आकडा सांगा: {r['instruction']}"
            elif i % 4 == 2:
                q = f"Think then answer number only: {r['instruction']}"
            elif i % 4 == 3:
                q = f"{r['instruction']} -- simple arithmetic"
            x["instruction"] = q
            x["question"] = q
            x["prompt"] = q
            x["formatted_response"] = (
                f"<think>\n{r.get('think', '')}\n</think>\n\n<answer>\n{r['answer']}\n</answer>"
            )
            boost.append(x)

    with OUT.open("w", encoding="utf-8") as f:
        for r in boost:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        if SUPER.exists():
            with SUPER.open(encoding="utf-8") as inp:
                for line in inp:
                    if line.strip():
                        f.write(line if line.endswith("\n") else line + "\n")
    return len(boost)


def main() -> int:
    n = build_mix()
    print(f"math_boost_rows={n} train={OUT}")
    steps = 1000
    batch = 2
    lr = 4e-5
    cmd = [
        sys.executable,
        "-m",
        "factory.sft_18M_pro",
        "--data",
        str(OUT),
        "--steps",
        str(steps),
        "--batch",
        str(batch),
        "--lr",
        str(lr),
    ]
    print("Running:", " ".join(cmd))
    rc = subprocess.call(cmd, cwd=str(REPO))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
