"""Etapa de triagem: identifica a fase processual e o que está pendente de decisão.

O prompt exige que a resposta comece com duas linhas de máquina (FASE e
SENTENCA_NOS_AUTOS); o parse é tolerante a variações de caixa, mas se falhar
o comportamento é: 1 retry e depois erro legível — nunca fallback silencioso
de fase (uma fase errada é exatamente o tipo de erro que não pode passar).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider

Fase = Literal["conhecimento", "interlocutoria", "recursal", "execucao"]

FASES_VALIDAS: tuple[Fase, ...] = ("conhecimento", "interlocutoria", "recursal", "execucao")

_PADRAO_FASE = re.compile(r"FASE:\s*(\w+)", re.IGNORECASE)
_PADRAO_SENTENCA = re.compile(r"SENTENCA_NOS_AUTOS:\s*(\w+)", re.IGNORECASE)


@dataclass
class ResultadoTriagem:
    fase: Fase
    tem_sentenca: bool
    relatorio: str


class ErroTriagem(Exception):
    """A resposta da triagem não veio no formato esperado."""


def _parsear(resposta: str) -> ResultadoTriagem:
    match_fase = _PADRAO_FASE.search(resposta)
    match_sentenca = _PADRAO_SENTENCA.search(resposta)
    if not match_fase or not match_sentenca:
        raise ErroTriagem(
            "A resposta da triagem não contém as linhas FASE/SENTENCA_NOS_AUTOS esperadas."
        )

    fase = match_fase.group(1).strip().lower()
    if fase not in FASES_VALIDAS:
        raise ErroTriagem(f"Fase desconhecida na triagem: {fase!r}")

    tem_sentenca = match_sentenca.group(1).strip().lower() == "sim"
    return ResultadoTriagem(fase=fase, tem_sentenca=tem_sentenca, relatorio=resposta)


def triar(provider: LLMProvider, texto_autos: str) -> ResultadoTriagem:
    prompt = carregar_prompt("triagem")
    resposta = provider.generate(system=prompt, conteudo=texto_autos)
    try:
        return _parsear(resposta)
    except ErroTriagem:
        # Falha de formato costuma ser transitória: um único retry antes de desistir.
        resposta = provider.generate(system=prompt, conteudo=texto_autos)
        return _parsear(resposta)
