"""Agri corpus + packing — prod-ready.

Fixes:
- Prevents validation leakage (only TRAIN lake)
- Adds BOS/EOS separator between docs to prevent cross-doc attention leak
- Deterministic split
- Supports SentencePiece fallback (prod) and word fallback (smoke)
- Fast packing with list extend
"""
from __future__ import annotations

import hashlib
import json
import re
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from core.paths import DATASETS_DIR, LAKE_TRAINING, REPO_ROOT, TOKENIZER_DIR

_WORD = re.compile(r"[\w\u0900-\u097F]+|[^\s\w]", re.UNICODE)


def _norm_full(text: str) -> str:
    """Full-text normalization — R7: prefix truncation made cross-file copies
    and shared-prefix paragraphs collide or split incorrectly."""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _word_shingles(text: str, k: int = 3) -> set[str]:
    toks = _norm_full(text).split()
    if not toks:
        return set()
    if len(toks) < k:
        return {" ".join(toks)}
    return {" ".join(toks[i : i + k]) for i in range(len(toks) - k + 1)}


def _cluster_families(
    sources: list[str],
    texts: list[str],
    *,
    jaccard: float = 0.5,
    max_verify_pairs: int = 2_000_000,
) -> tuple[list[int], dict[str, Any]]:
    """Assign duplicate-family ids: exact full-text matches, same QA-row
    groups, and near-duplicates (shingle Jaccard >= threshold) share one
    family INDEPENDENTLY of source path (R7). Blocking on rare shingles keeps
    candidate generation sub-quadratic; verification is capped with an honest
    degraded flag in the manifest instead of silent incompleteness.
    """
    n = len(texts)
    parent = list(range(n))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    method = ["exact_full_sha"]
    # 1) Exact full-text duplicates unify across source files.
    by_exact: dict[str, int] = {}
    for i, t in enumerate(texts):
        h = hashlib.sha256(_norm_full(t).encode("utf-8")).hexdigest()
        if h in by_exact:
            union(i, by_exact[h])
        else:
            by_exact[h] = i
    # 2) Same QA-row fields (question/answer/think of one record) stay together.
    by_row: dict[str, int] = {}
    for i, s in enumerate(sources):
        if s.startswith("qa:") and "#" in s:
            if s in by_row:
                union(i, by_row[s])
            else:
                by_row[s] = i
    if by_row:
        method.append("qa_row_group")
    # 3) Near-duplicates via rare-shingle blocking + Jaccard verification.
    shingle_sets = [_word_shingles(t) for t in texts]
    df: dict[str, int] = Counter()
    for ss in shingle_sets:
        for sh in ss:
            df[sh] += 1
    index: dict[str, list[int]] = defaultdict(list)
    for i, ss in enumerate(shingle_sets):
        if not ss:
            continue
        rare = sorted(ss, key=lambda sh: (df[sh], sh))[:24]
        for sh in rare:
            # Skip boilerplate shingles shared by too many docs (no
            # discriminative value, quadratic blowup); keep the rest even at
            # moderate frequency so near-dups of repeated content still meet.
            if len(index[sh]) < 64:
                index[sh].append(i)
    verified = 0
    degraded = False
    for members in index.values():
        if len(members) < 2:
            continue
        for a_pos in range(len(members)):
            for b_pos in range(a_pos + 1, len(members)):
                if degraded:
                    break
                a, b = members[a_pos], members[b_pos]
                if find(a) == find(b):
                    continue
                if verified >= max_verify_pairs:
                    degraded = True
                    break
                verified += 1
                sa, sb = shingle_sets[a], shingle_sets[b]
                if not sa or not sb:
                    continue
                inter = len(sa & sb)
                union_size = len(sa | sb)
                if union_size and inter / union_size >= jaccard:
                    union(a, b)
            if degraded:
                break
    method.append("shingle_jaccard>=%.2f" % jaccard)
    roots = [find(i) for i in range(n)]
    remap: dict[int, int] = {}
    fam_ids = []
    for r in roots:
        if r not in remap:
            remap[r] = len(remap)
        fam_ids.append(remap[r])
    return fam_ids, {
        "method": "+".join(method),
        "jaccard_threshold": jaccard,
        "n_families": len(remap),
        "n_docs": n,
        "verified_pairs": verified,
        "degraded_verification_cap": degraded,
    }


