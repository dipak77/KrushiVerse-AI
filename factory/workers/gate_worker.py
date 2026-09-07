"""Quality gate before promote: config/tokenizer + checkpoint + optional eval summary.

MWF Phase 2 — fail closed. Does not train; only validates readiness of a candidate.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main

REPO = Path(__file__).resolve().parent.parent.parent


class GateWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.manifest import verify_config_tokenizer, version_artifact_dir
        from factory.learning.policy import require_bound_compare
        from factory.registry import get_version_entry, resolve_checkpoint
        from factory.workers.run_paths import effective_run_id, load_candidate_manifest

        version = str(self.task_args.get("version") or "3.1.0")
        require_eval = bool(self.task_args.get("require_eval", False))
        min_sft_bytes = int(self.task_args.get("min_sft_bytes") or 1_000_000)
        max_eval_age_hours = float(self.task_args.get("max_eval_age_hours") or 168)

        if dry_run:
            return (
                True,
                [],
                {"dry_run": True, "version": version, "require_eval": require_eval},
                f"Dry-run gate for {version}",
            )

        errors: list[str] = []
        checks: dict[str, Any] = {}

        run_id = effective_run_id(self.run_id, self.factory_dir)
        manifest, manifest_info = load_candidate_manifest(self.factory_dir, run_id)
        checks["candidate_manifest"] = manifest_info
        if manifest is None:
            errors.append(manifest_info.get("error") or "candidate_manifest_missing")
        elif str(manifest.get("candidate_version") or "") != version:
            errors.append("candidate manifest version differs from gate version")

        try:
            entry = get_version_entry(version)
            checks["registry_entry"] = {
                "status": entry.get("status"),
                "version": entry.get("version"),
            }
            if entry.get("status") not in ("candidate", "canary", "production"):
                errors.append(f"version status not gateable: {entry.get('status')}")
        except Exception as exc:
            errors.append(f"registry: {exc}")
            entry = {}

        verify = verify_config_tokenizer(
            config_path=entry.get("config_path") if entry else "configs/config_v3_18M_pro.json",
            tokenizer_path=(entry.get("tokenizer") or {}).get("path") if entry else None,
        )
        checks["config_tokenizer"] = verify
        if not verify["ok"]:
            errors.extend(verify["errors"])

        resolved = resolve_checkpoint(version=version, stage="sft")
        checks["sft_resolve"] = {
            "ok": resolved.get("ok"),
            "checkpoint": resolved.get("checkpoint_repo_relative"),
        }
        if not resolved.get("ok"):
            errors.append("SFT checkpoint unresolved")
        else:
            ckpt = Path(resolved["checkpoint"])
            size = ckpt.stat().st_size if ckpt.exists() else 0
            checks["sft_size"] = size
            if size < min_sft_bytes:
                errors.append(f"SFT too small ({size} < {min_sft_bytes})")

        art_dir = version_artifact_dir(version)
        art_manifest = art_dir / "manifest.json"
        checks["artifacts"] = {
            "dir": str(art_dir.relative_to(REPO)).replace("\\", "/") if art_dir.exists() else None,
            "manifest_exists": art_manifest.exists(),
        }
        if not art_manifest.exists():
            # Soft warning for first runs that only registered without copy — still require registry
            checks["artifacts"]["warning"] = "artifact manifest missing (register_worker should create it)"

        # The regular stage result is written by FactoryWorker after this
        # method returns, so inspect the completed compare stage directly and
        # apply the same bound-evidence contract used by promotion.  A green
        # registry entry alone must not make a candidate gateable.
        compare_stage = self.factory_dir / "stages" / "compare_to_prod.json"
        compare = None
        if compare_stage.exists():
            try:
                staged = json.loads(compare_stage.read_text(encoding="utf-8-sig"))
                compare = staged.get("metrics") if isinstance(staged, dict) else None
            except Exception as exc:
                errors.append(f"run compare report unreadable: {exc}")
        if not isinstance(compare, dict):
            errors.append("run compare report missing")
        else:
            compare_reasons = require_bound_compare(
                compare,
                version=version,
                max_age_hours=max_eval_age_hours,
                checks_out=checks,
            )
            checks["compare_evidence"] = {"path": str(compare_stage), "reasons": compare_reasons}
            errors.extend(compare_reasons)

        if require_eval:
            eval_paths = [
                REPO / "factory" / "checkpoints" / "v3_18M_pro_sft" / "eval.json",
                art_dir / "eval.json",
                REPO / "core" / "eval" / "EVAL_LATEST.json",
            ]
            found = next((p for p in eval_paths if p.exists()), None)
            checks["eval"] = str(found) if found else None
            if not found:
                errors.append("require_eval=true but no eval.json found")
            else:
                # Existence is not evidence: the report must parse, pass, and
                # bind to THIS candidate version with a fresh timestamp (R2:
                # same fail-closed contract as the promote policy — an
                # evaluation with no version never gates).
                try:
                    ev = json.loads(found.read_text(encoding="utf-8"))
                except Exception as exc:
                    errors.append(f"eval report unparseable: {exc}")
                    ev = None
                if isinstance(ev, dict):
                    from factory.learning.policy import _report_age_hours

                    checks["eval_ok"] = ev.get("ok")
                    checks["eval_version"] = ev.get("version")
                    if ev.get("ok") is not True:
                        errors.append("eval report ok != true")
                    ev_version = ev.get("version")
                    if ev_version is None or str(ev_version) == "":
                        errors.append("eval report has no version binding")
                    elif str(ev_version) != str(version):
                        errors.append(f"eval binds to version {ev_version}, not {version}")
                    ev_age = _report_age_hours(ev.get("created_at") or ev.get("timestamp"))
                    if ev_age is None:
                        errors.append("eval report has no timestamp")
                    else:
                        checks["eval_age_hours"] = round(ev_age, 2)
                        if ev_age > max_eval_age_hours:
                            errors.append(f"stale eval report:{round(ev_age, 1)}h")
                else:
                    errors.append("eval report is not a JSON object")

        ok = not errors
        report = {
            "ok": ok,
            "version": version,
            "errors": errors,
            "checks": checks,
        }
        # Persist gate report for promote worker / audit
        out = self.factory_dir / f"gate_{version.replace('.', '_')}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")

        if ok:
            self.heartbeat(message=f"gate PASS {version}", pct=100.0)
            return True, [str(out)], report, f"Gate PASS for {version}"
        self.heartbeat(message=f"gate FAIL {version}: {errors[:2]}", pct=100.0)
        return False, [str(out)], report, f"Gate FAIL for {version}: {'; '.join(errors)}"


if __name__ == "__main__":
    raise SystemExit(module_main(GateWorker))
