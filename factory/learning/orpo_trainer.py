"""RTX 2050 4GB Safe ORPO Preference Alignment Trainer (Phase 3 Self-Learning).

Implements Odds Ratio Preference Optimization (ORPO) natively in PyTorch without keeping a
separate frozen reference model in VRAM. Pairs user corrections/thumbs-up (`chosen`) against
thumbs-down (`rejected`) responses from `feedback.jsonl` and optionally tunes lightweight LoRA
adapters before folding them seamlessly back into `MiniLMPro` (preserving `arch_hash`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F

from core.inference.language_policy import grounded_prompt_ids, resolve_response_language
from core.models.lora_adapters import LoRAConfig, inject_lora_adapters, merge_lora_and_unwrap
from core.models.v3_18M_pro import _arch_fingerprint, build_18M_pro_model
from core.paths import REPO_ROOT
from core.tokenizer.canonical import resolve_canonical_sp_model, tokenizer_digest
from factory.learning.delta import quality_gate_row
from factory.learning.eval_holdout import is_eval_overlap, require_holdout
from factory.learning.feedback import list_feedback
from factory.state import utc_now


def compute_sequence_logprob(logits: torch.Tensor, target_ids: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Compute mean response log-probability (ignoring -100 mask tokens) and SFT NLL loss."""
    log_probs = F.log_softmax(logits.float(), dim=-1)
    mask = target_ids != -100
    safe_targets = target_ids.masked_fill(~mask, 0)
    tok_lp = torch.gather(log_probs, -1, safe_targets.unsqueeze(-1)).squeeze(-1) * mask.float()
    denom = mask.float().sum(dim=-1).clamp(min=1.0)
    mean_lp = tok_lp.sum(dim=-1) / denom
    nll = -(tok_lp.sum(dim=-1) / denom)
    return mean_lp, nll


def orpo_loss(
    chosen_logits: torch.Tensor,
    chosen_targets: torch.Tensor,
    rejected_logits: torch.Tensor,
    rejected_targets: torch.Tensor,
    *,
    beta: float = 0.15,
) -> tuple[torch.Tensor, dict[str, float]]:
    """Compute reference-free ORPO loss = NLL(chosen) - beta * log(sigmoid(log_odds_ratio))."""
    lp_w, nll_w = compute_sequence_logprob(chosen_logits, chosen_targets)
    lp_l, _ = compute_sequence_logprob(rejected_logits, rejected_targets)

    # Numerically stable log-odds: log(P / (1 - P)) = lp - log(1 - exp(lp))
    lp_w_clamped = lp_w.clamp(max=-1e-4)
    lp_l_clamped = lp_l.clamp(max=-1e-4)
    log_odds_w = lp_w_clamped - torch.log1p(-torch.exp(lp_w_clamped).clamp(max=0.9999))
    log_odds_l = lp_l_clamped - torch.log1p(-torch.exp(lp_l_clamped).clamp(max=0.9999))

    log_ratio = log_odds_w - log_odds_l
    or_loss = -F.logsigmoid(log_ratio)
    total = (nll_w + beta * or_loss).mean()

    metrics = {
        "nll_loss": round(float(nll_w.mean().item()), 4),
        "or_loss": round(float(or_loss.mean().item()), 4),
        "total_loss": round(float(total.item()), 4),
        "pref_margin": round(float(log_ratio.mean().item()), 4),
    }
    return total, metrics


def collect_preference_pairs_from_feedback(*, max_pairs: int = 200) -> list[dict[str, str]]:
    """Build holdout-clean (prompt, chosen, rejected, context) tuples from user feedback."""
    holdout = require_holdout()
    rows = list_feedback(limit=5000, unused_only=False)
    pairs: list[dict[str, str]] = []
    seen: set[str] = set()

    for r in rows:
        if r.get("consent_training") is False:
            continue
        q = str(r.get("query") or "").strip()
        ans = str(r.get("answer") or "").strip()
        corr = str(r.get("correction") or "").strip()
        rating = r.get("rating")
        if not (q and ans and corr) or ans == corr:
            continue
        if rating is not None and int(rating) > 2:
            continue
        if is_eval_overlap(q, corr, holdout=holdout):
            continue
        ok, _ = quality_gate_row(q, corr, require_safety_for_chem=True)
        if not ok:
            continue
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        ctx = ""
        try:
            from core.inference.grounded_rag import build_grounded_context

            ctx = build_grounded_context(q, top_k=2, log_gaps=False).get("context_text") or ""
        except Exception:
            pass
        pairs.append({
            "question": q,
            "context": ctx,
            "chosen": corr[:360],
            "rejected": ans[:360],
        })
        if len(pairs) >= max_pairs:
            break
    return pairs


