"""Orquestra as etapas do pipeline em sequência, reportando progresso.

Pipeline sequencial e auditável (decisão de arquitetura do projeto) — não
multiagentes. Cada PDF é um processo distinto e roda o pipeline completo:
conversão -> triagem -> análise -> [jurisprudência opcional] -> redação -> revisão.

Dentro de um caso, se uma etapa falha o caso é abortado com erro descritivo
(qual etapa, qual causa). Entre casos independentes de um lote, a falha de um
PDF não aborta os demais — o erro é acumulado e reportado ao final.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ia_judicial.config import Config, carregar_config
from ia_judicial.pipeline.analise import analisar
from ia_judicial.pipeline.conversao import converter_pdf
from ia_judicial.pipeline.jurisprudencia import pesquisar_jurisprudencia
from ia_judicial.pipeline.redacao import Modo, redigir
from ia_judicial.pipeline.revisao import revisar
from ia_judicial.pipeline.triagem import Fase, triar
from ia_judicial.providers import criar_provider
from ia_judicial.providers.base import ErroProvedor, Fonte, LLMProvider

# on_progress(etapa, fracao_global, rotulo) - rotulo identifica o arquivo (ex.: "2/3 · caso.pdf")
OnProgress = Callable[[str, float, str], None]

_ETAPAS = ("conversao", "triagem", "analise", "jurisprudencia", "redacao", "revisao")


@dataclass
class ResultadoPipeline:
    caminho_pdf: Path
    modo: Modo
    fase: Fase
    triagem: str
    texto_autos: str
    analise: str
    documento: str
    revisao: str
    jurisprudencia: str | None = None
    fontes: list[Fonte] = field(default_factory=list)


@dataclass
class ResultadoCaso:
    """Resultado de um PDF do lote: sucesso (com caminho do .docx) ou erro."""

    caminho_pdf: Path
    resultado: ResultadoPipeline | None = None
    caminho_docx: Path | None = None
    erro: Exception | None = None


class ErroPipeline(Exception):
    """Erro descritivo de uma etapa do pipeline (etapa + causa), para exibir ao juiz."""

    def __init__(self, etapa: str, causa: Exception | str):
        self.etapa = etapa
        self.causa = causa
        super().__init__(f"Falha na etapa '{etapa}': {causa}")


def _sem_progresso(_etapa: str, _fracao: float, _rotulo: str) -> None:
    pass


def executar_pipeline(
    caminho_pdf: Path,
    modo: Modo,
    provider: LLMProvider,
    buscar_jurisprudencia: bool = False,
    on_progresso_caso: Callable[[str, float], None] | None = None,
) -> ResultadoPipeline:
    """Roda o pipeline completo para UM PDF (um processo).

    on_progresso_caso recebe (etapa, fracao_do_caso) com fração 0..1 dentro
    deste caso; o lote converte para fração global.
    """
    reportar = on_progresso_caso or (lambda _e, _f: None)
    total = len(_ETAPAS)

    def progresso(indice: int, etapa: str) -> None:
        reportar(etapa, indice / total)

    progresso(0, "conversao")
    try:
        texto_autos = converter_pdf(caminho_pdf)
    except Exception as e:
        raise ErroPipeline("conversao", e) from e

    progresso(1, "triagem")
    try:
        resultado_triagem = triar(provider, texto_autos)
    except Exception as e:
        raise ErroPipeline("triagem", e) from e

    progresso(2, "analise")
    try:
        resultado_analise = analisar(provider, resultado_triagem.relatorio, texto_autos)
    except ErroProvedor as e:
        raise ErroPipeline("analise", e) from e

    jurisprudencia_texto: str | None = None
    fontes: list[Fonte] = []
    progresso(3, "jurisprudencia")
    if buscar_jurisprudencia:
        try:
            resposta_busca = pesquisar_jurisprudencia(provider, resultado_analise)
            jurisprudencia_texto = resposta_busca.texto
            fontes = resposta_busca.fontes
        except ErroProvedor as e:
            raise ErroPipeline("jurisprudencia", e) from e

    progresso(4, "redacao")
    try:
        documento = redigir(
            provider,
            modo,
            resultado_triagem.fase,
            resultado_analise,
            jurisprudencia_texto,
        )
    except ErroProvedor as e:
        raise ErroPipeline("redacao", e) from e

    progresso(5, "revisao")
    try:
        resultado_revisao = revisar(
            provider,
            resultado_triagem.relatorio,
            texto_autos,
            documento,
            jurisprudencia_texto,
        )
    except ErroProvedor as e:
        raise ErroPipeline("revisao", e) from e

    reportar("revisao", 1.0)

    return ResultadoPipeline(
        caminho_pdf=caminho_pdf,
        modo=modo,
        fase=resultado_triagem.fase,
        triagem=resultado_triagem.relatorio,
        texto_autos=texto_autos,
        analise=resultado_analise,
        documento=documento,
        revisao=resultado_revisao,
        jurisprudencia=jurisprudencia_texto,
        fontes=fontes,
    )


def executar_lote(
    caminhos_pdf: list[Path],
    modo: Modo,
    provedor: str,
    buscar_jurisprudencia: bool = False,
    config: Config | None = None,
    on_progress: OnProgress | None = None,
) -> list[ResultadoCaso]:
    """Roda o pipeline para cada PDF do lote (cada PDF = um processo distinto).

    O provider é criado uma única vez e reutilizado (maximiza cache hits).
    O .docx de cada caso é gerado assim que o caso conclui — uma falha no meio
    do lote não perde os documentos já prontos.
    """
    config = config or carregar_config()
    on_progress = on_progress or _sem_progresso

    try:
        provider = criar_provider(provedor, config)
    except ErroProvedor as e:
        raise ErroPipeline("configuracao", e) from e

    # Import local para evitar ciclo (docx_writer importa ResultadoPipeline daqui).
    from ia_judicial.output.docx_writer import gerar_docx

    total = len(caminhos_pdf)
    casos: list[ResultadoCaso] = []
    for indice, caminho_pdf in enumerate(caminhos_pdf):
        rotulo = f"{indice + 1}/{total} · {caminho_pdf.name}"

        def progresso_caso(etapa: str, fracao_caso: float, _i=indice) -> None:
            on_progress(etapa, (_i + fracao_caso) / total, rotulo)

        caso = ResultadoCaso(caminho_pdf=caminho_pdf)
        try:
            caso.resultado = executar_pipeline(
                caminho_pdf,
                modo=modo,
                provider=provider,
                buscar_jurisprudencia=buscar_jurisprudencia,
                on_progresso_caso=progresso_caso,
            )
            caso.caminho_docx = gerar_docx(
                caso.resultado, Path(config.pasta_saida), caminho_pdf.stem
            )
        except ErroPipeline as e:
            print(f"[lote] ERRO em {caminho_pdf.name}: {e}", file=sys.stderr)
            caso.erro = e
        casos.append(caso)

    return casos


def _main() -> None:
    parser = argparse.ArgumentParser(description="Roda o pipeline sem GUI, para testes.")
    parser.add_argument(
        "--pdf", action="append", required=True,
        help="Caminho de um PDF (repetível; cada PDF é um processo e gera um .docx)",
    )
    parser.add_argument("--modo", choices=["analise", "minuta"], required=True)
    parser.add_argument("--provedor", choices=["gemini", "claude"], required=True)
    parser.add_argument(
        "--buscar-jurisprudencia", action="store_true",
        help="Liga a pesquisa de jurisprudência na web (custo/cota extras)",
    )
    args = parser.parse_args()

    def imprimir_progresso(etapa: str, fracao: float, rotulo: str) -> None:
        print(f"[runner] {rotulo} — {etapa}: {fracao:.0%}")

    try:
        casos = executar_lote(
            [Path(p) for p in args.pdf],
            modo=args.modo,
            provedor=args.provedor,
            buscar_jurisprudencia=args.buscar_jurisprudencia,
            on_progress=imprimir_progresso,
        )
    except ErroPipeline as e:
        print(f"ERRO: {e}", file=sys.stderr)
        sys.exit(1)

    houve_falha = False
    for caso in casos:
        print(f"\n=== {caso.caminho_pdf.name} ===")
        if caso.erro is not None:
            houve_falha = True
            print(f"FALHOU: {caso.erro}")
            continue
        print(f"Fase identificada: {caso.resultado.fase}")
        print(f"Documento gerado: {caso.caminho_docx}")
        print("\n--- Triagem ---\n", caso.resultado.triagem)
        print("\n--- Revisão ---\n", caso.resultado.revisao)

    sys.exit(1 if houve_falha else 0)


if __name__ == "__main__":
    _main()
