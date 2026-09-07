"""Canonical tokenizer contract for KrushiVerseAI training and inference.

F01 fix: pretraining, SFT, eval and inference must resolve the SAME tokenizer
artifact. Previously pretraining searched only ``mini/tokenizer/...`` paths
while SFT used ``core/tokenizer/v3-8k-gold/tok_8k_unigram.model``; a miss
silently fell back to a word-level vocabulary, so a later SFT stage could
interpret pretrained embedding rows as different tokens (matching vocab SIZE
does not imply matching token IDS).

Contract:
- ``CANONICAL_SP_MODEL`` is the single source of truth.
- ``resolve_canonical_sp_model(strict=True)`` raises before any optimizer step
  when the artifact is missing.
- ``tokenizer_digest()`` + ``assert_tokenizer_compatible()`` bind checkpoints
  to the exact tokenizer bytes they were trained with.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

CANONICAL_SP_MODEL = REPO_ROOT / "core" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model"

# Legacy mirrors kept for artifact auditing only (read-only inspection, e.g. to
# prove a historical checkpoint used a different tokenizer). Never silently used.
LEGACY_SP_MIRRORS = (
    REPO_ROOT / "mini" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model",
    REPO_ROOT / "mini" / "tokenizer" / "tok_8k_unigram.model",
    REPO_ROOT / "artifacts" / "tok_8k_unigram.model",
)


class TokenizerResolutionError(FileNotFoundError):
    """Raised when the canonical tokenizer artifact cannot be resolved."""


class TokenizerMismatchError(ValueError):
    """Raised when a checkpoint's recorded tokenizer digest differs."""


def resolve_canonical_sp_model(*, strict: bool = True) -> Path | None:
    """Return the canonical SentencePiece model path.

    With strict=True (default, required for production jobs) a missing artifact
    raises TokenizerResolutionError listing every searched location instead of
    falling back to an incompatible word vocabulary.
    """
    if CANONICAL_SP_MODEL.exists():
        return CANONICAL_SP_MODEL
    searched = [str(CANONICAL_SP_MODEL)]
    if not strict:
        for mirror in LEGACY_SP_MIRRORS:
            searched.append(str(mirror))
            if mirror.exists():
                return mirror
        return None
    raise TokenizerResolutionError(
        "Canonical tokenizer missing: "
        + "; ".join(searched)
        + ". Restore core/tokenizer/v3-8k-gold/tok_8k_unigram.model before training."
    )


def tokenizer_digest(path: Path | str | None = None) -> str | None:
    """SHA-256 over the FULL tokenizer artifact bytes (R6: a 2MB prefix hash
    cannot distinguish artifacts that share a header but differ later)."""
    p = Path(path) if path else CANONICAL_SP_MODEL
    if not p.exists():
        return None
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            chunk = f.read(4 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def assert_tokenizer_compatible(
    expected_digest: str | None,
    *,
    actual_path: Path | str | None = None,
    context: str = "",
) -> str:
    """Fail loudly when a checkpoint's recorded digest differs from the artifact.

    R6: a missing actual artifact with an expected digest is NOT "unknown" —
    it is unverifiable and raises. Only a missing expected digest (legacy
    checkpoints predate digests) returns "unknown", and callers must then
    flag unaudited ancestry instead of training silently.
    """
    actual = tokenizer_digest(actual_path)
    where = f" in {context}" if context else ""
    if expected_digest and not actual:
        raise TokenizerResolutionError(
            f"Tokenizer unverifiable{where}: checkpoint trained with "
            f"{expected_digest}, but no tokenizer artifact exists at "
            f"{actual_path or CANONICAL_SP_MODEL}. Refusing to mix embedding "
            "rows across unknown vocabularies."
        )
    if expected_digest and actual and expected_digest != actual:
        raise TokenizerMismatchError(
            f"Tokenizer mismatch{where}: checkpoint trained with {expected_digest}, "
            f"current artifact is {actual} ({actual_path or CANONICAL_SP_MODEL}). "
            "Refusing to mix embedding rows across vocabularies."
        )
    return actual or "unknown"


def describe_tokenizer() -> dict[str, Any]:
    """Machine-readable tokenizer identity for manifests and eval reports."""
    return {
        "canonical_path": str(CANONICAL_SP_MODEL.relative_to(REPO_ROOT)).replace("\\", "/"),
        "exists": CANONICAL_SP_MODEL.exists(),
        "digest": tokenizer_digest(),
    }
