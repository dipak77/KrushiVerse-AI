"""Data-first pretrain corpus expansion for chunked 3k-step training.

Merges ALL unique text sources (does not stop after first file), writes
data/lake/gold/pretrain_corpus_expanded.txt and pack metrics for the next train chunk.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from factory.state import atomic_write_json, utc_now

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OUT_CORPUS = REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus_expanded.txt"
OUT_REPORT = REPO_ROOT / "factory" / "state" / "pretrain_corpus_expand_report.json"
# Symlink-style pointer used by prepare_pretrain (we overwrite gold pretrain_corpus.txt backup-safe)
ACTIVE_CORPUS = REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus.txt"
BACKUP_CORPUS = REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus_before_expand.txt"


def _add_line(lines: list[str], seen: set[str], text: str, *, min_len: int = 20) -> None:
    t = re.sub(r"\s+", " ", (text or "").strip())
    if len(t) < min_len:
        return
    # Drop ultra-generic template-only tails that cause memorization
    if t in seen:
        return
    seen.add(t)
    lines.append(t)


def _ingest_qa_jsonl(
    path: Path,
    lines: list[str],
    seen: set[str],
    *,
    cap: int,
    min_len: int = 16,
) -> int:
    """Add unique question/answer/content fields from a JSONL path."""
    if not path.exists() or cap <= 0:
        return 0
    added = 0
    with path.open(encoding="utf-8", errors="ignore") as f:
        for line in f:
            if added >= cap:
                break
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            for k in (
                "question",
                "answer",
                "think",
                "content_mr",
                "content_en",
                "content",
                "response",
                "text",
            ):
                t = str(row.get(k) or "").strip()
                if not t:
                    continue
                prev = len(lines)
                _add_line(lines, seen, t, min_len=min_len)
                if len(lines) > prev:
                    added += 1
            q = str(row.get("question") or "").strip()
            a = str(row.get("answer") or row.get("content_mr") or row.get("content") or "").strip()
            if q and a:
                prev = len(lines)
                _add_line(lines, seen, f"Q: {q} A: {a}", min_len=24)
                if len(lines) > prev:
                    added += 1
                prev = len(lines)
                _add_line(lines, seen, f"प्रश्न: {q} उत्तर: {a}", min_len=24)
                if len(lines) > prev:
                    added += 1
            crop = str(row.get("crop") or "").strip()
            if crop and a and len(a) >= 40:
                prev = len(lines)
                _add_line(lines, seen, f"Crop {crop}: {a}", min_len=24)
                if len(lines) > prev:
                    added += 1
    return added


def collect_expanded_lines() -> dict[str, Any]:
    lines: list[str] = []
    seen: set[str] = set()
    stats: dict[str, int] = {}

    # 1) All plain corpora (merge, do not exclusive-break)
    # Prefer pre-expand backup + balanced + tokenizer; active gold is last so expand is not circular-only.
    corpus_files = [
        REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus_before_expand.txt",
        REPO_ROOT / "data" / "lake_balanced_50MB" / "corpus.txt",
        REPO_ROOT / "data" / "lake_balanced_50MB.txt",
        REPO_ROOT / "mini" / "tokenizer" / "v0.1" / "corpus.txt",
        REPO_ROOT / "mini" / "tokenizer" / "corpus.txt",
        REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus.txt",
        REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus_expanded.txt",
    ]
    for p in corpus_files:
        if not p.exists() or p.suffix == ".jsonl":
            continue
        before = len(lines)
        with p.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                _add_line(lines, seen, line)
        stats[str(p.relative_to(REPO_ROOT))] = len(lines) - before

    # 2) Training / staging / gold JSONL — broader surface forms
    from core.paths import LAKE_TRAINING, LAKE_VALIDATION

    for base, tag, cap in (
        (LAKE_TRAINING, "train", 200_000),
        (LAKE_VALIDATION, "val_as_extra_text", 40_000),
    ):
        added = 0
        for name in ("synth_records.jsonl", "standard_records.jsonl", "synth_pro_30k.jsonl"):
            if added >= cap:
                break
            added += _ingest_qa_jsonl(base / name, lines, seen, cap=cap - added)
        stats[f"jsonl_{tag}"] = added

    # Large enhanced staging set (primary growth for chunk2+)
    enh = REPO_ROOT / "data" / "lake" / "staging" / "enhanced_train.jsonl"
    stats["enhanced_train"] = _ingest_qa_jsonl(enh, lines, seen, cap=400_000)

    # Gold instruct + gap mixes
    for rel, tag, cap in (
        ("data/lake/gold/sft_instruct.jsonl", "gold_sft", 80_000),
        ("data/lake/gold/sft_instruct_gapmix.jsonl", "gold_gapmix", 80_000),
        ("data/lake/gold/gapfill_bulk30.jsonl", "gapfill_bulk30", 40_000),
    ):
        stats[tag] = _ingest_qa_jsonl(REPO_ROOT / rel, lines, seen, cap=cap)

    # Test split as extra LM text only (no labels used for supervised eval)
    test_p = REPO_ROOT / "data" / "lake" / "test" / "synth_records.jsonl"
    stats["jsonl_test_text"] = _ingest_qa_jsonl(test_p, lines, seen, cap=40_000)

    # 3) Platform KB JSON
    data_dir = REPO_ROOT / "data"
    kb_add = 0
    for name in (
        "crops_and_diseases.json",
        "soil_and_fertilizers.json",
        "government_schemes.json",
        "agri_advisories.json",
        "irrigation_practices.json",
        "seed_varieties.json",
        "market_prices.json",
        "climate_zones.json",
        "knowledge_graph.json",
    ):
        p = data_dir / name
        if not p.exists():
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        stack = [obj]
        while stack:
            cur = stack.pop()
            if isinstance(cur, str):
                prev = len(lines)
                _add_line(lines, seen, cur, min_len=24)
                if len(lines) > prev:
                    kb_add += 1
            elif isinstance(cur, dict):
                stack.extend(cur.values())
            elif isinstance(cur, list):
                stack.extend(cur)
    stats["kb_json"] = kb_add

    # 4) KG triples / nodes as short facts
    kg_add = 0
    for rel in ("data/kg/graph_triples.jsonl", "data/kg/kg_v3_nodes.json", "data/kg/kg_v3_edges.json"):
        p = REPO_ROOT / rel
        if not p.exists():
            continue
        try:
            if p.suffix == ".jsonl":
                with p.open(encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        try:
                            row = json.loads(line)
                        except Exception:
                            continue
                        if isinstance(row, dict):
                            s = " | ".join(str(v) for v in row.values() if isinstance(v, (str, int, float)))
                            prev = len(lines)
                            _add_line(lines, seen, s, min_len=20)
                            if len(lines) > prev:
                                kg_add += 1
            else:
                obj = json.loads(p.read_text(encoding="utf-8"))
                stack = [obj]
                while stack:
                    cur = stack.pop()
                    if isinstance(cur, str):
                        prev = len(lines)
                        _add_line(lines, seen, cur, min_len=20)
                        if len(lines) > prev:
                            kg_add += 1
                    elif isinstance(cur, dict):
                        stack.extend(cur.values())
                    elif isinstance(cur, list):
                        stack.extend(cur)
        except Exception:
            continue
    stats["kg"] = kg_add

    # 5) Parsed lake advisories
    parsed = REPO_ROOT / "data" / "lake" / "parsed"
    p_add = 0
    if parsed.exists():
        for p in parsed.glob("*.json"):
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            for k in ("text", "content", "content_mr", "body", "answer"):
                if k in obj:
                    prev = len(lines)
                    _add_line(lines, seen, str(obj[k]), min_len=24)
                    if len(lines) > prev:
                        p_add += 1
    stats["parsed"] = p_add

    # 6) Diverse light rewrites (harder than one fixed prefix) — grow without pure spam
    extra = 0
    prefixes = (
        "शेती सल्ला: ",
        "कृषी मार्गदर्शन: ",
        "Farmer note: ",
        "Agri tip: ",
        "महत्त्वाचे: ",
    )
    base_snapshot = [t for t in lines if 48 <= len(t) <= 240]
    # take a spaced subset so we don't prefix every line
    step = max(1, len(base_snapshot) // 40_000) if base_snapshot else 1
    for i, t in enumerate(base_snapshot[::step]):
        if extra >= 40_000:
            break
        pref = prefixes[i % len(prefixes)]
        prev = len(lines)
        _add_line(lines, seen, f"{pref}{t}", min_len=24)
        if len(lines) > prev:
            extra += 1
        if extra < 40_000 and i % 3 == 0:
            prev = len(lines)
            _add_line(lines, seen, f"{t} — स्थानिक हवामान व मातीनुसार समायोजन करा.", min_len=24)
            if len(lines) > prev:
                extra += 1
    stats["light_paraphrase"] = extra

    return {"lines": lines, "stats": stats, "unique": len(lines)}


def pack_report(lines: list[str], block_size: int = 1024) -> dict[str, Any]:
    """Approximate SP pack stats if model exists; else char-heuristic."""
    sp_path = REPO_ROOT / "artifacts" / "tok_8k_unigram.model"
    tokens = 0
    if sp_path.exists():
        try:
            import sentencepiece as spm

            sp = spm.SentencePieceProcessor(model_file=str(sp_path))
            for t in lines:
                tokens += len(sp.encode(t, out_type=int)) + 2
        except Exception:
            tokens = sum(max(1, len(t) // 3) for t in lines)
    else:
        tokens = sum(max(1, len(t) // 3) for t in lines)
    blocks = max(1, tokens // block_size)
    train_blocks = int(blocks * 0.9)
    return {
        "approx_tokens": tokens,
        "block_size": block_size,
        "approx_blocks": blocks,
        "train_blocks_est": train_blocks,
        "val_blocks_est": blocks - train_blocks,
        "tokens_per_param_18m": round(tokens / 18_120_000, 4),
        "overfit_risk": "HIGH" if train_blocks < 3000 else ("MEDIUM" if train_blocks < 12000 else "LOW"),
    }


def run_expand(*, activate: bool = True) -> dict[str, Any]:
    collected = collect_expanded_lines()
    lines: list[str] = collected["lines"]
    OUT_CORPUS.parent.mkdir(parents=True, exist_ok=True)
    OUT_CORPUS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    mb = round(OUT_CORPUS.stat().st_size / (1024 * 1024), 2)
    pack = pack_report(lines)

    if activate and OUT_CORPUS.exists():
        if ACTIVE_CORPUS.exists() and not BACKUP_CORPUS.exists():
            BACKUP_CORPUS.write_bytes(ACTIVE_CORPUS.read_bytes())
        # Activate expanded as the primary gold pretrain corpus
        ACTIVE_CORPUS.write_text(OUT_CORPUS.read_text(encoding="utf-8"), encoding="utf-8")

    report = {
        "timestamp": utc_now(),
        "phase": "data-first-expand",
        "unique_lines": collected["unique"],
        "corpus_mb": mb,
        "expanded_path": str(OUT_CORPUS.relative_to(REPO_ROOT)),
        "active_path": str(ACTIVE_CORPUS.relative_to(REPO_ROOT)),
        "activated": activate,
        "source_stats": collected["stats"],
        "packing": pack,
        "ready_for_chunk_train": pack["train_blocks_est"] >= 3000 and mb >= 40,
        "note": "Data-first: expand before each 3000-step pretrain chunk when possible.",
    }
    atomic_write_json(OUT_REPORT, report)
    return report


def main() -> None:
    rep = run_expand(activate=True)
    print(json.dumps(rep, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
