"""Register a candidate model version in factory.registry (MWF Phase 2)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main


class RegisterWorker(FactoryWorker):
    needs_gpu = False

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        from factory.manifest import promote_to_artifacts, verify_config_tokenizer
        from factory.registry import register_version

        version = str(self.task_args.get("version") or "3.1.0")
        parent = self.task_args.get("parent_version") or self.task_args.get("parent")
        sft = self.task_args.get("sft_checkpoint") or (
            "factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt"
        )
        base = self.task_args.get("base_checkpoint") or (
            "factory/checkpoints/v3_18M_pro/checkpoint_latest.pt"
        )
        config_path = self.task_args.get("config_path") or "configs/config_v3_18M_pro.json"
        copy_weights = bool(self.task_args.get("copy_weights", True))

        verify = verify_config_tokenizer(
            config_path=config_path,
            tokenizer_path=self.task_args.get("tokenizer_path"),
            require_exist=True,
        )
        if not verify["ok"]:
            return False, [], verify, f"Register blocked: {'; '.join(verify['errors'])}"

        if dry_run:
            return (
                True,
                [],
                {
                    "dry_run": True,
                    "version": version,
                    "sft": sft,
                    "base": base,
                    "verify": verify,
                },
                f"Dry-run register candidate {version}",
            )

        # Fail closed if SFT weights missing / tiny
        sft_path = Path(sft)
        if not sft_path.is_absolute():
            sft_path = Path.cwd() / sft_path
        if not sft_path.exists() or sft_path.stat().st_size < 1000:
            return (
                False,
                [],
                {"sft": str(sft_path), "size": sft_path.stat().st_size if sft_path.exists() else 0},
                f"SFT checkpoint missing or stub: {sft_path}",
            )

        art = promote_to_artifacts(
            version,
            sft_checkpoint=sft_path,
            base_checkpoint=base,
            config_path=config_path,
            copy_weights=copy_weights,
            status="candidate",
        )
        reg = register_version(
            version,
            parent_version=parent,
            sft_checkpoint=str(sft),
            base_checkpoint=str(base),
            config_path=str(config_path),
            status="candidate",
            notes=f"Registered by register_worker; artifacts={art.get('artifact_dir')}",
        )
        metrics = {"register": reg, "artifacts": art, "verify": verify}
        artifacts = [art.get("manifest"), art.get("artifact_dir"), "factory/registry/MODEL_REGISTRY.json"]
        artifacts = [a for a in artifacts if a]
        self.heartbeat(message=f"registered candidate {version}", pct=100.0)
        return True, artifacts, metrics, f"Registered candidate version {version}"


if __name__ == "__main__":
    raise SystemExit(module_main(RegisterWorker))
