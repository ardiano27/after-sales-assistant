"""Embedding providers for the Chroma index.

Two providers are supported:

``openai``
    Uses ``langchain_openai.OpenAIEmbeddings``.  This is the recommended
    setting because it captures meaning, not only shared words.

``local``
    A deterministic hashing vectoriser implemented in this file.  It needs no
    network and no API key, which keeps retrieval tests and offline demos
    working.  It is lexical (word/character overlap), not semantic; this
    limitation is documented in the README.

``auto`` (default) chooses OpenAI when a key is present, otherwise local.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from src.config import ConfigurationError, get_settings

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Set when the application had to fall back from OpenAI embeddings to the
# offline provider.  It is process-wide on purpose: the index and the query
# must use the same embedding function.
_forced_provider: str | None = None
_fallback_reason: str | None = None
_local_signature: str | None = None


class LocalSemanticEmbeddings(Embeddings):
    """Offline semantic embeddings using Chroma's ONNX MiniLM model.

    The model (all-MiniLM-L6-v2, 384 dimensions) is downloaded once by Chroma
    and cached in the user's home directory.  After that it runs locally without
    an API key.  It is a real sentence-transformer, so retrieval understands
    paraphrases much better than the hash fallback.
    """

    signature = "local:minilm-l6-v2"

    def __init__(self) -> None:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        self._function = ONNXMiniLM_L6_V2()
        # Force the model download/load now so a failure can be handled before
        # the index manifest is written.
        self._function(["warmup"])

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [
            [float(value) for value in vector]
            for vector in self._function(texts)
        ]

    def embed_query(self, text: str) -> list[float]:
        return [float(value) for value in self._function([text])[0]]


class LocalHashEmbeddings(Embeddings):
    """Deterministic last-resort embedding using hashed n-grams.

    Used only if the ONNX MiniLM model cannot be downloaded or loaded.  It is
    lexical, not semantic; the application reports this fallback in the UI.
    """

    def __init__(self, dimension: int = 512) -> None:
        if dimension < 64:
            raise ValueError("Embedding dimension must be at least 64.")
        self.dimension = dimension

    @staticmethod
    def _features(text: str) -> Counter[str]:
        words = _TOKEN_RE.findall(text.lower())
        features: Counter[str] = Counter()
        for word in words:
            features[f"w:{word}"] += 1.0
            if len(word) >= 4:
                padded = f"^{word}$"
                for size in (3, 4, 5):
                    for start in range(0, len(padded) - size + 1):
                        features[f"c:{padded[start:start + size]}"] += 0.35
        for left, right in zip(words, words[1:]):
            features[f"b:{left}_{right}"] += 0.75
        return features

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for feature, weight in self._features(text).items():
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimension
            sign = 1.0 if digest[4] & 1 else -1.0
            # Sub-linear term frequency keeps repeated words from dominating.
            vector[index] += sign * (1.0 + math.log(weight)) if weight > 0 else 0.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def resolve_provider() -> str:
    """Return the effective embedding provider: ``openai`` or ``local``."""
    if _forced_provider is not None:
        return _forced_provider
    settings = get_settings()
    if settings.embedding_provider == "auto":
        # OpenRouter serves chat completions, not the embedding model used by
        # this project.  Only a real OpenAI key may select the OpenAI provider.
        return "openai" if settings.openai_embeddings_available else "local"
    return settings.embedding_provider


def force_local_embeddings(reason: str) -> None:
    """Switch the process to the offline embedding after an OpenAI failure."""
    global _forced_provider, _fallback_reason, _local_signature
    _forced_provider = "local"
    _fallback_reason = reason
    _local_signature = None
    clear_embeddings_cache()


def reset_embedding_override() -> None:
    """Remove any forced fallback (used by tests after monkeypatching)."""
    global _forced_provider, _fallback_reason, _local_signature
    _forced_provider = None
    _fallback_reason = None
    _local_signature = None
    clear_embeddings_cache()


def embedding_status() -> dict[str, object]:
    """Return a safe description of the active embedding configuration."""
    settings = get_settings()
    provider = resolve_provider()
    signature = embedding_signature()
    return {
        "provider": provider,
        "signature": signature,
        "model": settings.embedding_model if provider == "openai" else signature.split(":", 1)[-1],
        "fallback_reason": _fallback_reason,
    }



def embedding_signature() -> str:
    """Return a stable identifier for the active embedding configuration.

    The index manifest stores this value.  If it changes, the next build
    recreates the Chroma collection instead of mixing incompatible vectors.
    """
    settings = get_settings()
    if resolve_provider() == "openai":
        return f"openai:{settings.embedding_model}"
    return _local_signature or LocalSemanticEmbeddings.signature


@lru_cache(maxsize=2)
def get_embeddings() -> Embeddings:
    """Create (and cache) the active embedding function."""
    global _local_signature, _fallback_reason

    settings = get_settings()
    if resolve_provider() == "openai":
        if not settings.openai_embeddings_available:
            raise ConfigurationError(
                "EMBEDDING_PROVIDER=openai requires a real OPENAI_API_KEY. "
                "Set the key or use EMBEDDING_PROVIDER=local."
            )
        kwargs: dict[str, object] = {
            "model": settings.embedding_model,
            "api_key": settings.openai_api_key,
            "request_timeout": settings.request_timeout,
        }
        if settings.openai_base_url:
            kwargs["openai_api_base"] = settings.openai_base_url
        return OpenAIEmbeddings(**kwargs)

    try:
        embeddings = LocalSemanticEmbeddings()
        _local_signature = LocalSemanticEmbeddings.signature
        return embeddings
    except Exception as exc:
        _local_signature = "local:hash-512"
        _fallback_reason = (
            "The offline MiniLM model could not be loaded, so the lexical hash "
            f"embedding was used ({type(exc).__name__}: {exc})."
        )
        return LocalHashEmbeddings(dimension=512)


def clear_embeddings_cache() -> None:
    """Clear the cached embedding function (used after configuration changes)."""
    get_embeddings.cache_clear()
