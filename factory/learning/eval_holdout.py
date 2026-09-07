"""Protected release-evaluation holdout (F16/R7).

The release-eval file (``sft_instruct_gapmix.jsonl``) is EVALUATION data.
Training pipelines — SFT deltas, gold replay, pretraining corpus — must never
ingest its questions, answers, or near-duplicate variants. This module is the
single choke point: exact full-text match OR shared 10-gram containment
counts as overlap (catches verbatim copies and lightly edited paraphrases
without nuking merely topical similarity).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EVAL_FILE = REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_gapmix.jsonl"

NGRAM_N = 10


def normalize(text: str) -> str:
    """Full-text normalization (no prefix truncation — R7 holdout bug class).

    Punctuation is stripped so 'flowering?' and 'flowering' share signatures;
    Devanagari and word characters are preserved.
    """
    t = re.sub(r"[^\w\s\u0900-\u097F]", "", (text or ""), flags=re.UNICODE)
    return re.sub(r"\s+", " ", t.strip().lower())


def _grams(text: str, n: int = NGRAM_N) -> set[str]:
    words = normalize(text).split()
    if len(words) < n:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}


def _iter_eval_texts(path: Path | str = EVAL_FILE) -> Iterable[tuple[str, str]]:
    """Yield (question, answer) pairs from the protected eval file."""
    p = Path(path)
    if not p.exists():
        return
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            q = str(row.get("question") or row.get("query") or row.get("instruction") or "")
            a = str(row.get("answer") or row.get("response") or "")
            if q or a:
                yield q, a


@lru_cache(maxsize=4)
def load_holdout(path: str = str(EVAL_FILE)) -> dict[str, Any]:
    """Build (and cache) the protected-eval signature sets.

    Returns {"exact": set[str], "grams": set[str], "by_word": dict, "n_rows",
    "missing"}. ``by_word`` maps discriminative words to the full eval
    strings containing them, so a paraphrase that embeds (or is embedded in)
    a protected string is caught by substring verification without scanning
    the whole set per candidate.
    """
    exact: set[str] = set()
    grams: set[str] = set()
    by_word: dict[str, list[str]] = {}
    n_rows = 0
    for q, a in _iter_eval_texts(path):
        n_rows += 1
        for text in (q, a):
            norm = normalize(text)
            if not norm:
                continue
            exact.add(norm)
            grams.update(_grams(norm))
    word_df: dict[str, int] = {}
    for norm in exact:
        for w in set(norm.split()):
            word_df[w] = word_df.get(w, 0) + 1
    for norm in exact:
        if len(norm) < 20:
            continue
        for w in set(norm.split()):
            if word_df.get(w, 0) <= 200:
                by_word.setdefault(w, []).append(norm)
    return {
        "exact": exact,
        "grams": grams,
        "by_word": by_word,
        "n_rows": n_rows,
        "missing": n_rows == 0,
    }


def require_holdout(path: str | Path = EVAL_FILE) -> dict[str, Any]:
    """Return the protected holdout or fail closed when it is unavailable.

    Training must not silently treat a missing release-evaluation file as an
    empty holdout.  Callers that are evaluating the holdout itself use the
    explicit ``enforce_eval_holdout=False`` path instead.
    """
    holdout = load_holdout(str(path))
    if holdout.get("missing") or not holdout.get("n_rows"):
        raise RuntimeError(f"protected release-eval holdout is missing or empty: {path}")
    return holdout


def is_eval_overlap(
    question: str, answer: str = "", *, holdout: dict[str, Any] | None = None
) -> bool:
    """True when the (question, answer) pair overlaps protected eval content."""
    hold = holdout if holdout is not None else load_holdout()
    if hold.get("missing"):
        return False
    exact = hold["exact"]
    grams = hold["grams"]
    by_word = hold.get("by_word") or {}
    for text in (question or "", answer or ""):
        norm = normalize(text)
        if not norm:
            continue
        if norm in exact:
            return True
        words = norm.split()
        if len(words) >= NGRAM_N and any(
            " ".join(words[i : i + NGRAM_N]) in grams
            for i in range(len(words) - NGRAM_N + 1)
        ):
            return True
        # Paraphrase embedding: a protected string (or the candidate) fully
        # contained in the other — indexed by discriminative words so short
        # eval strings (which yield no 10-gram) are still caught.
        if len(norm) >= 20:
            seen: set[int] = set()
            for w in sorted(set(words), key=len, reverse=True)[:12]:
                for e in by_word.get(w, []):
                    if id(e) in seen:
                        continue
                    seen.add(id(e))
                    if e in norm or norm in e:
                        return True
    return False


def filter_eval_overlap(
    records: list[dict[str, Any]],
    *,
    qkeys: tuple[str, ...] = ("question", "query", "instruction", "prompt"),
    akeys: tuple[str, ...] = ("answer", "response", "content_mr"),
    holdout: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split records into (kept, dropped_for_eval_overlap)."""
    hold = holdout if holdout is not None else load_holdout()
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for r in records:
        q = next((str(r.get(k) or "") for k in qkeys if r.get(k)), "")
        a = next((str(r.get(k) or "") for k in akeys if r.get(k)), "")
        if q and is_eval_overlap(q, a, holdout=hold):
            dropped.append(r)
        else:
            kept.append(r)
    return kept, dropped
