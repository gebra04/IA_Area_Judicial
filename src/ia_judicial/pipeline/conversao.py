"""Etapa de conversão: PDF escaneado -> texto/Markdown, com cache por hash do PDF.

Cada PDF é convertido apenas uma vez; o resultado fica em `cache/<sha256>.md`.
Isso minimiza custo, já que a conversão em si não usa nenhuma API de IA.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from ia_judicial.config import DIRETORIO_CACHE
from ia_judicial.ocr.base import OCREngine
from ia_judicial.ocr.local import LocalOCREngine


def _hash_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _caminho_cache(hash_pdf: str) -> Path:
    return DIRETORIO_CACHE / f"{hash_pdf}.md"


def converter_pdf(caminho_pdf: Path, motor: OCREngine | None = None) -> str:
    """Converte um PDF em Markdown, usando o cache quando disponível."""
    motor = motor or LocalOCREngine()
    DIRETORIO_CACHE.mkdir(parents=True, exist_ok=True)

    hash_pdf = _hash_arquivo(caminho_pdf)
    caminho_cache = _caminho_cache(hash_pdf)

    if caminho_cache.exists():
        print(f"[conversao] cache encontrado para {caminho_pdf.name} ({hash_pdf[:8]})")
        return caminho_cache.read_text(encoding="utf-8")

    print(f"[conversao] convertendo {caminho_pdf.name} via OCR (sem cache)")
    texto = motor.pdf_para_texto(caminho_pdf)
    caminho_cache.write_text(texto, encoding="utf-8")
    return texto


def converter_pdfs(caminhos_pdf: list[Path], motor: OCREngine | None = None) -> str:
    """Converte vários PDFs e concatena o resultado, identificando cada documento."""
    motor = motor or LocalOCREngine()
    partes = []
    for caminho in caminhos_pdf:
        texto = converter_pdf(caminho, motor)
        partes.append(f"# Documento: {caminho.name}\n\n{texto}")
    return "\n\n---\n\n".join(partes)
