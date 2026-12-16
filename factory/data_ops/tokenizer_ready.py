"""SQ-4: Train 8k Unigram SentencePiece on gold corpus + block packing report."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GOLD_CORPUS = REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus.txt"
OUT_DIR = REPO_ROOT / "core" / "tokenizer" / "v3-8k-gold"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
READY_PATH = REPO_ROOT / "data" / "lake" / "gold" / "TOKENIZER_READY.json"
STATE_PATH = REPO_ROOT / "factory" / "state" / "tokenizer_ready.json"
READINESS_PATH = REPO_ROOT / "factory" / "state" / "data_readiness.json"


def _train_sp(corpus: Path, out_dir: Path, vocab: int = 8192, *, mirror_artifacts: bool = True) -> dict[str, Any]:
    import sentencepiece as spm

    out_dir.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    prefix = out_dir / "tok_8k_unigram"
    t0 = time.time()

    # Prefer a cleaned one-line-per-doc sample file if corpus is huge
    train_input = corpus
    kwargs: dict[str, Any] = {
        "input": str(train_input),
        "model_prefix": str(prefix),
        "vocab_size": vocab,
        "model_type": "unigram",
        "character_coverage": 0.9995,
        "byte_fallback": True,
        "pad_id": 0,
        "unk_id": 1,
        "bos_id": 2,
        "eos_id": 3,
        "hard_vocab_limit": True,
        "num_threads": 4,
        "input_sentence_size": 2_000_000,
        "shuffle_input_sentence": True,
        "max_sentencepiece_length": 16,
        "user_defined_symbols": ["<think>", "</think>", "<answer>", "</answer>", "<|user|>", "<|assistant|>", "<|system|>"],
        "normalization_rule_name": "nmt_nfkc",
    }
    try:
        spm.SentencePieceTrainer.train(**kwargs)
    except RuntimeError:
        kwargs["hard_vocab_limit"] = False
        try:
            spm.SentencePieceTrainer.train(**kwargs)
        except RuntimeError:
            kwargs.pop("user_defined_symbols", None)
            kwargs["vocab_size"] = min(vocab, 8000)
            spm.SentencePieceTrainer.train(**kwargs)

    model_path = Path(str(prefix) + ".model")
    vocab_path = Path(str(prefix) + ".vocab")
    # Mirror to artifacts for mini.workers.tokenizer default path
    art_model = ARTIFACTS_DIR / "tok_8k_unigram.model"
    art_vocab = ARTIFACTS_DIR / "tok_8k_unigram.vocab"
    if mirror_artifacts:
        if model_path.exists():
            art_model.write_bytes(model_path.read_bytes())
        if vocab_path.exists():
            art_vocab.write_bytes(vocab_path.read_bytes())

    sp = spm.SentencePieceProcessor(model_file=str(model_path))
    sample = "सोयाबीनला खत व्यवस्थापन cotton pink bollworm irrigation per acre"
    ids = sp.encode(sample, out_type=int)
    decoded = sp.decode(ids)

    actual_vocab = sp.vocab_size()
    special_ok = all(
        sp.piece_to_id(sym) != sp.unk_id()
        for sym in ("<think>", "</think>", "<answer>", "</answer>", "<|user|>", "<|assistant|>", "<|system|>")
    )
    return {
        "model_path": str(model_path.resolve().relative_to(REPO_ROOT.resolve())) if model_path.resolve().is_relative_to(REPO_ROOT.resolve()) else str(model_path),
        "vocab_path": (str(vocab_path.resolve().relative_to(REPO_ROOT.resolve())) if vocab_path.resolve().is_relative_to(REPO_ROOT.resolve()) else str(vocab_path)) if vocab_path.exists() else None,
        "artifacts_model": str(art_model.relative_to(REPO_ROOT)) if mirror_artifacts else None,
        "vocab_size": actual_vocab,
        "special_tokens_ok": special_ok,
        "train_seconds": round(time.time() - t0, 2),
        "sample_encode_len": len(ids),
        "sample_decode_ok": bool(decoded),
        "sample_ids_head": ids[:16],
    }


def _pack_report(model_path: Path, corpus: Path, block_size: int = 1024, max_lines: int = 50000) -> dict[str, Any]:
    import sentencepiece as spm

    sp = spm.SentencePieceProcessor(model_file=str(model_path))
    pad_id, bos_id, eos_id = 0, 2, 3
    stream: list[int] = []
    n_lines = 0
    n_tokens = 0
    with corpus.open(encoding="utf-8", errors="ignore") as f:
        for line in f:
            t = line.strip()
            if len(t) < 12:
                continue
            ids = sp.encode(t, out_type=int)
            if not ids:
                continue
            stream.append(bos_id)
            stream.extend(ids)
            stream.append(eos_id)
            n_lines += 1
            n_tokens += len(ids) + 2
            if n_lines >= max_lines:
                break

    blocks = 0
    non_pad_ok = 0
    for i in range(0, max(0, len(stream) - 1), block_size):
        chunk = stream[i : i + block_size]
        if len(chunk) < block_size:
            chunk = chunk + [pad_id] * (block_size - len(chunk))
        if sum(1 for x in chunk if x != pad_id) >= 8:
            blocks += 1
            non_pad_ok += 1

    train_blocks = max(0, int(blocks * 0.9))
    val_blocks = max(0, blocks - train_blocks)
    warn = train_blocks < 2000
    return {
        "block_size": block_size,
        "lines_encoded": n_lines,
        "approx_tokens": n_tokens,
        "total_blocks": blocks,
        "train_blocks_est": train_blocks,
        "val_blocks_est": val_blocks,
        "tokens_per_param_18m": round(n_tokens / 18_120_000, 4) if n_tokens else 0,
        "overfit_risk": "HIGH" if train_blocks < 1500 else ("MEDIUM" if train_blocks < 4000 else "LOW"),
        "warning_low_blocks": warn,
        "recommendation": (
            "Expand gold corpus further before full 15k if blocks < 2000"
            if warn
            else "Block count acceptable for careful 15k with early-stop on memorization"
        ),
    }


def run_tokenizer_ready(
    *,
    corpus_path: str | Path | None = None,
    out_dir: str | Path | None = None,
    vocab_size: int = 8192,
    block_size: int = 1024,
    write_state: bool = True,
) -> dict[str, Any]:
    corpus = Path(corpus_path or GOLD_CORPUS).resolve()
    target_dir = (Path(out_dir) if out_dir else OUT_DIR).resolve()
    if not corpus.exists():
        raise FileNotFoundError(f"Gold corpus missing: {corpus}. Run enhance-gold first.")

    train_info = _train_sp(corpus, target_dir, vocab=vocab_size, mirror_artifacts=(target_dir.resolve() == OUT_DIR.resolve()))
    model_path = Path(train_info["model_path"])
    if not model_path.is_absolute():
        model_path = REPO_ROOT / model_path
    pack = _pack_report(model_path, corpus, block_size=block_size)

    report = {
        "timestamp": utc_now(),
        "phase": "SQ-4-tokenizer-ready",
        "corpus": str(corpus.relative_to(REPO_ROOT.resolve())) if corpus.is_relative_to(REPO_ROOT.resolve()) else str(corpus),
        "corpus_mb": round(corpus.stat().st_size / (1024 * 1024), 2),
        "tokenizer": train_info,
        "packing": pack,
        # Unigram may converge below requested 8192 when seed pieces are limited;
        # model embedding remains 8192 from config; SP ids stay within [0, sp_vocab).
        "ready_for_smoke_pretrain": train_info.get("vocab_size", 0) >= 2000 and pack.get("total_blocks", 0) >= 100,
        "ready_for_full_pretrain": (
            train_info.get("vocab_size", 0) >= 2000
            and pack.get("train_blocks_est", 0) >= 1500
            and pack.get("overfit_risk") in ("LOW", "MEDIUM")
        ),
        "note_vocab": (
            f"SP actual vocab={train_info.get('vocab_size')} (requested 8192). "
            "Safe: unused emb rows if model vocab_size=8192; or set model vocab to actual SP size."
        ),
    }
    if write_state:
        atomic_write_json(READY_PATH, report)
        atomic_write_json(STATE_PATH, report)

    # Merge into data_readiness
    readiness = {
        "timestamp": utc_now(),
        "ready_for_model_factory": bool(report["ready_for_full_pretrain"]),
        "ready_for_smoke_pretrain": bool(report["ready_for_smoke_pretrain"]),
        "go_no_go": "GO" if report["ready_for_full_pretrain"] else (
            "SMOKE-OK" if report["ready_for_smoke_pretrain"] else "NO-GO"
        ),
        "tokenizer_ready": str(STATE_PATH.relative_to(REPO_ROOT)),
        "gold_sft": "data/lake/gold/sft_instruct.jsonl",
        "gold_pretrain": "data/lake/gold/pretrain_corpus.txt",
        "sp_model": train_info.get("model_path"),
        "train_blocks_est": pack.get("train_blocks_est"),
        "overfit_risk": pack.get("overfit_risk"),
        "blockers": [
            m
            for cond, m in [
                (not report["ready_for_smoke_pretrain"], "tokenizer or packing not ready for smoke"),
                (pack.get("warning_low_blocks"), pack.get("recommendation")),
            ]
            if cond
        ],
    }
    if write_state:
        atomic_write_json(READINESS_PATH, readiness)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Train SentencePiece Unigram tokenizer on clean gold corpus")
    ap.add_argument("--input", default=None, help="Corpus path (default: pretrain_corpus.txt)")
    ap.add_argument("--out-dir", default=None, help="Output tokenizer dir (default: core/tokenizer/v3-8k-gold)")
    ap.add_argument("--vocab-size", type=int, default=8192)
    ap.add_argument("--block-size", type=int, default=1024)
    ap.add_argument("--no-state", action="store_true", help="Do not overwrite shared TOKENIZER_READY/data_readiness state files")
    args = ap.parse_args(argv)
    rep = run_tokenizer_ready(
        corpus_path=args.input,
        out_dir=args.out_dir,
        vocab_size=args.vocab_size,
        block_size=args.block_size,
        write_state=not args.no_state,
    )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep.get("ready_for_smoke_pretrain") else 1


if __name__ == "__main__":
    raise SystemExit(main())
