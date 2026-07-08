# IA Área Judicial

Sistema para auxiliar **um juiz** (usuário leigo, Windows): seleciona PDFs escaneados de um caso numa janela simples e recebe um `.docx` de resposta (modo **Análise** ou **Minuta de decisão**).

## Regras do projeto

- **Leia `PLANO.md` antes de implementar qualquer coisa** — ele contém a arquitetura aprovada, a estrutura de diretórios, as decisões técnicas com justificativa e a ordem de implementação. Não desvie do plano sem registrar o motivo.
- **Pipeline sequencial, não multiagentes.** As etapas são explícitas e auditáveis (requisito do domínio jurídico).
- **Dois provedores de LLM** atrás da interface `LLMProvider`: Gemini (padrão, free tier) e Claude. Nunca acople código de pipeline a um provedor específico.
- **OCR é 100% local** (PyMuPDF + RapidOCR) — não usar API de IA para OCR. Resultado cacheado por hash do PDF em `cache/`.
- **Prompts ficam em `prompts/*.md`**, nunca inline no código — são congelados (pré-requisito de prompt caching no Claude e de auditabilidade). Conteúdo volátil (o caso) sempre entra ao final do prompt.
- **Custo importa:** o objetivo do usuário é gastar o mínimo possível. Gemini free tier como padrão; no Claude, sempre usar prompt caching e conferir `cache_read_input_tokens` em teste.
- Ambiente de desenvolvimento: Linux + `uv` (Python 3.12). Rodar com `uv run main.py`. O `.exe` Windows é gerado só no CI (GitHub Actions, PyInstaller) — não tentar cruzar-compilar localmente.
- Idioma do código/comentários/UI: **português** (o usuário e o juiz são brasileiros).
