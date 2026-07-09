"""Etapa de redação: gera o documento final (Análise ou Minuta), a partir da análise.

No modo minuta, o prompt é escolhido pela fase processual identificada na
triagem (o gênero textual muda por fase). Escolher entre arquivos congelados
não quebra o prompt caching - cada arquivo é um prefixo estável próprio.
"""

from __future__ import annotations

from typing import Literal

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.pipeline.triagem import Fase
from ia_judicial.providers.base import LLMProvider

Modo = Literal["analise", "minuta"]

_PROMPT_MINUTA_POR_FASE: dict[Fase, str] = {
    "conhecimento": "redacao_minuta_conhecimento",
    "interlocutoria": "redacao_minuta_interlocutoria",
    "recursal": "redacao_minuta_recursal",
    "execucao": "redacao_minuta_execucao",
}


def _montar_conteudo(resultado_analise: str, jurisprudencia: str | None) -> str:
    if jurisprudencia:
        return f"{resultado_analise}\n\n{jurisprudencia}"
    return resultado_analise


def redigir(
    provider: LLMProvider,
    modo: Modo,
    fase: Fase,
    resultado_analise: str,
    jurisprudencia: str | None = None,
) -> str:
    if modo == "analise":
        nome_prompt = "redacao_analise"
    elif modo == "minuta":
        nome_prompt = _PROMPT_MINUTA_POR_FASE[fase]
    else:
        raise ValueError(f"Modo desconhecido: {modo!r} (esperado 'analise' ou 'minuta')")

    prompt = carregar_prompt(nome_prompt)
    return provider.generate(system=prompt, conteudo=_montar_conteudo(resultado_analise, jurisprudencia))
