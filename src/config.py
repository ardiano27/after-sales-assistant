"""Application configuration.

All tuneable values come from environment variables (optionally loaded from a
local ``.env`` file).  No secret is ever written in source code.

The module also defines the project paths so every other module uses the same
knowledge-base PDFs, the same CSV and the same Chroma directory.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
PDF_DIR = BASE_DIR
CSV_PATH = BASE_DIR / "service_tickets.csv"
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma"
MANIFEST_PATH = DATA_DIR / "index_manifest.json"

COLLECTION_NAME = "smarthub_documents"

# Load a local .env if present.  Real environment variables always win because
# override is False.  The .env file is git-ignored and never shipped.
load_dotenv(BASE_DIR / ".env", override=False)

# ---------------------------------------------------------------------------
# Domain constants
# ---------------------------------------------------------------------------
VALID_STATUSES = ("Open", "In progress", "Closed")

STATUS_ALIASES = {
    "open": "Open",
    "in progress": "In progress",
    "in-progress": "In progress",
    "in_progress": "In progress",
    "inprogress": "In progress",
    "closed": "Closed",
    "close": "Closed",
    "all": "all",
    "any": "all",
    "total": "all",
}

# Language that must trigger an immediate safety escalation.  Checked before
# any other routing so a burning smell is never handled as ordinary Wi-Fi
# troubleshooting.  English and Indonesian terms are included.
SAFETY_TERMS = (
    "burning smell",
    "burning",
    "smoke",
    "smoking",
    "liquid inside",
    "liquid",
    "sparks",
    "sparking",
    "fire",
    "flames",
    "melted",
    "melting",
    "bau terbakar",
    "terbakar",
    "asap",
    "cairan",
    "percikan",
    "kebakaran",
)

# Requests that need a human to perform an action (refund approval, account
# change, complaint).  The assistant must not pretend to execute these.
HUMAN_ACTION_PATTERNS = (
    r"\b(speak|talk|chat)\s+(to|with)\s+(a\s+)?(human|person|agent|representative)\b",
    r"\breal\s+(human|person)\b",
    r"\b(file|make|submit|raise)\s+(a\s+)?complaint\b",
    r"\b(complain|complaint)\s+about\b",
    r"\b(i|we)\s+(want|need|would like|demand)\s+(a\s+)?refund\b",
    r"\b(approve|process|issue|authorise|authorize)\s+(my\s+)?refund\b",
    r"\brefund\s+(my|the)\s+(purchase|order)\b",
    r"\b(cancel|close)\s+(my\s+)?(ticket|account|order)\b",
    r"\b(change|update)\s+(my\s+)?(address|account|payment|invoice)\b",
    r"\b(speak|bicara)\s+(dengan|ke)\s+(manusia|agen)\b",
    r"\bkomplain\b",
    r"\bkeluhan\s+saya\b",
    r"\brefund\s+saya\b",
    r"\bbatalkan\s+(tiket|akun|pesanan)\b",
)

# Keywords that indicate a CSV/ticket question rather than a document question.
TICKET_ID_PATTERN = r"\bT-\d{4}-\d{4}\b"
SERIAL_PATTERN = r"\b[A-Z]{2,6}\d{0,4}-\d{2}-\d{6}\b"

# Document codes are embedded in the supplied PDF filenames, e.g.
# ``Product_Manual_SmartHub_X2__PRD-MAN-210.pdf``.
DOC_CODE_PATTERN = r"__([A-Z]+-[A-Z]+-\d+)\.pdf$"


class ConfigurationError(RuntimeError):
    """Raised when the application is not configured for a requested feature."""


@dataclass(frozen=True)
class Settings:
    """Runtime settings derived from environment variables."""

    openai_api_key: str
    openai_model: str
    openai_base_url: str | None
    openrouter_api_key: str
    openrouter_model: str
    openrouter_base_url: str
    openrouter_fallback_models: tuple[str, ...]
    temperature: float
    embedding_provider: str
    embedding_model: str
    top_k: int
    min_relevance: float | None
    max_question_chars: int
    request_timeout: float

    @property
    def has_openai_key(self) -> bool:
        """Return True when a native OpenAI key is configured."""
        return bool(self.openai_api_key.strip())

    @property
    def has_openrouter_key(self) -> bool:
        """Return True when a free OpenRouter key is configured."""
        return bool(self.openrouter_api_key.strip())

    @property
    def has_llm_key(self) -> bool:
        """Return True when any supported chat provider is configured."""
        return self.has_openrouter_key or self.has_openai_key

    @property
    def llm_provider(self) -> str:
        """Return the active chat provider name."""
        if self.has_openrouter_key:
            return "openrouter"
        if self.has_openai_key:
            return "openai"
        return "none"

    @property
    def active_model(self) -> str:
        """Return the model name that will actually be used."""
        if self.has_openrouter_key:
            return self.openrouter_model
        return self.openai_model

    @property
    def active_base_url(self) -> str | None:
        """Return the OpenAI-compatible base URL for the active provider."""
        if self.has_openrouter_key:
            return self.openrouter_base_url
        return self.openai_base_url

    @property
    def openai_embeddings_available(self) -> bool:
        """Return True only for a real OpenAI key, never an OpenRouter key.

        OpenRouter serves chat completions; it is not used for the embedding
        index.  Keeping this separate prevents ``EMBEDDING_PROVIDER=auto`` from
        accidentally sending embeddings to a key that cannot serve them.
        """
        if not self.has_openai_key:
            return False
        base = (self.openai_base_url or "").lower()
        return "openrouter.ai" not in base

    def relevance_threshold(self) -> float:
        """Return the retrieval cut-off, with a provider-aware default.

        OpenAI embeddings are semantic and normally score higher than the
        offline lexical fallback, so they use a slightly stricter default.
        An explicit ``RAG_MIN_RELEVANCE`` always wins.
        """
        if self.min_relevance is not None:
            return self.min_relevance
        if self.embedding_provider == "local":
            return 0.22
        return 0.30


def _optional_float(name: str) -> float | None:
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a number, got {raw!r}.") from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Read settings once per process.

    ``tests`` can call :func:`clear_settings_cache` after changing environment
    variables.
    """
    provider = os.getenv("EMBEDDING_PROVIDER", "auto").strip().lower()
    if provider not in {"auto", "openai", "local"}:
        raise ConfigurationError(
            "EMBEDDING_PROVIDER must be one of: auto, openai, local."
        )

    try:
        top_k = int(os.getenv("RETRIEVAL_TOP_K", "5"))
    except ValueError as exc:
        raise ConfigurationError("RETRIEVAL_TOP_K must be an integer.") from exc
    if not 1 <= top_k <= 12:
        raise ConfigurationError("RETRIEVAL_TOP_K must be between 1 and 12.")

    try:
        temperature = float(os.getenv("OPENAI_TEMPERATURE", "0"))
    except ValueError as exc:
        raise ConfigurationError("OPENAI_TEMPERATURE must be a number.") from exc

    fallback_models = tuple(
        model.strip()
        for model in os.getenv(
            "OPENROUTER_FALLBACK_MODELS",
            "particle-ai/particle-1:free,liquid/lfm-3-1.7b:free",
        ).split(",")
        if model.strip()
    )

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip() or None,
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
        openrouter_model=os.getenv(
            "OPENROUTER_MODEL", "nvidia/nemotron-3.5-super-vl:free"
        ).strip(),
        openrouter_base_url=os.getenv(
            "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
        ).strip(),
        openrouter_fallback_models=fallback_models,
        temperature=temperature,
        embedding_provider=provider,
        embedding_model=os.getenv(
            "EMBEDDING_MODEL", "text-embedding-3-small"
        ).strip(),
        top_k=top_k,
        min_relevance=_optional_float("RAG_MIN_RELEVANCE"),
        max_question_chars=int(os.getenv("MAX_QUESTION_CHARS", "2000")),
        request_timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "60")),
    )


def clear_settings_cache() -> None:
    """Clear the cached settings (used by tests and by the setup wizard)."""
    get_settings.cache_clear()
