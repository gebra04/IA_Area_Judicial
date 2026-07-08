# IA Área Judicial

Assistente para análise de casos judiciais: você seleciona os PDFs escaneados de um processo, escolhe o modo de resposta, e recebe um documento `.docx` gerado por IA.

Dois modos de saída:
- **Análise do caso** — resumo dos fatos, partes, pedidos, questões jurídicas e sugestões de fundamentação.
- **Minuta de decisão** — rascunho de decisão para revisão do juiz (nunca uma decisão final).

## Uso (juiz)

1. Abra o `IA_Judicial.exe`.
2. Na primeira execução, cole ao menos uma chave de API (Gemini, gratuito, é a opção recomendada) na tela de configuração.
3. Clique em **Adicionar...** e selecione os PDFs do caso.
4. Escolha o modo (**Análise** ou **Minuta**) e o provedor de IA.
5. Clique em **Gerar documento**. Acompanhe a barra de progresso.
6. Ao final, o `.docx` é salvo na pasta de saída configurada e pode ser aberto direto pela janela.

**Aviso do Windows ("editor desconhecido"):** o executável não é assinado digitalmente. Se o Windows exibir um alerta do SmartScreen, clique em "Mais informações" → "Executar assim mesmo".

**Minutas de decisão nunca são definitivas** — sempre revise, edite e assine por sua conta antes de usar.

## Obtendo uma chave de API gratuita (Gemini)

1. Acesse [Google AI Studio](https://aistudio.google.com/) e crie uma chave de API gratuita.
2. Cole a chave na tela de configuração do aplicativo (ícone "Configurar chaves...").

O Claude é opcional, usado apenas se você configurar sua própria chave em [console.anthropic.com](https://console.anthropic.com/).

As chaves ficam salvas em `config.json`, ao lado do executável, na sua própria máquina — nunca são enviadas a nada além da respectiva API de IA.

## Desenvolvimento

Ambiente: Linux + [uv](https://docs.astral.sh/uv/), Python 3.12.

```bash
uv sync
uv run main.py          # abre a GUI
```

Rodar o pipeline sem GUI (debug):

```bash
uv run python -m ia_judicial.pipeline.runner --pdf caso.pdf --modo analise --provedor gemini
```

Testar só o OCR local:

```bash
uv run python -m ia_judicial.ocr.local caso.pdf
```

Ver `PLANO.md` para a arquitetura completa e `.claude/skills/` para as convenções de cada área do código.

### Build do executável Windows

O `.exe` só pode ser gerado num Windows (PyInstaller não cruza-compila). Há duas formas:

**Automática (GitHub Actions):** o workflow `.github/workflows/build-windows.yml` roda num runner Windows, disparado ao criar uma tag `v*` ou manualmente (aba **Actions** do repositório → "Run workflow"). O artifact `IA_Judicial-windows` fica disponível para download ali mesmo.

**Manual (direto numa máquina Windows, ex.: a do próprio juiz):**

1. Instalar o Git: https://git-scm.com/download/win (aceitar as opções padrão do instalador).

2. Instalar o uv — abrir o **PowerShell** e rodar:
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
   Fechar e reabrir o PowerShell depois (para o PATH atualizar). O uv já baixa o Python 3.12 sozinho — não precisa instalar Python separadamente.

3. Clonar o repositório:
   ```powershell
   git clone https://github.com/gebra04/IA_Area_Judicial.git
   cd IA_Area_Judicial
   ```

4. Instalar as dependências (inclui o PyInstaller):
   ```powershell
   uv sync --all-groups
   ```

5. Gerar o `.exe`:
   ```powershell
   uv run pyinstaller --onefile --windowed --name IA_Judicial `
     --add-data "prompts;prompts" `
     --collect-data rapidocr_onnxruntime `
     --collect-all onnxruntime `
     main.py
   ```
   (o backtick `` ` `` é o "continua na próxima linha" do PowerShell — pode colar tudo numa linha só sem eles também.)

   O executável final fica em `dist\IA_Judicial.exe`. Esse é o único arquivo que o juiz precisa usar — pode copiá-lo para a área de trabalho dele, não precisa levar o resto da pasta do projeto.

6. Rodar (duplo-clique em `IA_Judicial.exe`) e configurar a chave de API na tela que abre na primeira execução (ver "Uso (juiz)" acima).

## Estrutura

Ver `PLANO.md` para a árvore de diretórios e as decisões técnicas.

## Fora de escopo (v1)

- Pesquisa de jurisprudência / RAG sobre uma base local de decisões (v2 — interface já preparada em `pipeline/pesquisa.py`).
- Assinatura digital do executável.
- Processamento simultâneo de múltiplos casos.
