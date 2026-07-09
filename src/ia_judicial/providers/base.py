"""Interface comum aos provedores de LLM.

O pipeline chama apenas `LLMProvider.generate` — nunca importa Gemini/Claude
diretamente. Isso permite trocar de provedor sem tocar nas etapas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class ErroProvedor(Exception):
    """Erro de alto nível, com mensagem legível para exibir ao juiz na GUI."""


@dataclass
class Fonte:
    """Uma fonte da web citada numa resposta com busca."""

    titulo: str
    url: str


@dataclass
class RespostaComFontes:
    """Resposta de uma chamada com busca web: texto + fontes citadas."""

    texto: str
    fontes: list[Fonte] = field(default_factory=list)


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, system: str, conteudo: str) -> str:
        """Gera texto a partir de um prompt de sistema congelado e do conteúdo do caso.

        system: prompt congelado, carregado de prompts/*.md (nunca interpolar valores
                que mudam entre execuções - quebra o prompt caching e a auditabilidade).
        conteudo: material volátil do caso (autos convertidos, análise anterior etc.),
                  sempre a última coisa enviada ao modelo.
        """
        raise NotImplementedError

    def generate_com_busca(self, system: str, conteudo: str) -> RespostaComFontes:
        """Como generate(), mas com a ferramenta de busca web nativa do provedor.

        Tem custo/cota diferentes de generate() - usada apenas pela etapa
        opcional de pesquisa de jurisprudência. Provedores sem suporte a busca
        herdam este default e falham com mensagem legível.
        """
        raise ErroProvedor("Este provedor não suporta busca na web.")
