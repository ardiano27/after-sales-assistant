"""Chat-model factory.

The only secret is read from ``OPENAI_API_KEY`` (environment or ``.env``).
Tests and the UI can check :func:`llm_available` before attempting a call.
"""

from __future__ import annotations

from functools import lru_cache

from langchain_openai import ChatOpenAI

from src.config import ConfigurationError, get_settings


class LLMNotConfiguredError(ConfigurationError):
    """Raised when a chat model is requested without an API key."""


# Runtime health cache.  A rejected key should not be retried on every question;
# the UI can show the reason and the user can reset it after fixing the key.
_runtime_state = "unknown"  # unknown | ok | failed
_runtime_message = ""


def mark_llm_success() -> None:
    """Record that the last live LLM call succeeded."""
    global _runtime_state, _runtime_message
    _runtime_state = "ok"
    _runtime_message = ""


def mark_llm_failure(message: str) -> None:
    """Record that the LLM is currently unusable, with a safe reason."""
    global _runtime_state, _runtime_message
    _runtime_state = "failed"
    _runtime_message = message[:400]


def reset_llm_runtime() -> None:
    """Forget a previous failure (use after fixing the key or network)."""
    global _runtime_state, _runtime_message
    _runtime_state = "unknown"
    _runtime_message = ""


def llm_runtime_status() -> dict[str, str]:
    """Return the runtime state and a safe explanation."""
    return {"state": _runtime_state, "message": _runtime_message}


def llm_usable() -> bool:
    """Return True only when a key exists and no fatal failure is cached."""
    return llm_available() and _runtime_state != "failed"


def llm_available() -> bool:
    """Return True when an API key is configured (no network call is made)."""
    return get_settings().has_llm_key


def llm_label() -> str:
    """Return a safe human-readable label for the configured chat model."""
    settings = get_settings()
    if not settings.has_llm_key:
        return "not configured"
    return settings.active_model


def llm_provider_label() -> str:
    """Return the active provider in a UI-friendly form."""
    provider = get_settings().llm_provider
    return {
        "openrouter": "OpenRouter",
        "openai": "OpenAI",
        "none": "Offline",
    }[provider]


def llm_is_free_tier() -> bool:
    """Return True when the active chat link is the free OpenRouter tier."""
    return get_settings().has_openrouter_key


@lru_cache(maxsize=4)
def get_chat_model(temperature: float | None = None) -> ChatOpenAI:
    """Create (and cache) the configured OpenAI-compatible chat model.

    Both native OpenAI and OpenRouter use the OpenAI-compatible protocol.
    OpenRouter is selected automatically when ``OPENROUTER_API_KEY`` is set, so
    the free tier can be used without touching the OpenAI code path.

    Raises
    ------
    LLMNotConfiguredError
        If no supported chat key is configured.  The message is safe to show in
        the UI and never contains a secret.
    """
    settings = get_settings()
    if not settings.has_llm_key:
        raise LLMNotConfiguredError(
            "No chat API key is configured. Add OPENROUTER_API_KEY (free) or "
            "OPENAI_API_KEY to .env, then restart the application."
        )

    kwargs: dict[str, object] = {
        "model": settings.active_model,
        "temperature": settings.temperature if temperature is None else temperature,
        "request_timeout": settings.request_timeout,
        "max_retries": 2,
    }

    if settings.has_openrouter_key:
        kwargs["api_key"] = settings.openrouter_api_key
        kwargs["openai_api_base"] = settings.openrouter_base_url
        kwargs["default_headers"] = {
            "HTTP-Referer": "https://smarthub-x2.local/after-sales-assistant",
            "X-Title": "SmartHub X2 After-Sales Support Assistant",
        }
        fallbacks = [
            model
            for model in settings.openrouter_fallback_models
            if model and model != settings.openrouter_model
        ]
        if fallbacks:
            # OpenRouter tries these free models in order if the primary is
            # unavailable or rate-limited, without changing the app code.
            kwargs["extra_body"] = {
                "models": [settings.openrouter_model, *fallbacks]
            }
    else:
        kwargs["api_key"] = settings.openai_api_key
        if settings.openai_base_url:
            kwargs["openai_api_base"] = settings.openai_base_url

    return ChatOpenAI(**kwargs)


def clear_llm_cache() -> None:
    """Clear the cached chat model (used after changing configuration)."""
    get_chat_model.cache_clear()
