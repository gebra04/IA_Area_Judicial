"""Monta o .docx final a partir do resultado do pipeline.

Renderiza o Markdown gerado pelo LLM (títulos, negrito, listas) em formatação
básica do Word - suficiente para leitura no gabinete, sem pretensão de ser
um renderizador de Markdown completo.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt

from ia_judicial.pipeline.runner import ResultadoPipeline

_TITULO_POR_MODO = {
    "analise": "Análise do Caso",
    "minuta": "Minuta de Decisão",
}

_PADRAO_NEGRITO = re.compile(r"\*\*(.+?)\*\*")


def _adicionar_paragrafo_com_negrito(documento: Document, linha: str) -> None:
    paragrafo = documento.add_paragraph()
    posicao = 0
    for match in _PADRAO_NEGRITO.finditer(linha):
        if match.start() > posicao:
            paragrafo.add_run(linha[posicao : match.start()])
        paragrafo.add_run(match.group(1)).bold = True
        posicao = match.end()
    if posicao < len(linha):
        paragrafo.add_run(linha[posicao:])


def _adicionar_markdown(documento: Document, texto_markdown: str) -> None:
    for linha_bruta in texto_markdown.splitlines():
        linha = linha_bruta.rstrip()
        if not linha:
            continue
        if linha.startswith("### "):
            documento.add_heading(linha[4:], level=3)
        elif linha.startswith("## "):
            documento.add_heading(linha[3:], level=2)
        elif linha.startswith("# "):
            documento.add_heading(linha[2:], level=1)
        elif linha.startswith(("- ", "* ")):
            documento.add_paragraph(linha[2:], style="List Bullet")
        else:
            _adicionar_paragrafo_com_negrito(documento, linha)


def gerar_docx(
    resultado: ResultadoPipeline,
    pasta_saida: Path,
    nome_caso: str,
) -> Path:
    """Gera o .docx final e devolve o caminho do arquivo criado."""
    pasta_saida.mkdir(parents=True, exist_ok=True)

    documento = Document()
    estilo_normal = documento.styles["Normal"]
    estilo_normal.font.name = "Calibri"
    estilo_normal.font.size = Pt(11)

    titulo = _TITULO_POR_MODO[resultado.modo]
    documento.add_heading(titulo, level=0)
    documento.add_paragraph(f"Caso: {nome_caso}")
    documento.add_paragraph(f"Gerado em: {datetime.now():%d/%m/%Y %H:%M}")

    if resultado.modo == "minuta":
        aviso = documento.add_paragraph()
        aviso.add_run(
            "MINUTA PARA REVISÃO — não constitui decisão judicial válida até ser "
            "revisada, editada e assinada pelo juiz responsável."
        ).bold = True

    _adicionar_markdown(documento, resultado.documento)

    documento.add_heading("Notas da revisão automática", level=1)
    _adicionar_markdown(documento, resultado.revisao)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nome_arquivo = f"{titulo.replace(' ', '_')}_{nome_caso}_{timestamp}.docx"
    caminho_final = pasta_saida / nome_arquivo
    documento.save(caminho_final)
    return caminho_final