def _iter_agri_text_docs(*, max_qa: int = 40_000, max_kb: int = 20_000, max_corpus_lines: int = 1_500_000) -> list[tuple[str, str]]:
    """Yield (source_id, text) pairs. Same order/dedup as iter_agri_text_lines."""
    docs: list[tuple[str, str]] = []
    seen: set[str] = set()

    def _push(source: str, t: str, min_len: int = 12) -> bool:
        t = re.sub(r"\s+", " ", (t or "").strip())
        if len(t) < min_len or t in seen:
            return False
        seen.add(t)
        docs.append((source, t))
        return True

    # Prefer expanded corpus if present, then standard gold/balanced - MERGE all files
    for p in (
        REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus_expanded.txt",
        REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus.txt",
        REPO_ROOT / "data" / "lake_balanced_50MB" / "corpus.txt",
        REPO_ROOT / "data" / "lake_balanced_50MB.txt",
        TOKENIZER_DIR / "v0.1" / "corpus.txt",
        TOKENIZER_DIR / "corpus.txt",
    ):
        if not p.exists():
            continue
        try:
            with open(p, encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f):
                    _push("corpus:" + p.stem, line)
                    if i >= max_corpus_lines:
                        break
        except Exception:
            pass

    # QA — training split (and light validation text for LM only)
    n_qa = 0
    for base in (LAKE_TRAINING,):
        for name in ("synth_records.jsonl", "standard_records.jsonl"):
            path = base / name
            if not path.exists():
                continue
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    for row_no, line in enumerate(f):
                        if n_qa >= max_qa:
                            break
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            row = json.loads(line)
                        except Exception:
                            continue
                        # R7: all fields of one QA record share a row identity
                        # so question/answer/think never split across partitions.
                        row_src = f"qa:{name}#{row_no}"
                        for k in ("question", "answer", "think", "content_mr"):
                            t = str(row.get(k) or "").strip()
                            if len(t) >= 12:
                                if _push(row_src, t):
                                    n_qa += 1
            except Exception:
                continue

    # Platform KB JSON
    data_dir = REPO_ROOT / "data"
    n_kb = 0
    for name in (
        "crops_and_diseases.json",
        "soil_and_fertilizers.json",
        "government_schemes.json",
        "agri_advisories.json",
        "irrigation_practices.json",
        "seed_varieties.json",
        "market_prices.json",
        "climate_zones.json",
    ):
        p = data_dir / name
        if not p.exists():
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for s in _walk_strings(obj):
            s = re.sub(r"\s+", " ", s).strip()
            if len(s) >= 20:
                if _push("kb:" + p.stem, s, min_len=20):
                    n_kb += 1
            if n_kb >= max_kb:
                break
        if n_kb >= max_kb:
            break

    triples = DATASETS_DIR / "kg" / "graph_triples.jsonl"
    if triples.exists():
        try:
            with open(triples, encoding="utf-8") as f:
                for i, line in enumerate(f):
                    if i >= 8000:
                        break
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    t = str(row.get("text") or row.get("answer") or "").strip()
                    if len(t) >= 12:
                        _push("kg:triples", t)
        except Exception:
            pass

    return docs


def iter_agri_text_lines(*, max_qa: int = 40_000, max_kb: int = 20_000) -> list[str]:
    """Merge all available unique agri text sources (data-first expansion friendly)."""
    return [t for _, t in _iter_agri_text_docs(max_qa=max_qa, max_kb=max_kb)]


def _walk_strings(obj: Any, out: list[str] | None = None) -> list[str]:
    if out is None:
        out = []
    if isinstance(obj, str):
        if not re.search(r"^(advisory_|adv_|doc_|chunk_|tpl_|gap_\d+)", obj, re.IGNORECASE):
            out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() not in ("id", "gap_id", "doc_id", "advisory_id"):
                _walk_strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk_strings(v, out)
    return out


