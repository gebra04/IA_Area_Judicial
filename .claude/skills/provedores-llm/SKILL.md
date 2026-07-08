---
name: provedores-llm
description: Como implementar e modificar os provedores de LLM (Gemini e Claude) deste projeto — SDKs corretos, modelos, prompt caching, tratamento de erros e controle de custo. Use ao trabalhar em src/ia_judicial/providers/ ou em qualquer código que chame as APIs de IA.
---

# Provedores de LLM (Gemini e Claude)

Este projeto usa **dois provedores atrás de uma interface comum** (`LLMProvider` em `providers/base.py`). Nunca acople código de pipeline a um provedor específico — as etapas chamam `provider.generate(...)` e não sabem qual API está por trás.

## Interface

```python
class LLMProvider(ABC):
    @abstractmethod
    def generate(self, system: str, conteudo: str) -> str:
        """system = prompt congelado (de prompts/*.md); conteudo = material volátil do caso."""
```

Regra de ouro herdada do planejamento: **prompt de sistema congelado primeiro, conteúdo volátil por último**. Isso vale para os dois provedores (no Claude é pré-requisito do caching; em ambos é pré-requisito de auditabilidade).

## Claude (SDK `anthropic`)

- Modelos: usar `claude-sonnet-5` como padrão do provedor (bom custo/qualidade); `claude-opus-4-8` apenas se configurado explicitamente para revisão/qualidade máxima. **Nunca inventar IDs de modelo nem anexar sufixos de data.**
- **Prompt caching é obrigatório** neste projeto (objetivo: custo mínimo):
  ```python
  response = client.messages.create(
      model="claude-sonnet-5",
      max_tokens=16000,
      system=[{
          "type": "text",
          "text": prompt_congelado,          # nunca interpolar data/ID aqui
          "cache_control": {"type": "ephemeral"},
      }],
      messages=[{"role": "user", "content": conteudo_do_caso}],
  )
  ```
- Verificação de caching em testes: `response.usage.cache_read_input_tokens > 0` a partir da 2ª chamada com o mesmo prefixo. Se ficar sempre 0, há um invalidador silencioso (timestamp/ID no prompt) — corrija o prompt, não ignore.
- Respostas longas (minuta pode ser grande): se `max_tokens > ~16000`, usar `client.messages.stream(...)` + `get_final_message()` para evitar timeout do SDK.
- `response.content` é uma lista de blocos — extrair texto com `next(b.text for b in response.content if b.type == "text")`, nunca `response.content[0].text` direto.
- Erros: capturar exceções tipadas do SDK (`anthropic.RateLimitError`, `anthropic.APIStatusError`, `anthropic.APIConnectionError`) — nunca comparar strings de mensagem. O SDK já faz retry automático de 429/5xx.

## Gemini (SDK `google-genai`)

- Usar o SDK oficial `google-genai` (pacote novo — **não** o antigo `google-generativeai`).
- Modelo padrão: um da família Flash (melhor free tier). Antes de fixar o ID do modelo, **confira a documentação atual** (https://ai.google.dev/gemini-api/docs) — os nomes mudam entre gerações; não escreva de memória.
- Free tier tem limites de requisições/minuto e /dia — tratar erro 429 com espera e mensagem clara na UI ("limite gratuito atingido, tente mais tarde"), nunca deixar a exceção estourar na cara do juiz.
- A chave vem de `config.json` (ver `config.py`), nunca hardcoded.

## Controle de custo (requisito do projeto)

- Gemini é o **padrão**; Claude é opcional/configurável.
- Logar tokens usados por chamada (ambos SDKs expõem usage) — o usuário quer visibilidade de custo.
- Jamais reenviar o PDF/imagem para o LLM: as etapas consomem o **Markdown cacheado** produzido pelo OCR local (ver `ocr/`).

## Teste rápido de um provedor

```bash
uv run python -c "
from ia_judicial.providers.gemini import GeminiProvider
p = GeminiProvider()
print(p.generate('Responda em uma linha.', 'Diga olá.'))
"
```
