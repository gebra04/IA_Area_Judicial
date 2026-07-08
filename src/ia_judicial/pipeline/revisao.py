"""Etapa de revisão: segunda passada do LLM conferindo coerência e citações."""

from __future__ import annotations

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider


def revisar(provider: LLMProvider, texto_autos: str, documento_redigido: str) -> str:
    prompt = carregar_prompt("revisao")
    conteudo = (
        "## Conteúdo original dos autos\n\n"
        f"{texto_autos}\n\n"
        "## Documento redigido a revisar\n\n"
        f"{documento_redigido}"
    )
    return provider.generate(system=prompt, conteudo=conteudo)
