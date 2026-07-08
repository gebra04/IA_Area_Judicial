"""Carregamento dos prompts congelados de `prompts/*.md`."""

from __future__ import annotations

from functools import lru_cache

from ia_judicial.config import DIRETORIO_PROMPTS


@lru_cache(maxsize=None)
def carregar_prompt(nome: str) -> str:
    """Carrega `prompts/<nome>.md`. O resultado é cacheado em memória (arquivo é imutável)."""
    caminho = DIRETORIO_PROMPTS / f"{nome}.md"
    if not caminho.exists():
        raise FileNotFoundError(f"Prompt não encontrado: {caminho}")
    return caminho.read_text(encoding="utf-8")
