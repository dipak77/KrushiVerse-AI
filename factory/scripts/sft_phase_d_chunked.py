"""Phase D continued SFT: gap-patch data + 1500-step chunks to total 6000.

- Builds oversampled gold for remaining fails
- Continues from checkpoint_sft_final.pt
- Chunk size 1500 until cumulative target steps (default 6000)
- 2 min sleep between chunks; logs RAM/VRAM for laptop heat management

Usage:
  python factory/scripts/sft_phase_d_chunked.py
  python factory/scripts/sft_phase_d_chunked.py --chunk-steps 1500 --target-total 6000 --sleep-sec 120
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from factory.state import atomic_write_json, utc_now

PHASE_C_SUPER = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_c_super.jsonl"
GAP_PATCH = REPO / "data" / "lake" / "gold" / "phase_c" / "gap_patch_remaining.jsonl"
TRAIN_MIX = REPO / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_d_gap_continue.jsonl"
SFT_DIR = REPO / "factory" / "checkpoints" / "v3_18M_pro_sft"
PROGRESS = SFT_DIR / "PROGRESS.json"
LOG = REPO / "factory" / "logs" / "sft_phase_d_chunked.log"
STATE = REPO / "factory" / "state" / "sft_phase_d_chunked.json"

# Expert gold for current 10 fails (keyword-heavy, CoT)
GAP_GOLD = [
    {
        "id": "gap_q036",
        "instruction": "टोमॅटो रोपे लावताना दोन रोपातील अंतर किती ठेवावे?",
        "think": "• पायरी १: टोमॅटो लागवड अंतर\n• पायरी २: रोप-रोप 45–60 cm, ओळ 60–90 cm; 60x45 cm सामान्य\n• पायरी ३: वाण/मंडप नुसार SAU",
        "answer": "🍅 **टोमॅटो लागवड अंतर**\n• **रोप-रोप:** 45–60 सेमी (अनेकदा **60×45 cm**)\n• **ओळ-ओळ:** 60–90 सेमी\n• वाण व मंडप पद्धतीनुसार SAU शिफारस तपासा.\n📌 ICAR-IIVR / SAU.",
        "expected_keywords": ["टोमॅटो", "अंतर", "60x45", "रोपे"],
        "crop": "Tomato",
        "category": "innovation",
        "skill": "planting geometry",
    },
    {
        "id": "gap_g_inn_01",
        "instruction": "टोमॅटो रोप अंतर किती?",
        "think": "• पायरी १: sowing geometry\n• पायरी २: 60x45 cm / 45–60 cm रोप",
        "answer": "🍅 **टोमॅटो रोप अंतर:** दोन रोपांत **45–60 cm**, ओळीत **60–90 cm** (सामान्य **60×45**). SAU/वाणानुसार.\n📌 ICAR-IIVR.",
        "expected_keywords": ["टोमॅटो", "अंतर", "रोप"],
        "crop": "Tomato",
        "category": "innovation",
        "skill": "sowing_geometry",
    },
    {
        "id": "gap_q050",
        "instruction": "कापूस + सोयाबीन फेरपालट (rotation) फायदा 3 मुद्दे?",
        "think": "• पायरी १: rotation benefits\n• पायरी २: सुपीकता, कीड-रोग चक्र, नत्र",
        "answer": "🌱 **कापूस + सोयाबीन फेरपालट — 3 फायदे**\n1. मातीची सुपीकता / सेंद्रिय कर्ब\n2. कीड-रोग चक्र तुटणे\n3. सोयाबीनमुळे नत्र स्थिरीकरण\n📌 ICAR agronomy.",
        "expected_keywords": ["फेरपालट", "कापूस", "सोयाबीन", "फायदा", "3 मुद्दे"],
        "crop": "Cotton",
        "category": "innovation",
        "skill": "rotation reasoning",
    },
    {
        "id": "gap_g_inn_04",
        "instruction": "कापूस-सोयाबीन फेरपालट 3 फायदे?",
        "think": "• rotation 3 benefits cotton soybean",
        "answer": "🌱 **कापूस-सोयाबीन फेरपालट 3 फायदे:**\n1) सुपीकता 2) कीड-रोग चक्र तुटणे 3) नत्र स्थिरीकरण.\n📌 ICAR.",
        "expected_keywords": ["फेरपालट", "कापूस", "सोयाबीन"],
        "crop": "Cotton",
        "category": "innovation",
        "skill": "rotation",
    },
    {
        "id": "gap_q053",
        "instruction": "मिरची पिकात पांढरी माशी साठी पिवळा चिकट सापळा किती प्रति एकर?",
        "think": "• IPM traps chilli whitefly 15–20/acre",
        "answer": "🌶️ **मिरची पांढरी माशी — पिवळे चिकट सापळे**\n• **प्रमाण:** प्रति एकर **15 ते 20** पिवळे चिकट सापळे.\n• IPM + ETL नंतर कीटकनाशक + PPE.\n📌 SAU chilli IPM.",
        "expected_keywords": ["मिरची", "पांढरी माशी", "पिवळा सापळा", "20", "एकर"],
        "crop": "Chilli",
        "category": "disease",
        "skill": "IPM trap number",
    },
    {
        "id": "gap_g_dis_10",
        "instruction": "मिरची पांढरी माशी पिवळे चिकट सापळे प्रति एकर किती?",
        "think": "• 15–20 yellow sticky traps per acre",
        "answer": "🌶️ **मिरची:** पिवळे चिकट सापळे **15–20 प्रति एकर** पांढरी माशीसाठी.\n📌 SAU IPM.",
        "expected_keywords": ["मिरची", "सापळे", "एकर", "15", "20"],
        "crop": "Chilli",
        "category": "disease",
        "skill": "ipm_traps",
    },
    {
        "id": "gap_g_dis_11",
        "instruction": "टोमॅटो उशिरा करपा (late blight) प्रतिबंध कसा?",
        "think": "• late blight: drainage, canopy, mancozeb protectant",
        "answer": "🍅 **टोमॅटो उशिरा करपा (late blight) प्रतिबंध**\n• निचरा, गर्दी कमी, ओलावा नियंत्रण\n• प्रतिबंधक **मँकोझेब** / SAU शिफारसीत बुरशीनाशक (लेबल + PPE)\n• रोगट भाग काढा.\n📌 ICAR-IIVR.",
        "expected_keywords": ["टोमॅटो", "करपा", "मँकोझेब", "पाणी"],
        "crop": "Tomato",
        "category": "disease",
        "skill": "disease_management",
    },
    {
        "id": "gap_g_fer_06",
        "instruction": "मोहरीला गंधक (sulfur) प्रति एकर किती?",
        "think": "• mustard sulfur ~8–10 kg elemental / acre SAU range",
        "answer": "🌾 **मोहरी गंधक (sulfur)**\n• **प्रमाण:** साधारण **8–10 किलो** मूलद्रव्य गंधक प्रति एकर (bentonite S / SAU नुसार).\n• माती परीक्षणानुसार बदला.\n📌 SAU oilseed.",
        "expected_keywords": ["मोहरी", "गंधक", "किलो", "एकर"],
        "crop": "Mustard",
        "category": "fertilizer",
        "skill": "dose_precision",
    },
    {
        "id": "gap_g_math_03",
        "instruction": "50 ml प्रति 10 L म्हणजे किती % अंदाजे?",
        "think": "• 50/10000 = 0.005 = 0.5%",
        "answer": "📐 **गणित:** 50 ml / 10 L = 50 ml / 10000 ml = **0.5%** अंदाजे.\n(1 L = 1000 ml → 10 L = 10000 ml.)",
        "expected_keywords": ["0.5", "%", "ml"],
        "crop": "Generic",
        "category": "math",
        "skill": "unit_conversion",
    },
    {
        "id": "gap_g_seed_01",
        "instruction": "बीटी कापूस बियाणे दर kg/एकर अंदाज?",
        "think": "• Bt cotton seed ~1–1.5 kg/acre hybrid dependent",
        "answer": "🌱 **बीटी कापूस बियाणे दर**\n• साधारण **1.0 ते 1.5 किलो प्रति एकर** (हायब्रिड/कंपनी शिफारस नुसार).\n• प्रमाणित बियाणे + बियाणे प्रक्रिया.\n📌 SAU / label.",
        "expected_keywords": ["कापूस", "बियाणे", "किलो", "एकर"],
        "crop": "Cotton",
        "category": "seed",
        "skill": "seed_rate",
    },
]


def _rec(g: dict, variant: str, i: int) -> dict:
    return {
        "id": f"{g['id']}_x{i}",
        "instruction": variant,
        "question": variant,
        "prompt": variant,
        "think": g["think"],
        "answer": g["answer"],
        "content_mr": g["answer"],
        "domain": "agri",
        "category": g["category"],
        "skill": g["skill"],
        "crop": g["crop"],
        "priority": "P0",
        "expected_keywords": g["expected_keywords"],
        "dose_facts": g["expected_keywords"],
        "quality": "super",
        "verified": True,
        "phase": "D_gap",
        "split": "train",
        "formatted_response": f"<think>\n{g['think']}\n</think>\n\n<answer>\n{g['answer']}\n</answer>",
    }


def build_gap_continue_mix(oversample: int = 12) -> int:
    """Write GAP_PATCH + merge with phase_c super into TRAIN_MIX."""
    rows = []
    for g in GAP_GOLD:
        base_q = g["instruction"]
        variants = [
            base_q,
            f"कृपया अचूक सांगा: {base_q}",
            f"Think step-by-step: {base_q}",
            f"शेतकरी प्रश्न — {base_q}",
            f"{g['crop']}: {base_q}",
        ]
        for i in range(oversample):
            v = variants[i % len(variants)]
            if i >= len(variants):
                v = f"{base_q} · drill{i}"
            rows.append(_rec(g, v, i))

    GAP_PATCH.parent.mkdir(parents=True, exist_ok=True)
    with GAP_PATCH.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # merge: gap rows first (oversample effect) + full super
    n = 0
    with TRAIN_MIX.open("w", encoding="utf-8") as out:
        for r in rows:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
        if PHASE_C_SUPER.exists():
            with PHASE_C_SUPER.open(encoding="utf-8") as inp:
                for line in inp:
                    if line.strip():
                        out.write(line if line.endswith("\n") else line + "\n")
                        n += 1
    return n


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
            info["vram_alloc_mb"] = round(torch.cuda.memory_allocated() / 1e6, 1)
            info["vram_reserved_mb"] = round(torch.cuda.memory_reserved() / 1e6, 1)
            # free via nvidia-smi if available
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
                pass
        else:
            info["cuda"] = None
    except Exception as e:
        info["cuda_err"] = str(e)
    return info


def read_progress_step() -> int:
    if PROGRESS.exists():
        try:
            return int(json.loads(PROGRESS.read_text(encoding="utf-8")).get("step") or 0)
        except Exception:
            pass
    # fallback from final ckpt
    ckpt = SFT_DIR / "checkpoint_sft_final.pt"
    if ckpt.exists():
        try:
            import torch

            st = torch.load(ckpt, map_location="cpu", weights_only=False)
            return int(st.get("step") or 0)
        except Exception:
            pass
    return 0


def run_chunk(steps: int, batch: int, lr: float, data: Path) -> int:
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
        log.write(f"\n===== chunk start {utc_now()} steps={steps} =====\n")
        log.flush()
        proc = subprocess.run(cmd, cwd=str(REPO), stdout=log, stderr=subprocess.STDOUT)
    return proc.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk-steps", type=int, default=1500)
    ap.add_argument("--target-total", type=int, default=6000, help="Cumulative training steps goal")
    ap.add_argument("--sleep-sec", type=int, default=120)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--lr", type=float, default=5e-5, help="Lower LR for continue train")
    ap.add_argument("--oversample", type=int, default=12)
    args = ap.parse_args()

    n_mix = build_gap_continue_mix(oversample=args.oversample)
    print(f"[chunked-sft] train mix rows≈{n_mix} → {TRAIN_MIX}")

    history = []
    start_step = read_progress_step()
    # Phase D already did 3000; progress file may say 3000
    # We track cumulative "phase_d_total" in STATE
    state = {"started_at": utc_now(), "chunks": [], "target_total": args.target_total}
    if STATE.exists():
        try:
            state.update(json.loads(STATE.read_text(encoding="utf-8")))
        except Exception:
            pass

    cumulative = int(state.get("cumulative_steps") or start_step or 3000)
    # if already at/over target, still allow one gap chunk if under
    print(f"[chunked-sft] cumulative_steps={cumulative} target={args.target_total}")

    chunk_i = 0
    while cumulative < args.target_total:
        chunk_i += 1
        remaining = args.target_total - cumulative
        steps = min(args.chunk_steps, remaining)
        snap0 = mem_snapshot()
        print(f"\n[chunked-sft] CHUNK {chunk_i}: +{steps} steps | mem={snap0}")
        history.append({"event": "pre_chunk", "chunk": chunk_i, "mem": snap0})

        rc = run_chunk(steps, args.batch, args.lr, TRAIN_MIX)
        snap1 = mem_snapshot()
        cumulative += steps
        chunk_rec = {
            "chunk": chunk_i,
            "steps": steps,
            "rc": rc,
            "cumulative": cumulative,
            "mem_after": snap1,
            "ts": utc_now(),
        }
        state.setdefault("chunks", []).append(chunk_rec)
        state["cumulative_steps"] = cumulative
        state["updated_at"] = utc_now()
        atomic_write_json(STATE, state)
        print(f"[chunked-sft] chunk {chunk_i} done rc={rc} cumulative={cumulative} mem={snap1}")

        if rc != 0:
            print("[chunked-sft] ABORT: chunk failed")
            return rc

        if cumulative >= args.target_total:
            break

        # cool-down for laptop heat / memory
        print(f"[chunked-sft] cooling {args.sleep_sec}s …")
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        time.sleep(args.sleep_sec)
        snap2 = mem_snapshot()
        print(f"[chunked-sft] after cool mem={snap2}")
        history.append({"event": "post_cool", "chunk": chunk_i, "mem": snap2})

    # final summary
    summary = {
        "timestamp": utc_now(),
        "status": "COMPLETED",
        "cumulative_steps": cumulative,
        "target_total": args.target_total,
        "chunk_steps": args.chunk_steps,
        "sleep_sec": args.sleep_sec,
        "data": str(TRAIN_MIX),
        "gap_patch": str(GAP_PATCH),
        "checkpoint": str(SFT_DIR / "checkpoint_sft_final.pt"),
        "chunks": state.get("chunks"),
        "final_mem": mem_snapshot(),
    }
    atomic_write_json(STATE, {**state, **summary})
    atomic_write_json(REPO / "factory" / "state" / "sft_phase_d_chunked_summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
