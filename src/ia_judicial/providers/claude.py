"""Provedor Claude (SDK `anthropic`) - opcional, com prompt caching obrigatório."""

from __future__ import annotations

import anthropic

from ia_judicial.config import Config, carregar_config
from ia_judicial.providers.base import (
    ErroProvedor,
    Fonte,
    LLMProvider,
    RespostaComFontes,
)

MODELO_PADRAO = "claude-sonnet-5"
MAX_TOKENS = 16000
# Teto de custo por chamada: a busca web do Claude é cobrada por 1000 buscas.
MAX_BUSCAS_POR_CHAMADA = 5


class ClaudeProvider(LLMProvider):
    def __init__(self, config: Config | None = None):
        config = config or carregar_config()
        if not config.chave_claude:
            raise ErroProvedor(
                "Chave da API Claude não configurada. "
                "Abra as configurações do aplicativo e cole sua chave."
            )
        self._modelo = config.modelo_claude or MODELO_PADRAO
        self._client = anthropic.Anthropic(api_key=config.chave_claude)

    def _chamar(self, system: str, conteudo: str, tools: list | None = None):
        kwargs = dict(
            model=self._modelo,
            max_tokens=MAX_TOKENS,
            system=[
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": conteudo}],
        )
        if tools is not None:
            kwargs["tools"] = tools
        try:
            with self._client.messages.stream(**kwargs) as stream:
                return stream.get_final_message()
        except anthropic.RateLimitError as e:
            raise ErroProvedor(
                "Limite de requisições do Claude atingido. Tente novamente mais tarde."
            ) from e
        except anthropic.APIConnectionError as e:
            raise ErroProvedor(f"Falha de conexão com o Claude: {e}") from e
        except anthropic.APIStatusError as e:
            raise ErroProvedor(f"Erro na chamada ao Claude: {e}") from e

    @staticmethod
    def _texto_completo(resposta) -> str:
        """Concatena TODOS os blocos de texto (com busca web eles vêm intercalados)."""
        return "".join(b.text for b in resposta.content if b.type == "text")

    def _logar_uso(self, resposta) -> None:
        uso = resposta.usage
        linha = (
            f"[claude] tokens: entrada={uso.input_tokens} saída={uso.output_tokens} "
            f"cache_criado={uso.cache_creation_input_tokens} "
            f"cache_lido={uso.cache_read_input_tokens}"
        )
        server_tools = getattr(uso, "server_tool_use", None)
        if server_tools is not None:
            linha += f" buscas_web={server_tools.web_search_requests}"
        print(linha)

    def generate(self, system: str, conteudo: str) -> str:
        resposta = self._chamar(system, conteudo)
        self._logar_uso(resposta)
        texto = self._texto_completo(resposta)
        if not texto:
            raise ErroProvedor("O Claude retornou uma resposta vazia.")
        return texto

    def generate_com_busca(self, system: str, conteudo: str) -> RespostaComFontes:
        resposta = self._chamar(
            system,
            conteudo,
            tools=[
                {
                    "type": "web_search_20260209",
                    "name": "web_search",
                    "max_uses": MAX_BUSCAS_POR_CHAMADA,
                }
            ],
        )
        self._logar_uso(resposta)

        texto = self._texto_completo(resposta)
        if not texto:
            raise ErroProvedor("O Claude retornou uma resposta vazia na busca web.")

        fontes: list[Fonte] = []
        urls_vistas: set[str] = set()
        for bloco in resposta.content:
            if bloco.type != "text":
                continue
            for citacao in getattr(bloco, "citations", None) or []:
                url = getattr(citacao, "url", None)
                if url and url not in urls_vistas:
                    urls_vistas.add(url)
                    fontes.append(Fonte(titulo=getattr(citacao, "title", "") or "", url=url))

        return RespostaComFontes(texto=texto, fontes=fontes)
