"""Checkpoint retention: keep main + recent steps, delete the rest (pretrain + SFT).

Policy (both trees under factory/checkpoints/):
  1. Always keep canonical "main" resume weights:
       pretrain: checkpoint_latest.pt  (+ checkpoint_main.pt mirror)
       sft:      checkpoint_sft_final.pt
  2. Keep the N highest-step intermediate files (default 3).
  3. Optionally keep one early_stop / best alias if present.
  4. Delete every other *.pt intermediate (including legacy step_10000).
  5. "Merge into main": ensure main/latest is a copy of the highest kept step
     when main is missing or older than that step.

JSON sidecars (PROGRESS, summaries, loss_history, config) are never deleted.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CKPT_ROOT = REPO_ROOT / "factory" / "checkpoints"
REPORT_PATH = REPO_ROOT / "factory" / "state" / "checkpoint_gc_report.json"

PRETRAIN_DIR = CKPT_ROOT / "v3_18M_pro"
SFT_DIR = CKPT_ROOT / "v3_18M_pro_sft"

STEP_RE = re.compile(r"checkpoint_step_(\d+)\.pt$")
SFT_STEP_RE = re.compile(r"checkpoint_sft_step_(\d+)\.pt$")


def _mb(n: int) -> float:
    return round(n / (1024 * 1024), 1)


def _step_from_name(path: Path, pattern: re.Pattern[str]) -> int | None:
    m = pattern.search(path.name)
    return int(m.group(1)) if m else None


def _safe_copy(src: Path, dst: Path) -> None:
    """Copy src → dst (overwrite). Use copy2 so later atomic renames do not break main."""
    if not src.exists():
        return
    if dst.exists() and src.resolve() == dst.resolve():
        return
    try:
        # Skip if already same size + mtime (already merged)
        if dst.exists():
            ss, ds = src.stat(), dst.stat()
            if ss.st_size == ds.st_size and abs(ss.st_mtime - ds.st_mtime) < 2.0:
                return
            dst.unlink()
        shutil.copy2(src, dst)
    except OSError:
        pass


def _gc_step_dir(
    directory: Path,
    *,
    step_pattern: re.Pattern[str],
    main_names: list[str],
    keep_recent: int,
    extra_keep: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Retain main + N recent step ckpts; delete other .pt files in directory."""
    if not directory.exists():
        return {"dir": str(directory), "exists": False, "deleted": [], "kept": [], "freed_bytes": 0}

    extra_keep = list(extra_keep or [])
    kept: list[str] = []
    deleted: list[str] = []
    freed = 0
    protected: set[str] = set(main_names) | set(extra_keep)

    # Rank step checkpoints high → low.
    # Exclude legacy misnames (pretrain used to mirror finals as step_10000).
    legacy_skip = {"checkpoint_step_10000.pt"}
    step_files: list[tuple[int, Path]] = []
    for p in directory.glob("*.pt"):
        if p.name in legacy_skip:
            continue
        st = _step_from_name(p, step_pattern)
        if st is not None:
            step_files.append((st, p))
    step_files.sort(key=lambda x: x[0], reverse=True)


    # Always keep top-N by step number
    keep_steps = {p.name for _, p in step_files[: max(0, keep_recent)]}
    protected |= keep_steps

    # Merge highest step into each main name if main missing or stale by mtime
    if step_files:
        best_step, best_path = step_files[0]
        for main_name in main_names:
            main_path = directory / main_name
            need = (not main_path.exists()) or (
                main_path.exists() and best_path.stat().st_mtime > main_path.stat().st_mtime + 1.0
            )
            # Also refresh if main step (if loadable via name only) is older naming
            if need or not main_path.exists():
                if dry_run:
                    kept.append(f"WOULD_MERGE {best_path.name} -> {main_name} (step {best_step})")
                else:
                    _safe_copy(best_path, main_path)
                    kept.append(f"MERGED {best_path.name} -> {main_name} (step {best_step})")
            protected.add(main_name)

    # Delete unprotected .pt
    for p in sorted(directory.glob("*.pt")):
        if p.name in protected:
            kept.append(p.name)
            continue
        size = p.stat().st_size if p.exists() else 0
        if dry_run:
            deleted.append(f"WOULD_DELETE {p.name} ({_mb(size)} MB)")
            freed += size
            continue
        try:
            p.unlink()
            deleted.append(p.name)
            freed += size
        except OSError as exc:
            deleted.append(f"FAILED {p.name}: {exc}")

    remaining = [f for f in directory.glob("*.pt") if f.is_file()]
    # In dry-run, estimate remaining after deletes
    if dry_run:
        would_del = {d.split()[1] for d in deleted if d.startswith("WOULD_DELETE")}
        remaining = [f for f in remaining if f.name not in would_del]
        # account for new main merge not yet on disk
        total = sum(f.stat().st_size for f in remaining)
        for main_name in main_names:
            if not (directory / main_name).exists() or main_name not in {f.name for f in remaining}:
                total += step_files[0][1].stat().st_size if step_files else 0
    else:
        total = sum(f.stat().st_size for f in remaining)
    return {
        "dir": str(directory.relative_to(REPO_ROOT)),
        "exists": True,
        "keep_recent": keep_recent,
        "protected": sorted(protected),
        "kept": sorted(set(kept)),
        "deleted": deleted,
        "freed_bytes": freed,
        "freed_mb": _mb(freed),
        "remaining_pt_mb": _mb(total),
        "remaining_pt_files": len(remaining) if dry_run else len(list(directory.glob("*.pt"))),
    }



