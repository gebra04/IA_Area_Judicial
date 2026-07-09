"""Etapa de revisão: segunda passada do LLM conferindo coerência, citações e escopo."""

from __future__ import annotations

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider


def revisar(
    provider: LLMProvider,
    triagem: str,
    texto_autos: str,
    documento_redigido: str,
    jurisprudencia: str | None = None,
) -> str:
    prompt = carregar_prompt("revisao")
    partes = [
        "## Relatório de triagem\n\n" + triagem,
        "## Conteúdo original dos autos\n\n" + texto_autos,
    ]
    if jurisprudencia:
        partes.append("## Jurisprudência da busca na web\n\n" + jurisprudencia)
    partes.append("## Documento redigido a revisar\n\n" + documento_redigido)
    return provider.generate(system=prompt, conteudo="\n\n".join(partes))
