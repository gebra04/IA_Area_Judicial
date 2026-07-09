"""Configuração do aplicativo: chaves de API, provedor padrão, pasta de saída.

Fica em `config.json` ao lado do executável (ou do repositório, em dev).
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


def _diretorio_base() -> Path:
    """Pasta onde o .exe (ou o script, em dev) está - onde config.json e cache/ ficam."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def _diretorio_recursos() -> Path:
    """Pasta de recursos empacotados e somente-leitura (ex.: prompts/*.md).

    Dentro do .exe --onefile, os recursos ficam extraídos em sys._MEIPASS,
    não ao lado do executável.
    """
    base = getattr(sys, "_MEIPASS", None)
    if base is not None:
        return Path(base)
    return Path(__file__).resolve().parent.parent.parent


CAMINHO_CONFIG = _diretorio_base() / "config.json"
DIRETORIO_CACHE = _diretorio_base() / "cache"
DIRETORIO_SAIDA_PADRAO = _diretorio_base() / "saida"
DIRETORIO_PROMPTS = _diretorio_recursos() / "prompts"

PROVEDORES_VALIDOS = ("gemini", "claude")


@dataclass
class Config:
    provedor_padrao: str = "gemini"
    chave_gemini: str = ""
    chave_claude: str = ""
    pasta_saida: str = str(DIRETORIO_SAIDA_PADRAO)
    modelo_gemini: str = "gemini-flash-latest"
    modelo_claude: str = "claude-sonnet-5"
    buscar_jurisprudencia: bool = False

    def chave_do_provedor(self, provedor: str) -> str:
        if provedor == "gemini":
            return self.chave_gemini
        if provedor == "claude":
            return self.chave_claude
        raise ValueError(f"Provedor desconhecido: {provedor!r}")

    def configurada(self) -> bool:
        """Há ao menos uma chave de API preenchida?"""
        return bool(self.chave_gemini or self.chave_claude)


def carregar_config() -> Config:
    if not CAMINHO_CONFIG.exists():
        return Config()
    dados = json.loads(CAMINHO_CONFIG.read_text(encoding="utf-8"))
    campos_validos = {f for f in Config.__dataclass_fields__}
    dados_filtrados = {k: v for k, v in dados.items() if k in campos_validos}
    return Config(**dados_filtrados)


def salvar_config(config: Config) -> None:
    CAMINHO_CONFIG.write_text(
        json.dumps(asdict(config), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
