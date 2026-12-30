"""Tracing mit Langfuse. Ohne Schlüssel bleibt es ausgeschaltet."""

from functools import lru_cache

from langchain_core.callbacks import BaseCallbackHandler
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from src.config import get_settings


@lru_cache
def _client() -> Langfuse | None:
    settings = get_settings()
    secret_key = settings.langfuse_secret_key.get_secret_value()
    if not (settings.langfuse_public_key and secret_key):
        return None
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=secret_key,
        base_url=settings.langfuse_base_url,
    )


def callbacks() -> list[BaseCallbackHandler]:
    return [CallbackHandler()] if _client() else []


def shutdown() -> None:
    """Schickt noch nicht übertragene Traces ab. Am Ende jedes Programms aufrufen."""
    if client := _client():
        client.shutdown()
