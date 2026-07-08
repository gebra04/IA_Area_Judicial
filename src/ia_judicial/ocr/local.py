"""OCR 100% local: PyMuPDF renderiza páginas do PDF, RapidOCR reconhece o texto.

Sem dependência de IA nem de binários externos (Tesseract/Poppler) - ambos
empacotam no PyInstaller como bibliotecas Python comuns.

Limitação conhecida: o modelo de reconhecimento padrão do RapidOCR
(ch_PP-OCRv4, treinado majoritariamente em chinês/inglês) ocasionalmente
perde acentos e cedilhas do português em fontes/scans de baixa qualidade.
O texto é ainda assim consumível pelo LLM na etapa de análise. Se a
qualidade em scans ruins exigir mais, a interface `OCREngine` permite
plugar um motor alternativo (ex.: um `AIOCREngine` com visão de LLM) sem
tocar no pipeline.
"""

from __future__ import annotations

import sys
from pathlib import Path

import fitz  # PyMuPDF
import numpy as np
from rapidocr_onnxruntime import RapidOCR

from ia_judicial.ocr.base import OCREngine

DPI_RENDERIZACAO = 200


class LocalOCREngine(OCREngine):
    def __init__(self):
        self._ocr = RapidOCR()

    def pdf_para_texto(self, caminho_pdf: Path) -> str:
        partes: list[str] = []
        with fitz.open(caminho_pdf) as documento:
            for numero_pagina, pagina in enumerate(documento, start=1):
                imagem = self._renderizar_pagina(pagina)
                texto_pagina = self._reconhecer_texto(imagem)
                partes.append(f"## Página {numero_pagina}\n\n{texto_pagina}")
        return "\n\n".join(partes)

    def _renderizar_pagina(self, pagina: fitz.Page) -> np.ndarray:
        matriz = fitz.Matrix(DPI_RENDERIZACAO / 72, DPI_RENDERIZACAO / 72)
        pixmap = pagina.get_pixmap(matrix=matriz, colorspace=fitz.csRGB)
        imagem = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(
            pixmap.height, pixmap.width, pixmap.n
        )
        return imagem

    def _reconhecer_texto(self, imagem: np.ndarray) -> str:
        resultado, _ = self._ocr(imagem)
        if not resultado:
            return ""
        # Ordena por ordem de leitura: linha (topo do box) e depois coluna (esquerda do box).
        linhas_ordenadas = sorted(resultado, key=lambda item: (item[0][0][1], item[0][0][0]))
        return "\n".join(texto for _, texto, _ in linhas_ordenadas)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: uv run python -m ia_judicial.ocr.local caminho/para/arquivo.pdf")
        sys.exit(1)
    caminho = Path(sys.argv[1])
    texto = LocalOCREngine().pdf_para_texto(caminho)
    print(texto)
