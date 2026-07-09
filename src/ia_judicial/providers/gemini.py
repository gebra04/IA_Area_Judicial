"""Provedor Gemini (SDK oficial `google-genai`) - padrão do projeto (free tier)."""

from __future__ import annotations

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from ia_judicial.config import Config, carregar_config
from ia_judicial.providers.base import (
    ErroProvedor,
    Fonte,
    LLMProvider,
    RespostaComFontes,
)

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

    def _chamar(self, system: str, conteudo: str, com_busca: bool):
        config_geracao = genai_types.GenerateContentConfig(
            system_instruction=system,
            tools=(
                [genai_types.Tool(google_search=genai_types.GoogleSearch())]
                if com_busca
                else None
            ),
        )
        try:
            return self._client.models.generate_content(
                model=self._modelo,
                contents=conteudo,
                config=config_geracao,
            )
        except genai_errors.ClientError as e:
            if getattr(e, "code", None) == 429:
                mensagem = "Limite gratuito do Gemini atingido. Tente novamente mais tarde"
                if com_busca:
                    mensagem += " ou desligue a pesquisa de jurisprudência"
                raise ErroProvedor(mensagem + ".") from e
            raise ErroProvedor(f"Erro na chamada ao Gemini: {e}") from e
        except genai_errors.ServerError as e:
            raise ErroProvedor(f"Servidor do Gemini indisponível: {e}") from e

    @staticmethod
    def _logar_uso(resposta) -> None:
        uso = resposta.usage_metadata
        if uso is not None:
            print(
                f"[gemini] tokens: entrada={uso.prompt_token_count} "
                f"saída={uso.candidates_token_count}"
            )

    def generate(self, system: str, conteudo: str) -> str:
        resposta = self._chamar(system, conteudo, com_busca=False)
        self._logar_uso(resposta)
        if not resposta.text:
            raise ErroProvedor("O Gemini retornou uma resposta vazia.")
        return resposta.text

    def generate_com_busca(self, system: str, conteudo: str) -> RespostaComFontes:
        resposta = self._chamar(system, conteudo, com_busca=True)
        self._logar_uso(resposta)

        if not resposta.text:
            raise ErroProvedor("O Gemini retornou uma resposta vazia na busca web.")

        # As URIs do grounding são redirecionamentos do Google (não o link direto
        # do tribunal); o título costuma indicar o domínio de origem.
        fontes: list[Fonte] = []
        urls_vistas: set[str] = set()
        candidato = resposta.candidates[0] if resposta.candidates else None
        metadata = getattr(candidato, "grounding_metadata", None)
        for chunk in getattr(metadata, "grounding_chunks", None) or []:
            web = getattr(chunk, "web", None)
            if web is None:
                continue
            url = web.uri or ""
            if url and url not in urls_vistas:
                urls_vistas.add(url)
                fontes.append(Fonte(titulo=web.title or "", url=url))

        return RespostaComFontes(texto=resposta.text, fontes=fontes)
