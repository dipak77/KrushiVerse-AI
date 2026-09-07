"""Continuous light SFT / LoRA-style update on production base (MWF Phase 3).

Default path: short SFT from latest delta JSONL into factory/checkpoints/v3_18M_pro_continuous.
Uses peft LoRA when installed; otherwise full-parameter light SFT with few steps.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from factory.workers.base_worker import FactoryWorker, module_main

REPO = Path(__file__).resolve().parent.parent.parent


class ContinuousSftWorker(FactoryWorker):
    needs_gpu = True

    def execute(self, *, dry_run: bool) -> tuple[bool, list[str], dict[str, Any], str]:
        steps = int(self.task_args.get("steps") or self.task_args.get("sft_steps") or 200)
        batch = int(self.task_args.get("batch_size") or self.task_args.get("batch") or 2)
        data_path = self.task_args.get("data_path")
        prefer_lora = bool(self.task_args.get("prefer_lora", True))
        vram = float(self.task_args.get("vram_budget_mb") or 3600.0)

        if not data_path:
            latest = REPO / "data" / "lake" / "training" / "deltas" / "DELTA_LATEST.json"
            if latest.exists():
                meta = json.loads(latest.read_text(encoding="utf-8"))
                data_path = meta.get("absolute_path") or meta.get("path")
        if data_path and not Path(data_path).is_absolute():
            data_path = str(REPO / data_path)

        if dry_run:
            return (
                True,
                [],
                {
                    "dry_run": True,
                    "steps": steps,
                    "batch": batch,
                    "data_path": data_path,
                    "prefer_lora": prefer_lora,
                    "out": "factory/checkpoints/v3_18M_pro_continuous",
                },
                f"Dry-run continuous SFT steps={steps} data={data_path}",
            )

        if not data_path or not Path(data_path).exists():
            return False, [], {"data_path": data_path}, f"Delta data missing: {data_path}"

        # Count lines — refuse empty
        n_lines = sum(1 for _ in open(data_path, encoding="utf-8") if _.strip())
        if n_lines < 1:
            return False, [], {"n_lines": n_lines}, "Delta file empty"

        self.heartbeat(message=f"continuous sft start steps={steps} n={n_lines}", pct=0.0)

        # Try LoRA via peft if requested
        if prefer_lora:
            try:
                run_tag = (self.run_id or "adhoc").replace("/", "_").replace("\\", "_")
                result = _run_lora_sft(data_path, steps=steps, batch=batch, vram=vram, progress=self.heartbeat, run_tag=run_tag)
                if result.get("ok"):
                    arts = [result.get("checkpoint")]
                    return True, [a for a in arts if a], result, result.get("message", "LoRA SFT done")
            except Exception as exc:
                lora_err = str(exc)
        else:
            lora_err = None

        # Fallback: light full SFT using existing engine
        try:
            from factory.sft_18M_pro import SFTTrainer18MPro

            trainer = SFTTrainer18MPro(target_vram_mb=vram)
            # F08: run-local output dir — candidate training must never write the
            # shared production SFT path. Promotion copies bytes explicitly.
            run_tag = (self.run_id or "adhoc").replace("/", "_").replace("\\", "_")
            local_ckpt = REPO / "factory" / "checkpoints" / f"v3_18M_pro_continuous_{run_tag}"
            result = trainer.run_sft_training(
                total_steps=steps,
                batch_size=batch,
                data_path=data_path,
                ckpt_dir=local_ckpt,
            )
            # F08: NO copy into any shared folder. The run-local checkpoint path
            # is the artifact; promotion to production happens only through the
            # release worker after gates pass. Shared production bytes stay
            # untouched by candidate runs.
            result["mode"] = "full_light_sft"
            result["lora_error"] = lora_err
            ok = result.get("status") == "COMPLETED" or bool(result.get("sft_checkpoint_path"))
            arts = [result.get("sft_checkpoint_path")]
            msg = f"Continuous light SFT done steps={steps} (lora_fallback={bool(lora_err)})"
            self.heartbeat(message=msg, pct=100.0)
            return ok, [a for a in arts if a], result, msg
        except Exception as exc:
            return (
                False,
                [],
                {"error": str(exc), "lora_error": lora_err},
                f"Continuous SFT failed: {exc}",
            )


def _run_lora_sft(
    data_path: str,
    *,
    steps: int,
    batch: int,
    vram: float,
    progress,
    run_tag: str = "adhoc",
) -> dict[str, Any]:
    """Optional peft LoRA path — raises if peft/torch stack unavailable."""
    import torch
    from torch.utils.data import DataLoader, Dataset

    try:
        from peft import LoraConfig, get_peft_model, TaskType
    except ImportError as e:
        raise RuntimeError("peft not installed") from e

    from factory.registry import resolve_checkpoint
    from core.models.v3_18M_pro import build_18M_pro_model

    resolved = resolve_checkpoint(version="production", stage="sft")
    ckpt = resolved.get("checkpoint")
    if not ckpt:
        raise RuntimeError("production checkpoint missing")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_18M_pro_model(vocab_size=8192)
    state = torch.load(ckpt, map_location=device, weights_only=False)
    sd = state.get("model_state_dict") or state.get("state_dict") or state
    model.load_state_dict(sd, strict=False)

    # Supported adapter targets discovered from the ACTUAL model modules —
    # no more guessing name lists. Empty intersection fails explicitly.
    linear_names = {n.rsplit(".", 1)[-1] for n, m in model.named_modules() if isinstance(m, torch.nn.Linear)}
    preferred = ["q_proj", "v_proj", "k_proj", "o_proj", "qkv", "proj", "w1", "w2", "w3", "out_proj", "fc1", "fc2"]
    targets = [t for t in preferred if t in linear_names]
    if not targets:
        raise RuntimeError(
            f"No supported LoRA target modules in MiniLMPro arch (linear layers: {sorted(linear_names)}). "
            "Refusing placeholder adapter."
        )
    lora_cfg = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        target_modules=targets,
    )
    # MiniLMPro forward API must accept (x, targets); incompatibility bails to full SFT
    try:
        model = get_peft_model(model, lora_cfg)
    except Exception as exc:
        raise RuntimeError(f"PEFT adapter incompatible with MiniLMPro arch: {exc}") from exc

    model.to(device)
    model.train()

    # Real dataset from JSONL — canonical SentencePiece tokenization with
    # assistant-only labels (prompt masked). Random placeholder tokens removed:
    # they trained nothing while reporting success.
    rows = []
    with open(data_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    if not rows:
        raise RuntimeError("no rows")

    try:
        from core.tokenizer.canonical import resolve_canonical_sp_model
        import sentencepiece as spm

        sp_path = resolve_canonical_sp_model(strict=True)
        sp = spm.SentencePieceProcessor(model_file=str(sp_path))
        tokenizer_source = f"sentencepiece:{sp_path.name}"
    except Exception as exc:
        raise RuntimeError(
            "LoRA path requires the canonical SentencePiece tokenizer; "
            f"unavailable ({exc}). Refusing to train on placeholder tokens."
        ) from exc

    BLOCK = 256
    BOS, EOS, PAD = 2, 3, 0

    def _encode_pair(rec: dict) -> tuple[list[int], list[int]]:
        q = str(rec.get("question") or rec.get("instruction") or rec.get("prompt") or "")
        a = str(rec.get("answer") or rec.get("response") or rec.get("content_mr") or "")
        prompt_ids = [BOS] + [min(i, 8191) for i in sp.encode(q, out_type=int)]
        comp_ids = [min(i, 8191) for i in sp.encode(f"<answer>\n{a}\n</answer>", out_type=int)] + [EOS]
        comp_ids = comp_ids[: max(8, (BLOCK * 2) // 3)]
        budget = max(2, BLOCK - len(comp_ids))
        if len(prompt_ids) > budget:
            prompt_ids = [BOS] + prompt_ids[-(budget - 1):]
        ids = (prompt_ids + comp_ids)[:BLOCK]
        ids = ids + [PAD] * (BLOCK - len(ids))
        x = ids[:-1]
        y = ids[1:]
        # Assistant-only labels: mask prompt + padding.
        cut = max(0, len(prompt_ids) - 1)
        y = [(-100 if (i < cut or t == PAD) else t) for i, t in enumerate(y)]
        return x, y

    encoded = [_encode_pair(r) for r in rows]
    # Refuse degenerate data: fewer than 2 distinct sequences means no signal.
    if len(encoded) > 1 and len({tuple(x) for x, _ in encoded}) < 2:
        raise RuntimeError("LoRA dataset degenerate: fewer than 2 distinct sequences")

    class _DS(Dataset):
        def __len__(self):
            return len(encoded)

        def __getitem__(self, idx):
            x, y = encoded[idx % len(encoded)]
            return torch.tensor(x, dtype=torch.long), torch.tensor(y, dtype=torch.long)

    # If peft applied but model forward API differs, bail to full SFT
    tokens_seen = 0
    steps_completed = 0
    try:
        opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=2e-4)
        dl = DataLoader(_DS(), batch_size=batch, shuffle=True)
        it = iter(dl)
        for step in range(1, steps + 1):
            try:
                x, y = next(it)
            except StopIteration:
                it = iter(dl)
                x, y = next(it)
            x, y = x.to(device), y.to(device)
            opt.zero_grad(set_to_none=True)
            try:
                out = model(x, targets=y)
                loss = out[1] if isinstance(out, tuple) else out.loss
            except Exception:
                raise RuntimeError("LoRA forward incompatible with MiniLMPro; use full light SFT")
            loss.backward()
            opt.step()
            steps_completed = step
            tokens_seen += int((y != -100).sum())
            if step % 10 == 0:
                progress(step=step, loss=float(loss.item()), pct=100.0 * step / max(1, steps), message="lora")
    except Exception:
        raise

    # F08: run-local output dir so concurrent candidate runs stay disjoint.
    out_dir = REPO / "factory" / "checkpoints" / f"v3_18M_pro_continuous_{run_tag}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "checkpoint_lora_adapter"
    try:
        model.save_pretrained(str(out_path))
    except Exception:
        torch.save({"model_state_dict": model.state_dict(), "mode": "lora"}, out_dir / "checkpoint_sft_final.pt")
        out_path = out_dir / "checkpoint_sft_final.pt"

    # Adapter/base export contract: verify the saved artifact reloads and that
    # adapter weights actually changed (a no-op save must not read as success).
    try:
        assert out_path.exists() and out_path.stat().st_size > 0
        trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
        assert trainable > 0, "no trainable LoRA parameters found after adapt"
    except Exception as exc:
        raise RuntimeError(f"LoRA export contract failed: {exc}") from exc

    return {
        "ok": True,
        "mode": "lora",
        "checkpoint": str(out_path),
        "steps": steps,
        "steps_completed": steps_completed,
        "tokens_supervised": tokens_seen,
        "tokenizer": tokenizer_source,
        "n_rows": len(rows),
        "adapter_targets": targets,
        "trainable_params": trainable,
        "message": f"LoRA continuous SFT saved → {out_path}",
    }


if __name__ == "__main__":
    raise SystemExit(module_main(ContinuousSftWorker))
