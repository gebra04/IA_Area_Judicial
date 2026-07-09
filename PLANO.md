# Plano — IA Área Judicial (v1)

## Contexto

Sistema para auxiliar **um juiz** (usuário leigo em computação, Windows): ele seleciona PDFs de um caso numa janela simples, clica um botão, e recebe um documento de resposta. Desenvolvimento em Linux (`~/Projetos_Pessoais/IA_Area_Judicial`, repositório `uv` recém-criado, Python 3.12). Decisões já tomadas com o usuário:

- **Distribuição:** opção A — executável Windows autônomo (.exe), sem servidor, sem custo de infraestrutura.
- **Provedores de IA:** suportar **Gemini E Claude** via API (troca configurável). Gemini tem camada gratuita → padrão para minimizar custo; Claude opcional onde a qualidade compensar.
- **Output:** dois modos, o juiz escolhe: (1) **Análise do caso** (resumo dos fatos, questões jurídicas, fundamentação sugerida) ou (2) **Minuta de decisão** — ambos em **.docx**.
- **PDFs de entrada:** digitalizados (escaneados) → precisa de OCR. **Decisão: OCR 100% local com RapidOCR + PyMuPDF** (sem depender de IA nem de binários externos). Converter **PDF → texto/Markdown** uma única vez e cachear, para minimizar custo de tokens nas consultas seguintes.
- **Jurisprudência (RAG):** fora da v1, mas a arquitetura deve deixar o encaixe pronto para uma **base local de decisões do juiz** na v2.
- **Arquitetura de orquestração:** pipeline sequencial (decisão registrada na nota Obsidian do projeto) — não multiagentes.
- **Interface:** janela simples (selecionar PDFs + botão + progresso), Tkinter (stdlib, empacota bem).

## Arquitetura

```
GUI (Tkinter)
  └─> Pipeline (sequencial, etapas explícitas)
        1. Ingestão      – valida os PDFs selecionados
        2. Conversão     – PDF escaneado → texto (OCR local: PyMuPDF renderiza páginas → RapidOCR), com cache
        3. Análise       – extrai fatos, partes, pedidos, questões jurídicas (LLM)
        4. [v2: Pesquisa] – stub/interface pronta; RAG na base local do juiz
        5. Redação       – gera Análise OU Minuta, conforme modo escolhido (LLM)
        6. Revisão       – segunda passada do LLM confere coerência/citações
        7. Saída         – gera .docx (python-docx) e abre para o juiz
  └─> Providers (abstração LLM)
        - GeminiProvider (google-genai)  ← padrão (free tier)
        - ClaudeProvider (anthropic)
  └─> Config (chaves de API, provedor padrão, pasta de saída)
```

### Estrutura de diretórios

```
IA_Area_Judicial/
├── pyproject.toml            # deps: google-genai, anthropic, python-docx, pymupdf, rapidocr-onnxruntime
├── main.py                   # entry point → abre a GUI
├── src/ia_judicial/
│   ├── config.py             # carrega/salva config.json (chaves, provedor, idioma)
│   ├── providers/
│   │   ├── base.py           # LLMProvider (interface: generate())
│   │   ├── gemini.py         # GeminiProvider
│   │   └── claude.py         # ClaudeProvider (com prompt caching)
│   ├── ocr/
│   │   ├── base.py           # OCREngine (interface: pdf_para_texto()) — permite trocar o motor
│   │   └── local.py          # PyMuPDF (render páginas) + RapidOCR (reconhecimento)
│   ├── pipeline/
│   │   ├── runner.py         # orquestra as etapas em sequência, reporta progresso
│   │   ├── conversao.py      # usa OCREngine + cache (hash do arquivo → .md em cache/)
│   │   ├── analise.py        # etapa de análise (prompt congelado)
│   │   ├── pesquisa.py       # STUB v2: interface RetrievalBase (busca em base local)
│   │   ├── redacao.py        # etapa de redação (modo análise | minuta)
│   │   └── revisao.py        # etapa de revisão
│   ├── output/docx_writer.py # monta o .docx final
│   └── gui/app.py            # janela Tkinter: PDFs, modo, provedor, progresso
├── prompts/                  # prompts de sistema em arquivos .md (congelados p/ caching)
│   ├── analise.md
│   ├── redacao_analise.md
│   ├── redacao_minuta.md
│   └── revisao.md
└── .github/workflows/build-windows.yml  # PyInstaller no runner windows-latest
```

## Decisões técnicas e justificativas

1. **OCR 100% local: RapidOCR + PyMuPDF (decisão do usuário).** Sem dependência de IA para OCR e sem binários externos (Tesseract/Poppler exigiriam empacotar executáveis no .exe): PyMuPDF renderiza cada página do PDF em imagem e o RapidOCR (ONNX, pip puro) reconhece o texto — ambos empacotam no PyInstaller como libs Python comuns. Custo zero, funciona offline. O resultado é cacheado (`cache/<sha256-do-pdf>.md`), então cada PDF é convertido **uma vez**. A interface `OCREngine` isola o motor — dá para adicionar um `AIOCREngine` (Gemini vision) depois sem tocar no pipeline, se a qualidade em scans ruins exigir.
2. **Config em `config.json` ao lado do .exe** (ou `%APPDATA%`), com diálogo de configuração na primeira execução (colar chaves de API). As chaves ficam na máquina do juiz — documentar o risco; usar chave Gemini gratuita dedicada e chave Claude com limite de gasto configurado no console.
3. **Prompts congelados em arquivos** — pré-requisito do prompt caching (Claude) e da auditabilidade: conteúdo volátil (o caso) sempre ao final. Ver nota Obsidian [[Prompt Caching]].
4. **Empacotamento:** PyInstaller **não cruza-compila** — o .exe precisa ser gerado num Windows. Solução sem custo: GitHub Actions com runner `windows-latest` (grátis para repositório público; minutos gratuitos limitados em privado). `pyinstaller --onefile --windowed`. Durante o desenvolvimento, o app roda normal no Linux (`uv run main.py`).
5. **Preparação para v2 (RAG local):** `pesquisa.py` define a interface `RetrievalBase.buscar(consulta) -> list[Trecho]` e o runner já tem o ponto de encaixe (etapa opcional, desligada na v1). Na v2, implementa-se com embeddings sobre a pasta de decisões do juiz.
6. **Revisão como etapa separada** — controle de qualidade antes de entregar (checa se citações no texto existem nos autos, coerência). Na v1 é uma segunda chamada LLM com prompt de revisor.