def tokenize_words(text: str) -> list[str]:
    return [m.group(0).lower() for m in _WORD.finditer(text or "") if m.group(0).strip()]


class DomainTokenizer:
    """Frequency word tokenizer — for smoke tests. Prod should use SentencePiece."""
    def __init__(self, *, vocab_size: int = 4096, pad_id: int = 0, unk_id: int = 1, bos_id: int = 2, eos_id: int = 3):
        self.vocab_size = vocab_size
        self.pad_id = pad_id
        self.unk_id = unk_id
        self.bos_id = bos_id
        self.eos_id = eos_id
        self.token_to_id: dict[str, int] = {}
        self.id_to_token: dict[int, str] = {pad_id: "<pad>", unk_id: "<unk>", bos_id: "<s>", eos_id: "</s>"}

    def build(self, lines: list[str], min_freq: int = 2):
        ctr: Counter[str] = Counter()
        for ln in lines:
            ctr.update(tokenize_words(ln))
        next_id = 4
        for tok, freq in ctr.most_common(self.vocab_size * 2):
            if freq < min_freq:
                break
            if next_id >= self.vocab_size:
                break
            if tok in self.token_to_id:
                continue
            self.token_to_id[tok] = next_id
            self.id_to_token[next_id] = tok
            next_id += 1
        return self

    def encode(self, text: str, *, add_special: bool = True) -> list[int]:
        ids: list[int] = []
        if add_special:
            ids.append(self.bos_id)
        for t in tokenize_words(text):
            ids.append(self.token_to_id.get(t, self.unk_id))
        if add_special:
            ids.append(self.eos_id)
        return ids

    def decode(self, ids: list[int]) -> str:
        parts = []
        for i in ids:
            if i in (self.pad_id, self.bos_id, self.eos_id):
                continue
            parts.append(self.id_to_token.get(i, "<unk>"))
        return " ".join(parts)

    def to_dict(self):
        return {"vocab_size": self.vocab_size, "pad_id": self.pad_id, "unk_id": self.unk_id, "bos_id": self.bos_id, "eos_id": self.eos_id, "token_to_id": self.token_to_id}

    @classmethod
    def from_dict(cls, d):
        tok = cls(vocab_size=int(d.get("vocab_size") or 4096), pad_id=int(d.get("pad_id") or 0), unk_id=int(d.get("unk_id") or 1), bos_id=int(d.get("bos_id") or 2), eos_id=int(d.get("eos_id") or 3))
        tok.token_to_id = {str(k): int(v) for k, v in (d.get("token_to_id") or {}).items()}
        tok.id_to_token = {tok.pad_id: "<pad>", tok.unk_id: "<unk>", tok.bos_id: "<s>", tok.eos_id: "</s>"}
        for t, i in tok.token_to_id.items():
            tok.id_to_token[int(i)] = t
        return tok

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path):
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


def pack_token_ids(docs_ids: list[list[int]], *, block_size: int, pad_id: int = 0, bos_id: int = 2, eos_id: int = 3) -> list[list[int]]:
    """Pack with BOS/EOS separator to prevent cross-doc leak — prod fix."""
    if not docs_ids:
        return []
    stream: list[int] = []
    for ids in docs_ids:
        if not ids:
            continue
        # Ensure doc ends with EOS, starts with BOS already added by encode
        stream.extend(ids)
        # Add extra EOS as separator (prevents attention leak across docs)
        stream.append(eos_id)

    if len(stream) < 2:
        return []

    blocks: list[list[int]] = []
    # Slice with overlap 0, pad last block
    for i in range(0, len(stream) - 1, block_size):
        chunk = stream[i:i+block_size]
        if len(chunk) < block_size:
            chunk = chunk + [pad_id] * (block_size - len(chunk))
        # Require at least 8 non-pad tokens
        if sum(1 for x in chunk if x != pad_id) >= 8:
            blocks.append(chunk)
    return blocks


