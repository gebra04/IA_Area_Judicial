"""STUB v2 — interface de recuperação (RAG) sobre uma base local de decisões do juiz.

Não implementar nesta versão. O runner tem o ponto de encaixe pronto, mas
desligado por padrão (v1 não faz pesquisa de jurisprudência).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Trecho:
    fonte: str
    conteudo: str


class RetrievalBase(ABC):
    @abstractmethod
    def buscar(self, consulta: str) -> list[Trecho]:
        """Busca trechos relevantes na base local de decisões do juiz (v2)."""
        raise NotImplementedError
