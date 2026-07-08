"""Etapa de redação: gera o documento final (Análise ou Minuta), a partir da análise."""

from __future__ import annotations

from typing import Literal

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider

Modo = Literal["analise", "minuta"]

_PROMPT_POR_MODO = {
    "analise": "redacao_analise",
    "minuta": "redacao_minuta",
}


def redigir(provider: LLMProvider, modo: Modo, resultado_analise: str) -> str:
    if modo not in _PROMPT_POR_MODO:
        raise ValueError(f"Modo desconhecido: {modo!r} (esperado 'analise' ou 'minuta')")
    prompt = carregar_prompt(_PROMPT_POR_MODO[modo])
    return provider.generate(system=prompt, conteudo=resultado_analise)
