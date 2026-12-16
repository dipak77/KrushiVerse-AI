"""Quant Expert — FP16/INT8/INT4 export and latency benchmark."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT
from factory.state import atomic_write_json, utc_now
from factory.workers.base_worker import MiniAdapterWorker, module_main


def _pack_int4_tensor(tensor) -> dict[str, Any]:
    """Symmetric per-row INT4 weight packer storing two 4-bit nibbles per uint8."""
    import torch

    orig_shape = tuple(tensor.shape)
    flat = tensor.detach().float().reshape(orig_shape[0], -1) if tensor.ndim >= 2 else tensor.detach().float().reshape(1, -1)
    max_abs = flat.abs().amax(dim=1, keepdim=True).clamp(min=1e-8)
    scale = (max_abs / 7.0).squeeze(1).to(torch.float16)
    q = torch.clamp(torch.round(flat / (max_abs / 7.0)), -8, 7).to(torch.int8)
    q_u = (q + 8).to(torch.uint8).reshape(-1)
    if q_u.numel() % 2 == 1:
        q_u = torch.cat([q_u, torch.zeros(1, dtype=torch.uint8)])
    packed = (q_u[0::2] & 0x0F) | ((q_u[1::2] & 0x0F) << 4)
    return {"packed": packed.cpu(), "scale": scale.cpu(), "shape": orig_shape}


class QuantWorker(MiniAdapterWorker):
    mini_worker_id = "W-QUANT"
    needs_gpu = False

    def _is_18m_pro(self) -> bool:
        engine = str(self.task_args.get("engine") or "").lower()
        cfg = str(self.task_args.get("config_path") or "").lower()
        return engine == "18m_pro" or "18m_pro" in cfg or "quant_v3" in self.task_id

    def _resolve_18m_ckpt(self) -> Path:
        explicit = self.task_args.get("checkpoint_path")
        if explicit:
            p = Path(explicit)
            return p if p.is_absolute() else (REPO_ROOT / p)
        sft_dir = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft"
        for name in ("checkpoint_sft_model_only.pt", "checkpoint_sft_final.pt", "checkpoint_sft_best.pt"):
            cand = sft_dir / name
            if cand.exists():
                return cand
        return sft_dir / "checkpoint_sft_final.pt"

    def execute(self, *, dry_run: bool = False) -> tuple[bool, list[str], dict[str, Any], str]:
        if not self._is_18m_pro():
            self.task_args.setdefault("int8_budget_bytes", 4 * 1024 * 1024)
            self.task_args.setdefault("include_int4", True)
            return super().execute(dry_run=dry_run)

        if dry_run:
            return True, [], {"dry_run": True, "engine": "18m_pro"}, "Quant v3 18M Pro dry run ok"

        import torch
        from core.models.v3_18M_pro import build_18M_pro_model

        ckpt_path = self._resolve_18m_ckpt()
        if not ckpt_path.exists():
            msg = f"Quant v3 failed: checkpoint not found at {ckpt_path}"
            return False, [], {"error": msg}, msg

        self.heartbeat(message=f"Quantizing 18M Pro from {ckpt_path.name}...")
        state = torch.load(str(ckpt_path), map_location="cpu", weights_only=False)
        sd = state.get("model_state_dict", state)
        vocab_size = int(sd["tok_emb.weight"].shape[0]) if "tok_emb.weight" in sd else 8192
        model = build_18M_pro_model(vocab_size=vocab_size)
        model.load_state_dict(sd, strict=True)
        model.eval()

        version = str(self.task_args.get("version") or "3.1.0")
        out_dir = Path(
            self.task_args.get("output_dir")
            or (REPO_ROOT / "artifacts" / "models" / "kv-agri-18m" / version / "quant")
        )
        out_dir.mkdir(parents=True, exist_ok=True)

        # 1. Slim FP16 model-only bundle
        fp16_sd = {
            k: (v.half().cpu() if torch.is_floating_point(v) else v.cpu())
            for k, v in model.state_dict().items()
        }
        fp16_path = out_dir / "model_fp16.pt"
        torch.save(
            {
                "model_state_dict": fp16_sd,
                "vocab_size": vocab_size,
                "arch_hash": state.get("arch_hash"),
                "tokenizer_digest": state.get("tokenizer_digest"),
                "dtype": "float16",
                "source_checkpoint": str(ckpt_path),
            },
            str(fp16_path),
        )

        # 2. Dynamic INT8 CPU quantized model + latency benchmark
        q_model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
        int8_path = out_dir / "model_int8.pt"
        torch.save(
            {
                "model_state_dict": q_model.state_dict(),
                "vocab_size": vocab_size,
                "arch_hash": state.get("arch_hash"),
                "tokenizer_digest": state.get("tokenizer_digest"),
                "dtype": "qint8_dynamic",
                "source_checkpoint": str(ckpt_path),
            },
            str(int8_path),
        )

        sample_idx = torch.randint(0, vocab_size, (1, 32), dtype=torch.long)
        with torch.no_grad():
            _ = model(sample_idx)
            _ = q_model(sample_idx)
            t0 = time.perf_counter()
            for _ in range(5):
                _ = model(sample_idx)
            fp32_ms = ((time.perf_counter() - t0) / 5.0) * 1000.0
            t1 = time.perf_counter()
            for _ in range(5):
                _ = q_model(sample_idx)
            int8_ms = ((time.perf_counter() - t1) / 5.0) * 1000.0

        artifacts = [str(fp16_path), str(int8_path)]

        # 3. Optional INT4 packed Linear weights
        include_int4 = bool(self.task_args.get("include_int4", True))
        int4_mb = None
        if include_int4:
            int4_tensors = {}
            for name, param in model.state_dict().items():
                if param.ndim >= 2 and "weight" in name and "norm" not in name and "tok_emb" not in name:
                    int4_tensors[name] = _pack_int4_tensor(param)
                else:
                    int4_tensors[name] = param.half().cpu() if torch.is_floating_point(param) else param.cpu()
            int4_path = out_dir / "model_int4_packed.pt"
            torch.save(
                {
                    "int4_weights": int4_tensors,
                    "vocab_size": vocab_size,
                    "arch_hash": state.get("arch_hash"),
                    "dtype": "int4_sym_packed",
                },
                str(int4_path),
            )
            int4_mb = round(int4_path.stat().st_size / (1024 * 1024), 2)
            artifacts.append(str(int4_path))

        fp16_mb = round(fp16_path.stat().st_size / (1024 * 1024), 2)
        int8_mb = round(int8_path.stat().st_size / (1024 * 1024), 2)
        report = {
            "timestamp": utc_now(),
            "engine": "18m_pro",
            "version": version,
            "source_checkpoint": str(ckpt_path),
            "source_mb": round(ckpt_path.stat().st_size / (1024 * 1024), 2),
            "fp16_mb": fp16_mb,
            "int8_mb": int8_mb,
            "int4_mb": int4_mb,
            "fp32_latency_ms_32tok": round(fp32_ms, 2),
            "int8_latency_ms_32tok": round(int8_ms, 2),
            "speedup": round(fp32_ms / max(0.01, int8_ms), 2),
            "artifacts": artifacts,
        }
        report_path = out_dir / "quant_report.json"
        atomic_write_json(report_path, report)
        artifacts.append(str(report_path))
        msg = (
            f"Quant v3 18M Pro complete: fp16={fp16_mb}MB int8={int8_mb}MB "
            f"int4={int4_mb}MB speedup={report['speedup']}x"
        )
        return True, artifacts, report, msg


if __name__ == "__main__":
    raise SystemExit(module_main(QuantWorker))