## Ordem de implementação

1. `config.py` + `providers/` (base, gemini, claude) — testável via script simples.
2. `ocr/local.py` + `conversao.py` (OCR local → texto + cache) — testar com um PDF escaneado real, conferir qualidade do texto em português.
3. Etapas `analise.py`, `redacao.py`, `revisao.py` + `runner.py` + prompts iniciais.
4. `docx_writer.py` — saída .docx com formatação básica (títulos, parágrafos).
5. `gui/app.py` — janela Tkinter com seleção de PDFs, modo (Análise/Minuta), provedor, barra de progresso (pipeline roda em thread para não travar a UI).
6. Workflow GitHub Actions para gerar o .exe.
7. Documentar no README: instalação das chaves, uso pelo juiz, build.

## Verificação

- **Local (Linux):** `uv run main.py` abre a GUI; rodar o pipeline com um PDF escaneado de teste e conferir o .docx gerado nos dois modos e nos dois provedores.
- **OCR:** rodar `ocr/local.py` num PDF escaneado em português e inspecionar o texto extraído (acentuação, ordem de leitura).
- **Cache:** rodar duas vezes com o mesmo PDF e confirmar que a 2ª execução não refaz OCR (log) — e, no Claude, conferir `cache_read_input_tokens > 0`.
- **Windows:** baixar o .exe do artifact do GitHub Actions e testar numa máquina/VM Windows (seleção de PDF, progresso, .docx abre no Word).

## Fora de escopo (v1)

- Pesquisa de jurisprudência/RAG (v2 — interface pronta).
- Assinatura digital de código do .exe (Windows SmartScreen vai alertar "editor desconhecido"; instruir o juiz a clicar "Executar assim mesmo").
- Processamento em lote de múltiplos casos simultâneos.

---

## Revisão v1.1 (jul/2026) — pós-feedback do teste real no Windows

Feedback do juiz: o sistema propunha fundamentação para questões **já resolvidas**; a formatação do .docx quebrava com `**`; faltava identificar a fase processual e o pendente; faltava analisar a sentença existente; faltava jurisprudência da internet; e todos os PDFs viravam um único arquivo quando cada PDF é um processo distinto.

### Pipeline revisado (por PDF)

```
executar_lote(pdfs, modo, provedor, buscar_jurisprudencia, ...)
  para cada PDF (processo distinto):
    1. conversao       – OCR/cache individual
    2. triagem         – classifica fase (conhecimento|interlocutoria|recursal|execucao)
                         + o que está PENDENTE + sentença nos autos (LLM)
    3. analise         – guiada pela triagem; foca no pendente; disseca sentença se houver
    4. jurisprudencia  – OPCIONAL: busca web nativa do LLM (Gemini grounding /
                         Claude web search) p/ questões pendentes, com fontes/URLs
    5. redacao         – prompt por modo; na minuta, por fase (4 prompts)
    6. revisao         – confere fontes das citações e escopo restrito ao pendente
    7. docx            – 1 arquivo por PDF, salvo assim que o caso conclui
```

### Decisões registradas

- **1 .docx por PDF** — cada PDF é um processo; `executar_pipeline` roda um caso, `executar_lote` é o laço explícito por cima (mantém o pipeline sequencial auditável). Um PDF que falha **não aborta o lote**; `converter_pdfs` (concatenação) foi removido.
- **`LLMProvider.generate_com_busca`** (método novo, retorna `RespostaComFontes` com texto + fontes) em vez de flag em `generate` — retorno diferente, zero risco de regressão nas etapas existentes.
- **Busca web OFF por padrão** (Claude cobra por busca; Gemini grounding tem cota free separada); toggle persistido em `config.json` (`buscar_jurisprudencia`).
- **Exceção controlada ao anti-alucinação:** os prompts de redação só podem citar jurisprudência que conste na seção "Jurisprudência encontrada (fontes da web)" do material, sempre com URL; sem essa seção, nenhuma citação. A revisão confere isso.
- **Análise: prompt único parametrizado** pela triagem (fase entra como conteúdo volátil — não quebra congelamento/caching). **Minuta: 4 prompts por fase** (o gênero textual muda). Escolher entre arquivos congelados não quebra caching.
- **Triagem que não parseia:** 1 retry, depois erro legível — nunca fallback silencioso de fase.
- **docx_writer** reescrito em duas camadas (inline + bloco): negrito/itálico/código em qualquer contexto, listas numeradas, citações, separadores; `**` não pareado fica literal. Cabeçalho traz a fase; seção final lista as fontes de jurisprudência.
