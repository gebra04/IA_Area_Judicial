"""Provedor Claude (SDK `anthropic`) - opcional, com prompt caching obrigatório."""

from __future__ import annotations

import anthropic

from ia_judicial.config import Config, carregar_config
from ia_judicial.providers.base import ErroProvedor, LLMProvider

MODELO_PADRAO = "claude-sonnet-5"
MAX_TOKENS = 16000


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

    def generate(self, system: str, conteudo: str) -> str:
        try:
            with self._client.messages.stream(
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
            ) as stream:
                resposta = stream.get_final_message()
        except anthropic.RateLimitError as e:
            raise ErroProvedor(
                "Limite de requisições do Claude atingido. Tente novamente mais tarde."
            ) from e
        except anthropic.APIConnectionError as e:
            raise ErroProvedor(f"Falha de conexão com o Claude: {e}") from e
        except anthropic.APIStatusError as e:
            raise ErroProvedor(f"Erro na chamada ao Claude: {e}") from e

        uso = resposta.usage
        print(
            f"[claude] tokens: entrada={uso.input_tokens} saída={uso.output_tokens} "
            f"cache_criado={uso.cache_creation_input_tokens} "
            f"cache_lido={uso.cache_read_input_tokens}"
        )

        texto = next((b.text for b in resposta.content if b.type == "text"), None)
        if not texto:
            raise ErroProvedor("O Claude retornou uma resposta vazia.")
        return texto
