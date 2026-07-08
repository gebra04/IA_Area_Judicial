---
name: empacotar-windows
description: Como gerar o executável Windows (.exe) via PyInstaller no GitHub Actions, incluindo as armadilhas conhecidas (cross-compile impossível, hidden imports do onnxruntime/RapidOCR, tamanho do bundle, SmartScreen). Use ao trabalhar no workflow de build ou ao depurar o .exe gerado.
---

# Empacotamento Windows (.exe)

## Fatos fixos

- **PyInstaller não cruza-compila.** O `.exe` Windows só pode ser gerado num Windows — neste projeto, o runner `windows-latest` do GitHub Actions. Nunca tentar gerar `.exe` a partir do Linux.
- Comando base: `pyinstaller --onefile --windowed --name IA_Judicial main.py`
  - `--windowed`: sem janela de console preta atrás da GUI.
  - `--onefile`: um único arquivo para o juiz (inicia um pouco mais lento — aceitável).

## Workflow (`.github/workflows/build-windows.yml`)

Esqueleto esperado:
1. `runs-on: windows-latest`
2. Instalar uv (`astral-sh/setup-uv`) e `uv sync`
3. `uv run pyinstaller ...`
4. Publicar `dist/IA_Judicial.exe` como artifact (`actions/upload-artifact`)

Disparar em `push` de tag (release) e `workflow_dispatch` (manual) — não a cada commit, para poupar minutos gratuitos.

## Armadilhas conhecidas

- **RapidOCR/onnxruntime:** as falhas mais prováveis do bundle. Os modelos ONNX do RapidOCR são arquivos de dados que o PyInstaller não detecta sozinho — se o `.exe` abrir e o OCR falhar com arquivo não encontrado, adicionar os dados via `--collect-data rapidocr_onnxruntime` (e, se preciso, `--collect-all onnxruntime`). Testar OCR **dentro** do `.exe`, não só no ambiente de dev.
- **Tkinter:** vem no Python padrão do runner; se a GUI não abrir no `.exe`, conferir que o Python do CI não é uma build sem Tk.
- **Caminhos:** dentro do `.exe --onefile`, `__file__` aponta para uma pasta temporária (`sys._MEIPASS`). Recursos empacotados (ex.: `prompts/*.md`) devem ser resolvidos com:
  ```python
  base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
  ```
  e incluídos no build com `--add-data "prompts;prompts"` (separador `;` no Windows).
- **`config.json` e `cache/` NÃO vão dentro do .exe** — são graváveis. Resolver ao lado do executável ou em `%APPDATA%/IA_Judicial/`.
- **SmartScreen:** sem assinatura de código, o Windows avisa "editor desconhecido". Fora de escopo resolver; o README instrui o juiz ("Mais informações → Executar assim mesmo").
- **Antivírus/falso positivo:** PyInstaller `--onefile` ocasionalmente dispara antivírus. Se acontecer na máquina do juiz, alternativa é `--onedir` (pasta em vez de arquivo único) — decisão a tomar só se o problema aparecer.

## Teste do artifact

Baixar o `.exe` do run do Actions e testar em Windows real ou VM: abrir, configurar chave, processar um PDF escaneado, conferir o `.docx`. O OCR é o componente com maior chance de quebrar só no bundle — teste-o explicitamente.