def run_checkpoint_gc(
    *,
    keep_recent: int = 3,
    dry_run: bool = False,
    include_pretrain: bool = True,
    include_sft: bool = True,
    scope_dirs: list[Path | str] | None = None,
) -> dict[str, Any]:
    """GC both pretrain and SFT checkpoint trees.

    R3: when scope_dirs is given, ONLY those run-local directories are swept
    (a candidate run must never delete/merge files in the shared production
    trees, and concurrent runs must not GC each other). Without scope_dirs the
    legacy shared-tree behavior is kept for the CLI.
    """
    results: list[dict[str, Any]] = []
    if scope_dirs is not None:
        for d in scope_dirs:
            directory = Path(d)
            results.append(
                _gc_step_dir(
                    directory,
                    step_pattern=SFT_STEP_RE,
                    main_names=["checkpoint_sft_final.pt"],
                    keep_recent=keep_recent,
                    extra_keep=["checkpoint_sft_best.pt"],
                    dry_run=dry_run,
                )
            )
    else:
        if include_pretrain:
            results.append(
                _gc_step_dir(
                    PRETRAIN_DIR,
                    step_pattern=STEP_RE,
                    main_names=["checkpoint_latest.pt", "checkpoint_main.pt"],
                    keep_recent=keep_recent,
                    extra_keep=["checkpoint_early_stop.pt"],  # last early-stop snapshot
                    dry_run=dry_run,
                )
            )
        if include_sft:
            results.append(
                _gc_step_dir(
                    SFT_DIR,
                    step_pattern=SFT_STEP_RE,
                    main_names=["checkpoint_sft_final.pt", "checkpoint_sft_main.pt"],
                    keep_recent=keep_recent,
                    extra_keep=["checkpoint_sft_best.pt"],  # validation-selected artifact
                    dry_run=dry_run,
                )
            )

    freed = sum(int(r.get("freed_bytes") or 0) for r in results)
    report = {
        "timestamp": utc_now(),
        "phase": "checkpoint-gc",
        "dry_run": dry_run,
        "keep_recent": keep_recent,
        "policy": {
            "pretrain_keep": ["checkpoint_latest.pt", "checkpoint_main.pt", "checkpoint_early_stop.pt", f"top_{keep_recent}_step_*.pt"],
            "sft_keep": ["checkpoint_sft_final.pt", "checkpoint_sft_main.pt", f"top_{keep_recent}_sft_step_*.pt"],
            "delete": "all other intermediate .pt files",
            "merge": "highest real step → main/latest (copy2; never promote legacy step_10000)",

        },
        "trees": results,
        "freed_bytes": freed,
        "freed_mb": _mb(freed),
        "note": "JSON sidecars retained. Safe during train if latest is among protected.",
    }
    atomic_write_json(REPORT_PATH, report)
    return report


def main() -> None:
    import argparse
    import json

    p = argparse.ArgumentParser(description="Checkpoint GC: keep main + recent, free storage")
    p.add_argument("--keep-recent", type=int, default=3)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--pretrain-only", action="store_true")
    p.add_argument("--sft-only", action="store_true")
    args = p.parse_args()
    rep = run_checkpoint_gc(
        keep_recent=args.keep_recent,
        dry_run=args.dry_run,
        include_pretrain=not args.sft_only,
        include_sft=not args.pretrain_only,
    )
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
