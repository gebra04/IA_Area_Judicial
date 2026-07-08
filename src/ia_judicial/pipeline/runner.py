"""Orquestra as etapas do pipeline em sequência, reportando progresso.

Pipeline sequencial e auditável (decisão de arquitetura do projeto) — não
multiagentes. A ordem das etapas é fixa: conversão -> análise -> redação -> revisão.
Se uma etapa falha, o runner para e propaga um erro descritivo (qual etapa,
qual causa); não tenta pular etapas ou "se virar".
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ia_judicial.config import Config, carregar_config
from ia_judicial.pipeline.analise import analisar
from ia_judicial.pipeline.conversao import converter_pdfs
from ia_judicial.pipeline.redacao import Modo, redigir
from ia_judicial.pipeline.revisao import revisar
from ia_judicial.providers import criar_provider
from ia_judicial.providers.base import ErroProvedor

OnProgress = Callable[[str, float], None]

_ETAPAS = ("conversao", "analise", "redacao", "revisao")


@dataclass
class ResultadoPipeline:
    modo: Modo
    texto_autos: str
    analise: str
    documento: str
    revisao: str


class ErroPipeline(Exception):
    """Erro descritivo de uma etapa do pipeline (etapa + causa), para exibir ao juiz."""

    def __init__(self, etapa: str, causa: Exception | str):
        self.etapa = etapa
        self.causa = causa
        super().__init__(f"Falha na etapa '{etapa}': {causa}")


def _sem_progresso(_etapa: str, _fracao: float) -> None:
    pass


def executar_pipeline(
    caminhos_pdf: list[Path],
    modo: Modo,
    provedor: str,
    config: Config | None = None,
    on_progress: OnProgress | None = None,
) -> ResultadoPipeline:
    config = config or carregar_config()
    on_progress = on_progress or _sem_progresso

    try:
        provider = criar_provider(provedor, config)
    except ErroProvedor as e:
        raise ErroPipeline("configuracao", e) from e

    on_progress("conversao", 0.0)
    try:
        texto_autos = converter_pdfs(caminhos_pdf)
    except Exception as e:
        raise ErroPipeline("conversao", e) from e
    on_progress("conversao", 0.25)

    try:
        resultado_analise = analisar(provider, texto_autos)
    except ErroProvedor as e:
        raise ErroPipeline("analise", e) from e
    on_progress("analise", 0.5)

    try:
        documento = redigir(provider, modo, resultado_analise)
    except ErroProvedor as e:
        raise ErroPipeline("redacao", e) from e
    on_progress("redacao", 0.75)

    try:
        resultado_revisao = revisar(provider, texto_autos, documento)
    except ErroProvedor as e:
        raise ErroPipeline("revisao", e) from e
    on_progress("revisao", 1.0)

    return ResultadoPipeline(
        modo=modo,
        texto_autos=texto_autos,
        analise=resultado_analise,
        documento=documento,
        revisao=resultado_revisao,
    )


def _main() -> None:
    parser = argparse.ArgumentParser(description="Roda o pipeline sem GUI, para testes.")
    parser.add_argument("--pdf", action="append", required=True, help="Caminho de um PDF (repetível)")
    parser.add_argument("--modo", choices=["analise", "minuta"], required=True)
    parser.add_argument("--provedor", choices=["gemini", "claude"], required=True)
    args = parser.parse_args()

    def imprimir_progresso(etapa: str, fracao: float) -> None:
        print(f"[runner] {etapa}: {fracao:.0%}")

    try:
        resultado = executar_pipeline(
            [Path(p) for p in args.pdf],
            modo=args.modo,
            provedor=args.provedor,
            on_progress=imprimir_progresso,
        )
    except ErroPipeline as e:
        print(f"ERRO: {e}", file=sys.stderr)
        sys.exit(1)

    print("\n=== ANÁLISE ===\n", resultado.analise)
    print("\n=== DOCUMENTO ===\n", resultado.documento)
    print("\n=== REVISÃO ===\n", resultado.revisao)


if __name__ == "__main__":
    _main()
