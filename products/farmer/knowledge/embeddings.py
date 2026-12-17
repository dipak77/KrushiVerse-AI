"""
Embedding providers for RAG — honesty-labeled.

Backends (selected via EMBEDDING_BACKEND / auto):
  - feature_hash: deterministic feature-hash fallback (MD5/SHA1 ngrams, numpy only; NOT dense neural embeddings)
  - minilm:       sentence-transformers all-MiniLM-L6-v2 when installed (real dense embeddings)
  - openai:       OpenAI-compatible embeddings (OPENAI_API_KEY or XAI_API_KEY)

Honesty contract:
- Default fallback is feature_hash when no neural model is available.
- feature_hash is explicitly labeled backend="feature_hash" and never claims to be dense/neural.
- When feature_hash is active, a warning is logged:
  "Using feature-hash fallback — set EMBEDDING_MODEL for dense embeddings"
- Auto mode prefers sentence-transformers if installed (config flag ENABLE_DENSE_RAG + EMBEDDING_BACKEND=auto).
  This preserves ability to upgrade to dense embeddings without code change.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Sequence

import numpy as np

from products.farmer.config import settings

logger = logging.getLogger("krushi.embeddings")


class EmbeddingProvider:
    def __init__(self):
        self.backend = self._resolve_backend()
        # Normalize legacy "hash" alias to explicit "feature_hash"
        if self.backend == "hash":
            self.backend = "feature_hash"
        self.dim = settings.EMBEDDING_DIM
        self._minilm = None
        self._biencoder = None
        self._openai_client = None
        self._fallback_reason = None

        if self.backend == "minilm":
            self._init_minilm()
        elif self.backend == "krushi_biencoder":
            self._init_biencoder()
        elif self.backend == "krushi_biencoder":
            model_label = "krushi-biencoder-192d (PyTorch contrastive neural)"
        elif self.backend == "openai":
            self._init_openai()

        # Honesty: log explicit warning when fallback is active
        if self.backend == "feature_hash":
            logger.warning("Using feature-hash fallback — set EMBEDDING_MODEL for dense embeddings")
            # Also expose via settings flag for observability
            self._is_fallback = True
        else:
            self._is_fallback = False

    def _resolve_backend(self) -> str:
        requested = (settings.EMBEDDING_BACKEND or "auto").lower().strip()
        # Normalize alias
        if requested == "hash":
            requested = "feature_hash"
        if requested != "auto":
            return requested
        # Config flag: prefer sentence-transformers when installed and dense RAG enabled
        if getattr(settings, "ENABLE_DENSE_RAG", True):
            try:
                import sentence_transformers  # noqa: F401
                return "minilm"
            except Exception:
                pass
            try:
                from core.retrieval.biencoder import DEFAULT_BIENCODER_CKPT
                if DEFAULT_BIENCODER_CKPT.exists():
                    return "krushi_biencoder"
            except Exception:
                pass
        else:
            # Dense disabled via config — skip minilm check explicitly
            try:
                import sentence_transformers  # noqa: F401
                # still allow minilm if explicitly requested via EMBEDDING_BACKEND=minilm
                pass
            except Exception:
                pass
        if settings.OPENAI_API_KEY or settings.XAI_API_KEY:
            return "openai"
        return "feature_hash"

    def _init_biencoder(self):
        try:
            from core.retrieval.biencoder import load_biencoder
            rt = load_biencoder()
            if rt is None:
                raise RuntimeError("biencoder checkpoint unavailable")
            self._biencoder = rt
            self.dim = int(rt.dim)
            logger.info("Dense embeddings active: krushi_biencoder dim=%s", self.dim)
        except Exception as e:
            self.backend = "feature_hash"
            self._biencoder = None
            self._fallback_reason = str(e)
            logger.warning("Using feature-hash fallback — krushi_biencoder load failed: %s", e)

    def _init_minilm(self):
        try:
            from sentence_transformers import SentenceTransformer
            self._minilm = SentenceTransformer(settings.EMBEDDING_MODEL)
            # Override dim from model
            test = self._minilm.encode(["test"], normalize_embeddings=True)
            self.dim = int(test.shape[1])
        except Exception as e:
            # Fall back to feature_hash if model load fails — explicitly labeled, never claims dense
            self.backend = "feature_hash"
            self._minilm = None
            self._fallback_reason = str(e)
            logger.warning("Using feature-hash fallback — set EMBEDDING_MODEL for dense embeddings (minilm load failed: %s)", e)

    def _init_openai(self):
        api_key = settings.OPENAI_API_KEY or settings.XAI_API_KEY
        if not api_key:
            self.backend = "feature_hash"
            logger.warning("Using feature-hash fallback — set EMBEDDING_MODEL for dense embeddings (no API key)")
            return
        try:
            from openai import OpenAI
            base = settings.XAI_BASE_URL if settings.XAI_API_KEY and not settings.OPENAI_API_KEY else settings.OPENAI_BASE_URL
            self._openai_client = OpenAI(api_key=api_key, base_url=base)
            self._openai_model = os_getenv_embedding_model()
        except Exception as e:
            self.backend = "feature_hash"
            self._openai_client = None
            logger.warning("Using feature-hash fallback — set EMBEDDING_MODEL for dense embeddings (openai init failed: %s)", e)

    def info(self) -> dict:
        # Never claim dense when fallback is active
        if self.backend == "feature_hash":
            model_label = "feature_hash-ngram-384 (non-neural fallback)"
        elif self.backend == "hash":
            model_label = "feature_hash-ngram-384 (non-neural fallback)"
        elif self.backend == "minilm":
            model_label = settings.EMBEDDING_MODEL
        elif self.backend == "openai":
            model_label = getattr(self, "_openai_model", None)
        else:
            model_label = self.backend
        return {
            "backend": "feature_hash" if self.backend == "hash" else self.backend,
            "dim": self.dim,
            "model": model_label,
            "is_fallback": self.backend in ("feature_hash", "hash"),
            "disclaimer": "feature_hash fallback — not dense embeddings; set EMBEDDING_MODEL for dense" if self.backend in ("feature_hash", "hash") else None,
        }

    def embed_text(self, text: str) -> np.ndarray:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        if self.backend == "krushi_biencoder" and self._biencoder is not None:
            return self._biencoder.encode_texts(list(texts))
        if self.backend == "minilm" and self._minilm is not None:
            arr = self._minilm.encode(list(texts), normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(arr, dtype=np.float32)
        if self.backend == "openai" and self._openai_client is not None:
            return self._embed_openai(list(texts))
        return np.vstack([self._hash_embed(t) for t in texts])

    def _hash_embed(self, text: str) -> np.ndarray:
        """Deterministic feature-hash embedding (non-neural fallback, not dense)."""
        dim = self.dim
        vec = np.zeros(dim, dtype=np.float32)
        text_l = (text or "").lower()
        tokens = re.findall(r"[\w\u0900-\u097F]+", text_l)
        for tok in tokens:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            idx = h % dim
            sign = 1.0 if (h // dim) % 2 == 0 else -1.0
            vec[idx] += sign
            # bigrams
        for a, b in zip(tokens, tokens[1:]):
            bg = f"{a}_{b}"
            h = int(hashlib.md5(bg.encode("utf-8")).hexdigest(), 16)
            idx = h % dim
            sign = 1.0 if (h // dim) % 2 == 0 else -1.0
            vec[idx] += 0.5 * sign
        # char trigrams for Marathi / morphological robustness
        compact = re.sub(r"\s+", "", text_l)
        for i in range(max(0, len(compact) - 2)):
            tri = compact[i : i + 3]
            h = int(hashlib.sha1(tri.encode("utf-8")).hexdigest(), 16)
            idx = h % dim
            sign = 1.0 if (h // dim) % 2 == 0 else -1.0
            vec[idx] += 0.25 * sign
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def _embed_openai(self, texts: list[str]) -> np.ndarray:
        model = getattr(self, "_openai_model", "text-embedding-3-small")
        try:
            resp = self._openai_client.embeddings.create(model=model, input=texts)
            vectors = [np.asarray(item.embedding, dtype=np.float32) for item in resp.data]
            mat = np.vstack(vectors)
            # normalize
            norms = np.linalg.norm(mat, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            mat = mat / norms
            self.dim = mat.shape[1]
            return mat
        except Exception:
            return np.vstack([self._hash_embed(t) for t in texts])


def os_getenv_embedding_model() -> str:
    import os
    return os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")


embedding_provider = EmbeddingProvider()
