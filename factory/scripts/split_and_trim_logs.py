"""Split pretrain_18M_pro.log into chunk-wise log files and trim each to the most recent 100 lines."""

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
LOG_DIR = REPO_ROOT / "factory" / "logs"
MAIN_LOG = LOG_DIR / "pretrain_18M_pro.log"

def split_and_trim():
    if not MAIN_LOG.exists():
        print("Main log file not found.")
        return

    lines = MAIN_LOG.read_text(encoding="utf-8", errors="ignore").splitlines()
    
    chunk_lines = {
        "chunk1": [], # 600 -> 1200
        "chunk2": [], # 1400 -> 4400
        "chunk3": [], # 4400 -> 7400
        "chunk4": [], # 7400 -> 9900
        "chunk5": [], # 9900 -> 11100
        "chunk6": [], # 11100 -> 15000
    }
    
    cur_chunk = "chunk1"
    
    for line in lines:
        match = re.search(r"Step (\d+)/(\d+)", line)
        if match:
            step = int(match.group(1))
            total = int(match.group(2))
            if step <= 1200:
                cur_chunk = "chunk1"
            elif step <= 4400 and total in (4400, 6600):
                cur_chunk = "chunk2"
            elif step <= 7400 and total in (7400, 9600):
                cur_chunk = "chunk3"
            elif step <= 10400 and total == 10400:
                cur_chunk = "chunk4"
            elif step <= 12900 and total == 12900:
                cur_chunk = "chunk5"
            elif total == 15000 or step > 11100:
                cur_chunk = "chunk6"
        chunk_lines[cur_chunk].append(line)

    chunk_files = {
        "chunk1": LOG_DIR / "pretrain_chunk1_3000.log",
        "chunk2": LOG_DIR / "pretrain_chunk2_3000.log",
        "chunk3": LOG_DIR / "pretrain_chunk3_3000.log",
        "chunk4": LOG_DIR / "pretrain_chunk4_3000.log",
        "chunk5": LOG_DIR / "pretrain_chunk5_3000.log",
        "chunk6": LOG_DIR / "pretrain_chunk6_3900.log",
    }

    for key, path in chunk_files.items():
        c_lines = chunk_lines[key]
        # Keep recent 100 lines
        recent = c_lines[-100:] if len(c_lines) > 100 else c_lines
        path.write_text("\n".join(recent) + "\n", encoding="utf-8")
        print(f"Wrote {len(recent)} lines to {path.name}")

    # Also trim all existing log files in LOG_DIR to recent 100 lines
    for p in LOG_DIR.glob("*.log"):
        try:
            content = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            if len(content) > 100:
                p.write_text("\n".join(content[-100:]) + "\n", encoding="utf-8")
                print(f"Trimmed {p.name} to 100 lines.")
        except Exception as e:
            print(f"Could not trim {p.name}: {e}")

if __name__ == "__main__":
    split_and_trim()
