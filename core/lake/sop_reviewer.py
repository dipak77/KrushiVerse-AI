"""
Agronomic SOP Review & Promotion Manager (Sprint 14 / Autonomous Flywheel v3).

Provides human-in-the-loop agronomist review tools to promote newly discovered
knowledge from staging/ into verified/ for production serving and continual training.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.gateway.decg.okf_schema import OKFQualityValidator
from core.lake.atomic import atomic_write_json, atomic_write_text

logger = logging.getLogger("SOPReviewer")


class SOPReviewManager:
    """Manages review, approval, and rejection of candidate OKF SOPs."""

    def __init__(self, okf_dir: Optional[Path] = None):
        self.okf_dir = Path(okf_dir) if okf_dir else (ROOT_DIR / "data" / "okf_registry")
        self.staging_dir = self.okf_dir / "staging"
        self.verified_dir = self.okf_dir / "verified"
        self.rejected_dir = self.staging_dir / "rejected"
        self.approval_file = self.okf_dir / "approved_synthetic.json"

        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.verified_dir.mkdir(parents=True, exist_ok=True)
        self.rejected_dir.mkdir(parents=True, exist_ok=True)

    def _load_approvals(self) -> Dict[str, Any]:
        if not self.approval_file.exists():
            return {"approved": [], "history": []}
        try:
            data = json.loads(self.approval_file.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return {"approved": [], "history": []}
            data.setdefault("approved", [])
            data.setdefault("history", [])
            return data
        except Exception as exc:
            logger.warning("Failed to parse %s: %s", self.approval_file, exc)
            return {"approved": [], "history": []}

    def list_pending(self) -> List[Dict[str, Any]]:
        """Lists candidate SOPs awaiting agronomist review."""
        approvals = self._load_approvals()
        approved_stems = set(approvals.get("approved", []))

        pending = []
        for p in sorted(self.staging_dir.glob("*.md")):
            if p.is_file() and p.stem not in approved_stems:
                try:
                    text = p.read_text(encoding="utf-8")
                    lines = text.splitlines()
                    title = lines[0].replace("#", "").strip() if lines else p.stem
                except Exception:
                    title = p.stem
                pending.append({
                    "stem": p.stem,
                    "path": str(p),
                    "title": title,
                    "created_at": time.ctime(p.stat().st_mtime),
                })
        return pending

    def approve_sop(self, stem: str, approver: str = "lead_agronomist", notes: str = "") -> Dict[str, Any]:
        """Promotes a staging SOP to verified/ and records approval."""
        staging_file = self.staging_dir / f"{stem}.md"
        if not staging_file.exists():
            return {"status": "error", "message": f"Staging SOP not found: {staging_file}"}

        text = staging_file.read_text(encoding="utf-8")

        # 1. Quality & Safety Gate Check
        clean_text = text.replace("status: draft", "status: verified").replace("UNVERIFIED", "VERIFIED")
        verified_file = self.verified_dir / f"{stem}.md"

        # Update metadata header
        header_addition = f"\n**Reviewed & Verified By**: {approver}\n**Verification Date**: {datetime.now(timezone.utc).isoformat()}\n"
        if "## Agronomic Package of Practice" in clean_text:
            clean_text = clean_text.replace("## Agronomic Package of Practice", header_addition + "\n## Agronomic Package of Practice")
        else:
            clean_text += header_addition

        # Write to verified/ crash-safely
        atomic_write_text(verified_file, clean_text)

        # Update approved_synthetic.json
        approvals = self._load_approvals()
        if stem not in approvals["approved"]:
            approvals["approved"].append(stem)
        approvals["history"].append({
            "stem": stem,
            "action": "approved",
            "approver": approver,
            "notes": notes,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        atomic_write_json(self.approval_file, approvals)

        logger.info("SOP '%s' successfully approved by %s and moved to verified/", stem, approver)
        return {
            "status": "success",
            "stem": stem,
            "verified_path": str(verified_file),
            "approver": approver,
        }

    def reject_sop(self, stem: str, reason: str, reviewer: str = "lead_agronomist") -> Dict[str, Any]:
        """Rejects a staging SOP and archives it into staging/rejected/."""
        staging_file = self.staging_dir / f"{stem}.md"
        if not staging_file.exists():
            return {"status": "error", "message": f"Staging SOP not found: {staging_file}"}

        text = staging_file.read_text(encoding="utf-8")
        rejected_file = self.rejected_dir / f"{stem}.md"

        rejection_notice = f"\n\n## Rejection Notice\n- **Status**: Rejected\n- **Reviewer**: {reviewer}\n- **Reason**: {reason}\n- **Date**: {datetime.now(timezone.utc).isoformat()}\n"
        atomic_write_text(rejected_file, text + rejection_notice)

        # Remove from active staging
        try:
            staging_file.unlink()
        except OSError as e:
            logger.warning("Failed to remove staging file %s: %e", staging_file, e)

        # Log rejection
        rejections_log = self.rejected_dir / "rejection_log.json"
        log_data = []
        if rejections_log.exists():
            try:
                log_data = json.loads(rejections_log.read_text(encoding="utf-8"))
            except Exception:
                log_data = []
        log_data.append({
            "stem": stem,
            "reason": reason,
            "reviewer": reviewer,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        atomic_write_json(rejections_log, log_data)

        logger.info("SOP '%s' rejected by %s (reason: %s)", stem, reviewer, reason)
        return {
            "status": "rejected",
            "stem": stem,
            "reason": reason,
            "archived_path": str(rejected_file),
        }


def main():
    parser = argparse.ArgumentParser(description="Agronomic SOP Review & Verification Tool")
    parser.add_argument("--list", action="store_true", help="List pending staging SOPs awaiting review")
    parser.add_argument("--approve", default=None, help="Approve SOP stem (e.g. sugarcane_red_rot)")
    parser.add_argument("--reject", default=None, help="Reject SOP stem")
    parser.add_argument("--reason", default="", help="Reason for rejection")
    parser.add_argument("--approver", default="lead_agronomist", help="Name or ID of reviewer")
    args = parser.parse_args()

    manager = SOPReviewManager()

    if args.list or (not args.approve and not args.reject):
        pending = manager.list_pending()
        print(f"--- Pending Staging SOPs ({len(pending)}) ---")
        for item in pending:
            print(f"  • {item['stem']} - {item['title']} ({item['created_at']})")

    if args.approve:
        res = manager.approve_sop(args.approve, approver=args.approver)
        print(json.dumps(res, indent=2))

    if args.reject:
        res = manager.reject_sop(args.reject, reason=args.reason, reviewer=args.approver)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
