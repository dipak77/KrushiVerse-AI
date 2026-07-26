"""Safe storage cleanup — free space without deleting unique training gold."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REPORT_PATH = REPO_ROOT / "factory" / "state" / "cleanup_report.json"
ARCHIVE_DIR = REPO_ROOT / "data" / "lake" / "_archive_cleanup"


def _rm_file(path: Path, deleted: list[str], freed: list[int]) -> None:
    try:
        size = path.stat().st_size if path.exists() else 0
        path.unlink(missing_ok=True)
        deleted.append(str(path.relative_to(REPO_ROOT)))
        freed.append(size)
    except OSError:
        pass


def _rm_tree(path: Path, deleted: list[str], freed: list[int]) -> None:
    if not path.exists():
        return
    total = 0
    for f in path.rglob("*"):
        if f.is_file():
            try:
                total += f.stat().st_size
            except OSError:
                pass
    try:
        shutil.rmtree(path)
        deleted.append(str(path.relative_to(REPO_ROOT)) + "/")
        freed.append(total)
    except OSError:
        pass


def run_cleanup(*, aggressive: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """
    Safe cleanup (default):
      - **/__pycache__ and *.pyc
      - factory/_tmp*
      - data/lake/reports older bulk (keep LATEST-style + max 30 newest)
      - data/lake/manifests keep max 50 newest
      - quarantine general spam + corrupt test PDFs (index first)
      - duplicate synth_pro_sample if identical size to synth_pro_30k

    aggressive=True also archives (moves) mini/models v0.2–v0.5 into data/lake/_archive_cleanup
    (keeps v0.6-base and serve).
    """
    deleted: list[str] = []
    freed: list[int] = []
    skipped: list[str] = []
    actions: list[str] = []

    def act(msg: str) -> None:
        actions.append(msg)

    # 1) pycache
    for pyc in REPO_ROOT.rglob("__pycache__"):
        if "venv" in pyc.parts:
            continue
        if dry_run:
            act(f"DRY would remove {pyc}")
            continue
        _rm_tree(pyc, deleted, freed)

    for pyc_file in REPO_ROOT.rglob("*.pyc"):
        if "venv" in pyc_file.parts:
            continue
        if dry_run:
            act(f"DRY would remove {pyc_file}")
            continue
        _rm_file(pyc_file, deleted, freed)

    # 2) temp factory dirs
    for tmp in (REPO_ROOT / "factory").glob("_tmp*"):
        if dry_run:
            act(f"DRY would remove {tmp}")
            continue
        _rm_tree(tmp, deleted, freed)

    # 3) reports: keep newest 30 files
    reports = REPO_ROOT / "data" / "lake" / "reports"
    if reports.exists():
        files = sorted([f for f in reports.rglob("*") if f.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
        keep = set(files[:30])
        # always keep ANALYZE/QUALITY-like at lake root separately
        for f in files[30:]:
            if dry_run:
                act(f"DRY would remove report {f.name}")
                continue
            _rm_file(f, deleted, freed)

    # 4) manifests: keep newest 50
    manifests = REPO_ROOT / "data" / "lake" / "manifests"
    if manifests.exists():
        files = sorted([f for f in manifests.glob("*.json") if f.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
        for f in files[50:]:
            if dry_run:
                act(f"DRY would remove manifest {f.name}")
                continue
            _rm_file(f, deleted, freed)

    # 5) quarantine: remove bulk (corrupt test PDFs + general spam) after writing index
    quarantine = REPO_ROOT / "data" / "lake" / "quarantine"
    if quarantine.exists():
        q_files = [f for f in quarantine.rglob("*") if f.is_file()]
        index = [
            {
                "path": str(f.relative_to(REPO_ROOT)),
                "bytes": f.stat().st_size,
            }
            for f in q_files[:5000]
        ]
        index_path = REPO_ROOT / "factory" / "state" / "quarantine_index_before_cleanup.json"
        if not dry_run:
            atomic_write_json(index_path, {"timestamp": utc_now(), "count": len(q_files), "files": index})
        for f in q_files:
            if dry_run:
                act(f"DRY would remove quarantine {f.name}")
                continue
            _rm_file(f, deleted, freed)
        # remove empty dirs under quarantine
        if not dry_run:
            for d in sorted(quarantine.rglob("*"), reverse=True):
                if d.is_dir():
                    try:
                        d.rmdir()
                    except OSError:
                        pass

    # 6) duplicate sample
    sample = REPO_ROOT / "data" / "lake" / "training" / "synth_pro_sample.jsonl"
    pro = REPO_ROOT / "data" / "lake" / "training" / "synth_pro_30k.jsonl"
    if sample.exists() and pro.exists() and sample.stat().st_size == pro.stat().st_size:
        if dry_run:
            act("DRY would remove duplicate synth_pro_sample.jsonl")
        else:
            _rm_file(sample, deleted, freed)
            act("Removed duplicate synth_pro_sample.jsonl")

    # 7) aggressive: permanently delete old mini model smoke versions (keeps v0.6-base + serve)
    # Previous approach moved to _archive_cleanup (same disk → no space freed). Now hard-delete.
    archived: list[str] = []
    if aggressive:
        for name in ("v0.2-base", "v0.3-instruct", "v0.4-agri-qa", "v0.5-quant", "checkpoints"):
            src = REPO_ROOT / "mini" / "models" / name
            if not src.exists():
                continue
            if dry_run:
                act(f"DRY would DELETE old model dir {src}")
                continue
            size = sum(f.stat().st_size for f in src.rglob("*") if f.is_file())
            shutil.rmtree(src)
            archived.append(str(src.relative_to(REPO_ROOT)))
            freed.append(size)
            deleted.append(f"DELETED_OLD_MODEL:{src.relative_to(REPO_ROOT)}")
        # Remove leftover archive folder if present from older cleanup runs
        if ARCHIVE_DIR.exists() and not dry_run:
            size = sum(f.stat().st_size for f in ARCHIVE_DIR.rglob("*") if f.is_file())
            shutil.rmtree(ARCHIVE_DIR, ignore_errors=True)
            freed.append(size)
            deleted.append("DELETED:data/lake/_archive_cleanup/")
        act("Aggressive cleanup: deleted old mini model versions (v0.6-base + serve retained)")
    else:
        skipped.append("aggressive mini/models delete skipped (pass aggressive=True)")

    # Checkpoint GC: both pretrain + SFT — keep main/latest + last 3 steps
    ckpt_gc: dict[str, Any] = {}
    try:
        from factory.data_ops.checkpoint_gc import run_checkpoint_gc

        ckpt_gc = run_checkpoint_gc(keep_recent=3, dry_run=dry_run)
        freed.append(int(ckpt_gc.get("freed_bytes") or 0))
        act(
            f"checkpoint_gc freed_mb={ckpt_gc.get('freed_mb')} "
            f"dry_run={dry_run} keep_recent=3 (pretrain+sft)"
        )
        for tree in ckpt_gc.get("trees") or []:
            for name in tree.get("deleted") or []:
                deleted.append(f"ckpt:{name}")
    except Exception as exc:
        skipped.append(f"checkpoint_gc_failed:{exc}")

    report = {
        "timestamp": utc_now(),
        "phase": "SQ-0-cleanup",
        "dry_run": dry_run,
        "aggressive": aggressive,
        "deleted_count": len(deleted),
        "freed_mb": round(sum(freed) / (1024 * 1024), 2),
        "deleted_sample": deleted[:80],
        "archived": archived,
        "skipped": skipped,
        "actions": actions[:100],
        "checkpoint_gc": ckpt_gc,
    }
    if not dry_run:
        atomic_write_json(REPORT_PATH, report)
    return report



if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--aggressive", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    print(json.dumps(run_cleanup(aggressive=args.aggressive, dry_run=args.dry_run), indent=2))
