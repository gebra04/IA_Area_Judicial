"""Provedores de LLM atrás da interface comum `LLMProvider`."""

from __future__ import annotations

from ia_judicial.config import Config
from ia_judicial.providers.base import ErroProvedor, LLMProvider


def criar_provider(provedor: str, config: Config | None = None) -> LLMProvider:
    """Instancia o provedor pelo nome ('gemini' ou 'claude')."""
    if provedor == "gemini":
        from ia_judicial.providers.gemini import GeminiProvider

        return GeminiProvider(config)
    if provedor == "claude":
        from ia_judicial.providers.claude import ClaudeProvider

        return ClaudeProvider(config)
    raise ErroProvedor(f"Provedor desconhecido: {provedor!r}")


__all__ = ["LLMProvider", "ErroProvedor", "criar_provider"]
