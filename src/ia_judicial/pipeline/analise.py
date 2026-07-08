"""Etapa de análise: extrai fatos, partes, pedidos e questões jurídicas dos autos."""

from __future__ import annotations

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider


def analisar(provider: LLMProvider, texto_autos: str) -> str:
    prompt = carregar_prompt("analise")
    return provider.generate(system=prompt, conteudo=texto_autos)
