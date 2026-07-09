"""Etapa de análise: extrai fatos, partes e questões pendentes, guiada pela triagem."""

from __future__ import annotations

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider


def analisar(provider: LLMProvider, triagem: str, texto_autos: str) -> str:
    prompt = carregar_prompt("analise")
    conteudo = f"## Triagem\n\n{triagem}\n\n## Autos\n\n{texto_autos}"
    return provider.generate(system=prompt, conteudo=conteudo)
