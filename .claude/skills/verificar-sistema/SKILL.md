---
name: verificar-sistema
description: Como verificar cada parte do sistema de ponta a ponta (OCR, cache, pipeline, providers, GUI, .docx) antes de marcar uma tarefa como concluída. Use ao terminar qualquer implementação ou ao investigar um comportamento errado.
---

# Verificação do Sistema

Nenhuma tarefa do projeto é "concluída" sem verificação executada de verdade (não só typecheck). Roteiro por componente:

## OCR local (`ocr/local.py`)

```bash
uv run python -m ia_judicial.ocr.local caminho/para/um_pdf_escaneado.pdf
```
- Inspecionar o texto extraído: **acentuação em português** correta? Ordem de leitura das colunas/parágrafos razoável?
- Se não houver PDF escaneado de teste no repositório, gerar um: criar um PDF a partir de uma imagem de texto (ex.: renderizar texto em imagem com PIL e embutir num PDF via PyMuPDF) — isso simula um processo digitalizado.

## Cache de conversão (`pipeline/conversao.py`)

- Rodar a conversão **duas vezes** com o mesmo PDF; a segunda deve logar acerto de cache e ser quase instantânea (sem OCR).
- Confirmar que o arquivo `cache/<sha256>.md` existe e que alterar 1 byte do PDF gera novo hash (novo arquivo).

## Providers

- Gemini e Claude testados com uma chamada mínima cada (ver skill `provedores-llm`).
- **Claude:** na 2ª chamada com o mesmo prompt de sistema, `usage.cache_read_input_tokens > 0`. Se 0, há invalidador silencioso no prompt — investigar antes de seguir.
- Sem chave configurada: o erro deve ser uma mensagem clara ("configure a chave em ..."), nunca um traceback cru.

## Pipeline completo (sem GUI)

```bash
uv run python -m ia_judicial.pipeline.runner --pdf teste.pdf --modo analise --provedor gemini
```
(ou equivalente que o runner expuser). Verificar:
- As etapas rodam na ordem: conversão → análise → redação → revisão.
- O texto final não cita nada que não esteja nos autos (checagem manual por amostragem).
- Rodar nos **dois modos** (analise/minuta) e nos **dois provedores**.

## Saída .docx

- Abrir o `.docx` gerado (LibreOffice no Linux serve) — títulos, parágrafos e acentuação corretos.
- O arquivo vai para a pasta de saída configurada, com nome que identifique o caso e o modo.

## GUI

```bash
uv run main.py
```
- A janela abre; selecionar PDFs, escolher modo/provedor, rodar — a UI **não pode congelar** durante o processamento (pipeline em thread).
- Barra de progresso avança conforme as etapas; erro de API aparece como diálogo legível.
- Primeira execução sem `config.json`: abre o diálogo de configuração de chaves.

## Build Windows (tarefa 6)

- O workflow roda em `windows-latest` e publica o `.exe` como artifact.
- Não tentar rodar PyInstaller para Windows a partir do Linux — não funciona (sem cross-compile). Localmente, no máximo validar que `pyinstaller --onefile --windowed main.py` monta um binário Linux sem erro de imports escondidos (hidden imports do RapidOCR/onnxruntime são a falha mais provável — se o binário falhar ao abrir, começar por aí).