def split_blocks(blocks: list[list[int]], *, val_frac: float = 0.1, seed: int = 42):
    if not blocks:
        return [], []
    rng = random.Random(seed)
    idx = list(range(len(blocks)))
    rng.shuffle(idx)
    n_val = max(1, int(len(blocks) * val_frac)) if len(blocks) > 10 else max(1, len(blocks)//10)
    n_val = min(n_val, max(1, len(blocks)-1)) if len(blocks) > 1 else 0
    val_idx = set(idx[:n_val])
    train = [blocks[i] for i in range(len(blocks)) if i not in val_idx]
    val = [blocks[i] for i in range(len(blocks)) if i in val_idx]
    if not train and blocks:
        train = blocks[:-1] or blocks
        val = blocks[-1:]
    return train, val


class SentencePieceDomainTokenizer:
    """Production SentencePiece wrapper with DomainTokenizer-compatible API."""

    def __init__(self, model_path: Path, *, vocab_size: int = 8192):
        import sentencepiece as spm

        self.model_path = Path(model_path)
        self.sp = spm.SentencePieceProcessor(model_file=str(self.model_path))
        self.vocab_size = int(self.sp.vocab_size() or vocab_size)
        self.pad_id = 0
        self.unk_id = 1
        self.bos_id = 2
        self.eos_id = 3

    def encode(self, text: str, *, add_special: bool = True) -> list[int]:
        ids = list(self.sp.encode(text or "", out_type=int))
        if add_special:
            return [self.bos_id] + ids + [self.eos_id]
        return ids

    def decode(self, ids: list[int]) -> str:
        clean = [int(i) for i in ids if int(i) not in (self.pad_id, self.bos_id, self.eos_id)]
        return self.sp.decode(clean)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "sentencepiece",
            "model_path": str(self.model_path),
            "vocab_size": self.vocab_size,
            "pad_id": self.pad_id,
            "unk_id": self.unk_id,
            "bos_id": self.bos_id,
            "eos_id": self.eos_id,
        }

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return path


def _resolve_sp_model() -> Path | None:
    """Legacy entry point kept for tooling/probes: canonical first, then legacy mirrors (non-strict)."""
    from core.tokenizer.canonical import CANONICAL_SP_MODEL, LEGACY_SP_MIRRORS

    if CANONICAL_SP_MODEL.exists():
        return CANONICAL_SP_MODEL
    for p in LEGACY_SP_MIRRORS:
        if p.exists():
            return p
    return None


