"""Interface do motor de OCR - permite trocar o motor sem tocar no pipeline."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class OCREngine(ABC):
    @abstractmethod
    def pdf_para_texto(self, caminho_pdf: Path) -> str:
        """Converte um PDF escaneado em texto/Markdown, uma página por vez."""
        raise NotImplementedError