def _encode_pair_sample(
    encode_fn: Any,
    pair: dict[str, str],
    *,
    block_size: int = 384,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
    q = pair["question"]
    ctx = pair.get("context") or ""
    lang = resolve_response_language(q, "auto")

    def _build_xy(resp_text: str) -> tuple[torch.Tensor, torch.Tensor]:
        comp = f"<answer>\n{resp_text}\n</answer>"
        comp_ids = list(encode_fn(comp, add_bos=False)) + [3]
        max_c = max(16, block_size // 2)
        if len(comp_ids) > max_c:
            comp_ids = comp_ids[: max_c - 1] + [3]
        p_budget = max(32, block_size - len(comp_ids))
        prompt_ids = grounded_prompt_ids(encode_fn, q, lang, ctx, budget=p_budget)
        toks = prompt_ids + comp_ids
        if len(toks) < block_size:
            toks = toks + [0] * (block_size - len(toks))
        x = torch.tensor(toks[: block_size - 1], dtype=torch.long)
        y = torch.tensor(toks[1 : block_size], dtype=torch.long)
        y[: max(0, len(prompt_ids) - 1)] = -100
        y[y == 0] = -100
        return x, y

    xw, yw = _build_xy(pair["chosen"])
    xl, yl = _build_xy(pair["rejected"])
    return xw, yw, xl, yl


def run_orpo_alignment(
    *,
    base_ckpt: Path,
    output_ckpt: Path,
    pairs: list[dict[str, str]] | None = None,
    steps: int = 40,
    lr: float = 5e-5,
    beta: float = 0.15,
    block_size: int = 384,
    use_lora: bool = True,
) -> dict[str, Any]:
    """Run memory-bounded ORPO preference alignment over `MiniLMPro` and save merged checkpoint."""
    pref_pairs = pairs if pairs is not None else collect_preference_pairs_from_feedback()
    if not pref_pairs:
        return {
            "status": "SKIPPED_NO_PREFERENCE_PAIRS",
            "pairs_used": 0,
            "checkpoint": str(base_ckpt),
        }

    import sentencepiece as spm

    sp_path = resolve_canonical_sp_model(strict=True)
    sp = spm.SentencePieceProcessor(model_file=str(sp_path))
    tok_digest = tokenizer_digest(sp_path)

    def _enc(text: str, *, add_bos: bool = True) -> list[int]:
        ids = [min(int(i), 8191) for i in sp.encode(text or "", out_type=int)]
        return ([2] if add_bos else []) + ids

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_18M_pro_model(vocab_size=8192, gradient_checkpointing=True).to(device)
    arch_hash = _arch_fingerprint(model)

    state = torch.load(base_ckpt, map_location=device, weights_only=True)
    model.load_state_dict(state.get("model_state_dict", state), strict=True)

    lora_count = 0
    if use_lora:
        lora_count = inject_lora_adapters(model, LoRAConfig(rank=8, alpha=16.0))
        trainable = [p for p in model.parameters() if p.requires_grad]
    else:
        trainable = list(model.parameters())

    model.train()
    opt = torch.optim.AdamW(trainable, lr=lr, weight_decay=0.01)

    encoded = [_encode_pair_sample(_enc, p, block_size=block_size) for p in pref_pairs]
    last_metrics: dict[str, float] = {}
    for step in range(steps):
        xw, yw, xl, yl = encoded[step % len(encoded)]
        xw, yw = xw.unsqueeze(0).to(device), yw.unsqueeze(0).to(device)
        xl, yl = xl.unsqueeze(0).to(device), yl.unsqueeze(0).to(device)

        opt.zero_grad(set_to_none=True)
        logits_w, _ = model(xw)
        logits_l, _ = model(xl)
        loss, last_metrics = orpo_loss(logits_w, yw, logits_l, yl, beta=beta)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(trainable, 1.0)
        opt.step()

    if use_lora and lora_count > 0:
        merge_lora_and_unwrap(model)

    model.eval()
    output_ckpt.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_ckpt.with_suffix(".tmp")
    torch.save({
        "model_state_dict": model.state_dict(),
        "step": int(state.get("step", 0)) + steps,
        "arch_hash": arch_hash,
        "tokenizer_digest": tok_digest,
        "orpo_metrics": last_metrics,
        "orpo_pairs": len(pref_pairs),
        "updated_at": utc_now(),
    }, tmp)
    tmp.replace(output_ckpt)

    return {
        "status": "COMPLETED",
        "pairs_used": len(pref_pairs),
        "steps": steps,
        "lora_layers_merged": lora_count,
        "metrics": last_metrics,
        "checkpoint": str(output_ckpt),
        "arch_hash": arch_hash,
    }