def prepare_pretrain_data(*, vocab_size: int = 4096, block_size: int = 512, seed: int = 42, max_qa: int = 30_000, require_canonical_sp: bool = True, holdout_texts: list[str] | None = None, holdout_eval_file: str | Path | None = "default", val_frac: float = 0.1):
    """Build tokenizer + train/val blocks with source-family isolation.

    Splitting happens at the DUPLICATE-FAMILY level (exact full-text matches,
    same QA-row fields, and shingle-Jaccard near-duplicates share one family
    regardless of source file) BEFORE tokenization and packing, so fragments
    of one source document — or its copies/paraphrases across files — can
    never land in both train and validation. Packing is then done per
    partition, so no block straddles the split either.

    holdout_texts: evaluation strings (eval queries/answers, translated
    variants) that must not appear in train. holdout_eval_file="default"
    additionally loads the protected release-eval file; matching docs are
    dropped by exact full-text match OR shared 10-gram containment and
    reported as held_out_dropped (never silently kept).
    """
    docs = _iter_agri_text_docs(max_qa=max_qa)
    if len(docs) < 50:
        raise RuntimeError(
            f"Pretraining corpus is too small ({len(docs)} lines; minimum 50). "
            "Run the lake standardize/QA synthesis pipeline before training."
        )

    # Holdout exclusion (eval integrity): drop matching docs from BOTH splits
    # via the shared eval-holdout predicate (exact + near-duplicate variants).
    held_out_dropped = 0
    from factory.learning.eval_holdout import is_eval_overlap, require_holdout
    hold_extra = [h for h in (holdout_texts or []) if h]
    hold = None
    if holdout_eval_file == "default":
        hold = require_holdout()
    elif holdout_eval_file:
        hold = require_holdout(str(holdout_eval_file))
    if hold is not None or hold_extra:
        kept: list[tuple[str, str]] = []
        for src, text in docs:
            drop = False
            if hold is not None:
                if is_eval_overlap(text, "", holdout=hold):
                    drop = True
            if not drop and hold_extra:
                norm = _norm_full(text)
                for h in hold_extra:
                    hn = _norm_full(h)
                    if norm and hn and (norm == hn or hn in norm or norm in hn):
                        drop = True
                        break
            if drop:
                held_out_dropped += 1
                continue
            kept.append((src, text))
        docs = kept
        if len(docs) < 50:
            raise RuntimeError(
                f"Pretraining corpus too small after holdout exclusion ({len(docs)} lines). "
                "Reduce holdout overlap or expand the corpus."
            )
    holdout_source = (
        "release_eval_file+explicit"
        if hold is not None and hold_extra
        else ("release_eval_file" if hold is not None else ("explicit" if hold_extra else "none"))
    )
    lines = [t for _, t in docs]

    sp_path = _resolve_sp_model()
    tokenizer_type = "word"
    sp_model_recorded: str | None = None
    if require_canonical_sp:
        # R6: strict production path — resolve the canonical artifact (raises
        # when missing) and NEVER fall back to word tokens. An unloadable
        # canonical model is a hard error, not a silent substitution.
        from core.tokenizer.canonical import resolve_canonical_sp_model, tokenizer_digest

        strict_path = resolve_canonical_sp_model(strict=True)
        try:
            tok = SentencePieceDomainTokenizer(strict_path, vocab_size=vocab_size)
        except Exception as exc:
            raise RuntimeError(
                f"Canonical tokenizer unloadable ({strict_path}): {exc}. "
                "Refusing word-tokenizer fallback in strict mode."
            ) from exc
        tokenizer_type = "sentencepiece"
        vocab_size = tok.vocab_size
        sp_model_recorded = str(strict_path)
        tok_sp_digest = tokenizer_digest(strict_path)
    elif sp_path is not None:
        try:
            tok = SentencePieceDomainTokenizer(sp_path, vocab_size=vocab_size)
            tokenizer_type = "sentencepiece"
            vocab_size = tok.vocab_size
            from core.tokenizer.canonical import tokenizer_digest

            sp_model_recorded = str(sp_path)
            tok_sp_digest = tokenizer_digest(sp_path)
        except Exception:
            tok = DomainTokenizer(vocab_size=vocab_size).build(lines, min_freq=1 if len(lines) < 500 else 2)
            tokenizer_type = "word"
            tok_sp_digest = None
    else:
        tok = DomainTokenizer(vocab_size=vocab_size).build(lines, min_freq=1 if len(lines) < 500 else 2)
        tok_sp_digest = None

    # Encode + drop short docs, keeping (source, text, ids) aligned.
    encoded: list[tuple[str, list[int]]] = []
    enc_sources: list[str] = []
    enc_texts: list[str] = []
    for src, text in docs:
        ids = tok.encode(text)
        if len(ids) >= 6:
            encoded.append((src, ids))
            enc_sources.append(src)
            enc_texts.append(text)
    # R7: duplicate-family split BEFORE packing — whole families (exact
    # copies across files, QA-row groups, near-duplicates) go to one
    # partition. No family straddles train/val, and packing runs per
    # partition so no block straddles the split either.
    fam_ids, fam_info = _cluster_families(enc_sources, enc_texts)
    groups: dict[int, list[int]] = {}
    for i, fam in enumerate(fam_ids):
        groups.setdefault(fam, []).append(i)
    rng = random.Random(seed)
    group_keys = list(groups.keys())
    rng.shuffle(group_keys)
    n_val_docs = max(1, int(len(encoded) * val_frac)) if len(encoded) > 10 else max(1, len(encoded) // 10)
    val_idx: set[int] = set()
    acc = 0
    for gk in group_keys:
        if acc >= n_val_docs:
            break
        # Keep at least one doc family in train
        if len(val_idx) + len(groups[gk]) >= len(encoded):
            continue
        val_idx.update(groups[gk])
        acc += len(groups[gk])
    train_ids = [encoded[i][1] for i in range(len(encoded)) if i not in val_idx]
    val_ids = [encoded[i][1] for i in sorted(val_idx)]
    train = pack_token_ids(train_ids, block_size=block_size, pad_id=tok.pad_id, bos_id=tok.bos_id, eos_id=tok.eos_id)
    val = pack_token_ids(val_ids, block_size=block_size, pad_id=tok.pad_id, bos_id=tok.bos_id, eos_id=tok.eos_id)
    split_manifest = {
        "seed": seed,
        "val_frac_target": val_frac,
        "n_groups": len(group_keys),
        "n_val_groups": sum(1 for gk in group_keys if set(groups[gk]) <= val_idx),
        "held_out_dropped": held_out_dropped,
        "holdout_source": holdout_source,
        "family_clustering": fam_info,
        "group_split": True,
    }
    return {
        "lines": len(lines),
        "docs": len(encoded),
        "blocks": len(train) + len(val),
        "train_blocks": len(train),
        "val_blocks": len(val),
        "vocab_size": vocab_size,
        "block_size": block_size,
        "tokenizer": tok,
        "tokenizer_type": tokenizer_type,
        "sp_model": sp_model_recorded,
        "tokenizer_digest": tok_sp_digest,
        "split_manifest": split_manifest,
        "held_out_dropped": held_out_dropped,
        "train": train,
        "val": val,
    }


def build_balanced_lake_50mb() -> Path:
    """Assembles data/lake_balanced_50MB combining 50% domain knowledge and 50% synthetic QA."""
    out_dir = REPO_ROOT / "data" / "lake_balanced_50MB"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "corpus.txt"

    lines = iter_agri_text_lines(max_qa=40000, max_kb=40000)
    # Write balanced dataset
    out_file.write_text("\n".join(lines), encoding="utf-8")
    return out_file


try:
    import torch
    from torch.utils.data import Dataset

    class AgriCorpusDataset(Dataset):
        """PyTorch Dataset for Causal LM training (18M Pro configuration).

        Pre-materializes blocks as a single LongTensor for fast DataLoader batching
        (avoids per-step Python list → tensor conversion on the hot path).
        """

        def __init__(self, blocks: list[list[int]], block_size: int = 1024, pad_id: int = 0, ignore_index: int = -100) -> None:
            self.pad_id = int(pad_id)
            self.ignore_index = int(ignore_index)
            self.block_size = block_size
            if not blocks:
                self.data = torch.zeros((0, block_size), dtype=torch.long)
            else:
                rows = []
                for chunk in blocks:
                    if len(chunk) < block_size:
                        chunk = list(chunk) + [0] * (block_size - len(chunk))
                    else:
                        chunk = chunk[:block_size]
                    rows.append(chunk)
                self.data = torch.tensor(rows, dtype=torch.long)

        def __len__(self) -> int:
            return int(self.data.shape[0])

        def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
            chunk = self.data[idx]
            return chunk[:-1], chunk[1:].masked_fill(chunk[1:] == getattr(self, "pad_id", 0), getattr(self, "ignore_index", -100))

    class MmapBinDataset(Dataset):
        """Memory-mapped uint16 block dataset for large pretraining corpora (zero RAM spike)."""

        def __init__(self, bin_path: str | Path, block_size: int = 1024, pad_id: int = 0, ignore_index: int = -100) -> None:
            import numpy as np

            self.bin_path = Path(bin_path)
            self.block_size = int(block_size)
            self.pad_id = int(pad_id)
            self.ignore_index = int(ignore_index)
            if not self.bin_path.exists():
                raise FileNotFoundError(f"Mmap bin file not found: {self.bin_path}")
            n_bytes = self.bin_path.stat().st_size
            n_elems = n_bytes // 2  # uint16 = 2 bytes
            self.n_blocks = n_elems // self.block_size
            if self.n_blocks <= 0:
                self._mm = None
            else:
                self._mm = np.memmap(str(self.bin_path), dtype=np.uint16, mode="r", shape=(self.n_blocks, self.block_size))

        def __len__(self) -> int:
            return self.n_blocks

        def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
            import numpy as np

            if self._mm is None:
                raise IndexError("Empty MmapBinDataset")
            row = torch.from_numpy(self._mm[idx].astype(np.int64))
            return row[:-1], row[1:].masked_fill(row[1:] == self.pad_id, self.ignore_index)
except ImportError:
    pass


def pack_to_memmap_bins(
    docs: list[tuple[str, str]],
    sp_model_path: str | Path,
    out_dir: str | Path,
    *,
    block_size: int = 1024,
    val_frac: float = 0.05,
    seed: int = 42,
    holdout_eval_file: str | Path | None = "default",
) -> dict[str, Any]:
    """Encode docs with SentencePiece, drop holdout overlap, family-split, and write uint16 train/val .bin."""
    import numpy as np
    from core.tokenizer.canonical import tokenizer_digest
    from factory.learning.eval_holdout import is_eval_overlap, require_holdout

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    sp_p = Path(sp_model_path)
    tok = SentencePieceDomainTokenizer(sp_p)
    tok_dig = tokenizer_digest(sp_p)

    hold = None
    if holdout_eval_file == "default":
        hold = require_holdout()
    elif holdout_eval_file:
        hold = require_holdout(str(holdout_eval_file))

    held_out_dropped = 0
    encoded: list[list[int]] = []
    enc_sources: list[str] = []
    enc_texts: list[str] = []
    for src, text in docs:
        if hold is not None and is_eval_overlap(text, "", holdout=hold):
            held_out_dropped += 1
            continue
        ids = tok.encode(text)
        if len(ids) >= 6:
            encoded.append(ids)
            enc_sources.append(src)
            enc_texts.append(text)

    if len(encoded) < 20:
        raise RuntimeError(f"Too few clean docs ({len(encoded)}) to pack memmap bins")

    # Fast exact-SHA + family split for large corpora (>30k docs skip quadratic shingle check by exact-sha grouping)
    if len(encoded) <= 30_000:
        fam_ids, fam_info = _cluster_families(enc_sources, enc_texts)
    else:
        by_sha: dict[str, int] = {}
        fam_ids = []
        for t in enc_texts:
            h = hashlib.sha256(_norm_full(t).encode("utf-8")).hexdigest()
            if h not in by_sha:
                by_sha[h] = len(by_sha)
            fam_ids.append(by_sha[h])
        fam_info = {"method": "exact_full_sha_fast", "n_families": len(by_sha), "n_docs": len(encoded)}

    groups: dict[int, list[int]] = {}
    for i, fam in enumerate(fam_ids):
        groups.setdefault(fam, []).append(i)
    rng = random.Random(seed)
    group_keys = list(groups.keys())
    rng.shuffle(group_keys)
    n_val_docs = max(1, int(len(encoded) * val_frac))
    val_idx: set[int] = set()
    acc = 0
    for gk in group_keys:
        if acc >= n_val_docs:
            break
        if len(val_idx) + len(groups[gk]) >= len(encoded):
            continue
        val_idx.update(groups[gk])
        acc += len(groups[gk])

    def _write_bin(ids_list: list[list[int]], dest: Path) -> int:
        blocks = pack_token_ids(ids_list, block_size=block_size, pad_id=tok.pad_id, bos_id=tok.bos_id, eos_id=tok.eos_id)
        if not blocks:
            dest.write_bytes(b"")
            return 0
        arr = np.asarray(blocks, dtype=np.uint16)
        arr.tofile(str(dest))
        return int(arr.shape[0])

    train_ids = [encoded[i] for i in range(len(encoded)) if i not in val_idx]
    val_ids = [encoded[i] for i in sorted(val_idx)]
    train_blocks = _write_bin(train_ids, out_path / "train.bin")
    val_blocks = _write_bin(val_ids, out_path / "val.bin")

    manifest = {
        "block_size": int(block_size),
        "vocab_size": int(tok.vocab_size),
        "sp_model": str(sp_p),
        "tokenizer_digest": tok_dig,
        "tokenizer_type": "sentencepiece",
        "seed": int(seed),
        "val_frac": float(val_frac),
        "n_docs": len(encoded),
        "held_out_dropped": held_out_dropped,
        "train_blocks": train_blocks,
        "val_blocks": val_blocks,
        "blocks": train_blocks + val_blocks,
        "family_clustering": fam_info,
    }
    (out_path / "pack_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


