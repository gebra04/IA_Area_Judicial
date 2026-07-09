"""Monta o .docx final a partir do resultado do pipeline.

Renderiza o Markdown gerado pelo LLM em formatação do Word em duas camadas:
- inline: negrito/itálico/código dentro de qualquer contexto (parágrafos,
  títulos e itens de lista); marcadores não pareados ficam literais.
- bloco: títulos (níveis 1-4), listas com marcador e numeradas (com um nível
  de indentação), citações (>) e separadores (---).

Não é um renderizador Markdown completo - cobre o que os LLMs efetivamente
produzem nos prompts deste projeto.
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

_NOME_FASE = {
    "conhecimento": "Conhecimento (concluso para sentença)",
    "interlocutoria": "Decisão interlocutória pendente",
    "recursal": "Fase recursal / reexame",
    "execucao": "Execução / cumprimento de sentença",
}

# Ordem de precedência importa: *** antes de **, que vem antes de *.
_PADRAO_INLINE = re.compile(
    r"\*\*\*(?P<negrito_italico>.+?)\*\*\*"
    r"|\*\*(?P<negrito>.+?)\*\*"
    r"|\*(?P<italico>[^*]+?)\*"
    r"|_(?P<italico2>[^_]+?)_"
    r"|`(?P<codigo>[^`]+?)`"
)

_PADRAO_LISTA_NUMERADA = re.compile(r"^(\s*)\d+[.)]\s+(.*)$")
_PADRAO_LISTA_MARCADOR = re.compile(r"^(\s*)[-*+]\s+(.*)$")
_PADRAO_TITULO = re.compile(r"^(#{1,4})\s+(.*)$")
_PADRAO_SEPARADOR = re.compile(r"^\s*(-{3,}|\*{3,})\s*$")


def _adicionar_runs_inline(paragrafo, texto: str) -> None:
    """Adiciona `texto` ao parágrafo interpretando marcação inline do Markdown."""
    posicao = 0
    for match in _PADRAO_INLINE.finditer(texto):
        if match.start() > posicao:
            paragrafo.add_run(texto[posicao : match.start()])
        if match.group("negrito_italico") is not None:
            run = paragrafo.add_run(match.group("negrito_italico"))
            run.bold = True
            run.italic = True
        elif match.group("negrito") is not None:
            paragrafo.add_run(match.group("negrito")).bold = True
        elif match.group("italico") is not None:
            paragrafo.add_run(match.group("italico")).italic = True
        elif match.group("italico2") is not None:
            paragrafo.add_run(match.group("italico2")).italic = True
        elif match.group("codigo") is not None:
            run = paragrafo.add_run(match.group("codigo"))
            run.font.name = "Consolas"
        posicao = match.end()
    if posicao < len(texto):
        paragrafo.add_run(texto[posicao:])


def _adicionar_markdown(documento: Document, texto_markdown: str) -> None:
    for linha_bruta in texto_markdown.splitlines():
        linha = linha_bruta.rstrip()
        if not linha.strip():
            continue

        if _PADRAO_SEPARADOR.match(linha):
            documento.add_paragraph()
            continue

        match_titulo = _PADRAO_TITULO.match(linha)
        if match_titulo:
            nivel = len(match_titulo.group(1))
            titulo = documento.add_heading("", level=nivel)
            _adicionar_runs_inline(titulo, match_titulo.group(2))
            continue

        match_num = _PADRAO_LISTA_NUMERADA.match(linha)
        if match_num:
            estilo = "List Number 2" if len(match_num.group(1)) >= 2 else "List Number"
            paragrafo = documento.add_paragraph(style=estilo)
            _adicionar_runs_inline(paragrafo, match_num.group(2))
            continue

        match_marcador = _PADRAO_LISTA_MARCADOR.match(linha)
        if match_marcador:
            estilo = "List Bullet 2" if len(match_marcador.group(1)) >= 2 else "List Bullet"
            paragrafo = documento.add_paragraph(style=estilo)
            _adicionar_runs_inline(paragrafo, match_marcador.group(2))
            continue

        if linha.startswith("> "):
            paragrafo = documento.add_paragraph(style="Intense Quote")
            _adicionar_runs_inline(paragrafo, linha[2:])
            continue

        paragrafo = documento.add_paragraph()
        _adicionar_runs_inline(paragrafo, linha)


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

    documento.add_paragraph(
        f"Fase identificada: {_NOME_FASE.get(resultado.fase, resultado.fase)}"
    )

    if resultado.modo == "minuta":
        aviso = documento.add_paragraph()
        aviso.add_run(
            "MINUTA PARA REVISÃO — não constitui decisão judicial válida até ser "
            "revisada, editada e assinada pelo juiz responsável."
        ).bold = True

    _adicionar_markdown(documento, resultado.documento)

    documento.add_heading("Notas da revisão automática", level=1)
    _adicionar_markdown(documento, resultado.revisao)

    fontes = resultado.fontes
    if fontes:
        documento.add_heading("Fontes de jurisprudência (busca na web)", level=1)
        for fonte in fontes:
            paragrafo = documento.add_paragraph(style="List Bullet")
            if fonte.titulo:
                paragrafo.add_run(f"{fonte.titulo} — ").bold = True
            paragrafo.add_run(fonte.url)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nome_arquivo = f"{titulo.replace(' ', '_')}_{nome_caso}_{timestamp}.docx"
    caminho_final = pasta_saida / nome_arquivo
    documento.save(caminho_final)
    return caminho_final


if __name__ == "__main__":
    # Depuração offline: renderiza um Markdown de amostra e salva em /tmp.
    import sys

    amostra = (
        "# Título com **negrito** dentro\n\n"
        "Parágrafo com **negrito**, *itálico*, ***os dois*** e `código`.\n\n"
        "Marcador ** não pareado fica literal.\n\n"
        "## Lista numerada\n"
        "1. Primeiro item com **negrito**\n"
        "2) Segundo item\n"
        "   1. Subitem numerado\n\n"
        "### Lista com marcador\n"
        "- Item com *itálico*\n"
        "  - Subitem\n"
        "* Item com asterisco\n\n"
        "> Citação em bloco com **destaque**.\n\n"
        "---\n\n"
        "Parágrafo final após separador.\n"
    )
    if len(sys.argv) > 1:
        amostra = Path(sys.argv[1]).read_text(encoding="utf-8")

    doc = Document()
    _adicionar_markdown(doc, amostra)
    destino = Path("/tmp/amostra_docx_writer.docx")
    doc.save(destino)
    print(f"Amostra renderizada em {destino}")
