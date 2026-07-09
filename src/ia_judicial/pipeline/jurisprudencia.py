"""Etapa opcional de pesquisa de jurisprudência via busca web nativa do LLM.

Só roda quando o usuário liga a opção na GUI (custo/cota extras). O resultado
alimenta a redação; as citações devem sempre vir com fonte/URL da busca -
exceção controlada à regra anti-alucinação (ver prompts).

Não confundir com pipeline/pesquisa.py (stub RetrievalBase para RAG local, v2).
"""

from __future__ import annotations

from ia_judicial.pipeline.prompts import carregar_prompt
from ia_judicial.providers.base import LLMProvider, RespostaComFontes


def pesquisar_jurisprudencia(provider: LLMProvider, resultado_analise: str) -> RespostaComFontes:
    prompt = carregar_prompt("pesquisa_jurisprudencia")
    return provider.generate_com_busca(system=prompt, conteudo=resultado_analise)
