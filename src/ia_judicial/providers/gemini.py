"""Provedor Gemini (SDK oficial `google-genai`) - padrão do projeto (free tier)."""

from __future__ import annotations

from google import genai
from google.genai import errors as genai_errors

from ia_judicial.config import Config, carregar_config
from ia_judicial.providers.base import ErroProvedor, LLMProvider

MODELO_PADRAO = "gemini-flash-latest"


class GeminiProvider(LLMProvider):
    def __init__(self, config: Config | None = None):
        config = config or carregar_config()
        if not config.chave_gemini:
            raise ErroProvedor(
                "Chave da API Gemini não configurada. "
                "Abra as configurações do aplicativo e cole sua chave."
            )
        self._modelo = config.modelo_gemini or MODELO_PADRAO
        self._client = genai.Client(api_key=config.chave_gemini)

    def generate(self, system: str, conteudo: str) -> str:
        try:
            resposta = self._client.models.generate_content(
                model=self._modelo,
                contents=conteudo,
                config=genai.types.GenerateContentConfig(system_instruction=system),
            )
        except genai_errors.ClientError as e:
            if getattr(e, "code", None) == 429:
                raise ErroProvedor(
                    "Limite gratuito do Gemini atingido. Tente novamente mais tarde "
                    "ou configure a chave do Claude como alternativa."
                ) from e
            raise ErroProvedor(f"Erro na chamada ao Gemini: {e}") from e
        except genai_errors.ServerError as e:
            raise ErroProvedor(f"Servidor do Gemini indisponível: {e}") from e

        uso = resposta.usage_metadata
        if uso is not None:
            print(
                f"[gemini] tokens: entrada={uso.prompt_token_count} "
                f"saída={uso.candidates_token_count}"
            )

        if not resposta.text:
            raise ErroProvedor("O Gemini retornou uma resposta vazia.")
        return resposta.text
