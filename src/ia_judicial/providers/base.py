"""Interface comum aos provedores de LLM.

O pipeline chama apenas `LLMProvider.generate` — nunca importa Gemini/Claude
diretamente. Isso permite trocar de provedor sem tocar nas etapas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ErroProvedor(Exception):
    """Erro de alto nível, com mensagem legível para exibir ao juiz na GUI."""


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
