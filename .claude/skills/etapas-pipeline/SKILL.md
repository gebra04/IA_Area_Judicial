---
name: etapas-pipeline
description: Convenções para criar ou modificar etapas do pipeline (triagem, análise, jurisprudência, redação, revisão, pesquisa) e seus prompts. Use ao trabalhar em src/ia_judicial/pipeline/ ou em prompts/*.md.
---

# Etapas do Pipeline

O sistema é um **pipeline sequencial e auditável** — não multiagentes. Cada etapa é uma função/classe explícita; a ordem é fixa no `runner.py`. Essa decisão é de arquitetura (auditabilidade jurídica) — não introduza delegação dinâmica ou "agentes que decidem o fluxo".

## Fluxo (v1.1) — por PDF

Cada PDF selecionado é **um processo distinto** e gera um `.docx` próprio:

```
conversao -> triagem -> analise -> [jurisprudencia opcional] -> redacao -> revisao -> docx
```

`executar_pipeline` roda um caso; `executar_lote` itera os PDFs (provider criado uma vez, reutilizado — maximiza cache). Um PDF que falha não aborta o lote; dentro de um caso, uma etapa que falha aborta o caso com `ErroPipeline` descritivo.

## Contrato de uma etapa

1. **Recebe** dados estruturados das etapas anteriores (ex.: a Análise recebe a triagem + o Markdown dos autos).
2. **Carrega seu prompt congelado** de `prompts/<etapa>.md` — nunca escrever prompt inline no código.
3. **Chama** `provider.generate(system=prompt, conteudo=dado_do_caso)` (ou `generate_com_busca` só na etapa de jurisprudência).
4. **Devolve** o resultado para o runner, que o passa adiante e reporta progresso via callback.

## Triagem (primeira etapa LLM)

Classifica a fase (`conhecimento | interlocutoria | recursal | execucao`), o que está **pendente de decisão agora**, o que **já foi resolvido** (não redecide!) e se há **sentença nos autos**. A resposta começa com duas linhas de máquina (`FASE:` / `SENTENCA_NOS_AUTOS:`); parse tolerante, com **1 retry e depois erro legível — nunca fallback silencioso de fase**. A fase escolhe o prompt da minuta.

## Jurisprudência (etapa opcional)

`pipeline/jurisprudencia.py` usa `provider.generate_com_busca` (busca web nativa: Gemini grounding / Claude web search). Desligada por padrão (custo/cota); toggle na GUI persistido em `config.json`. Saída na seção padronizada `## Jurisprudência encontrada (fontes da web)` — as etapas seguintes referenciam esse título literal.

## Regras dos prompts (`prompts/*.md`)

- **Congelados:** nada de f-string com data/hora, nome do juiz, IDs ou qualquer valor que mude entre execuções — isso quebra o prompt caching do Claude e dificulta auditoria. O conteúdo do caso entra como `conteudo`, sempre **depois** do prompt. Conteúdo volátil (ex.: o relatório de triagem) entra no `conteudo`, nunca no prompt.
- **Escolher entre arquivos congelados é permitido** (ex.: 4 prompts de minuta por fase) — cada arquivo é um prefixo estável próprio e não quebra caching.
- **Em português**, direcionados ao domínio jurídico brasileiro.
- **Anti-alucinação (crítico neste domínio):** todo prompt de etapa que gera texto jurídico deve conter instrução explícita do tipo: *"Baseie-se exclusivamente no conteúdo dos autos fornecidos. Se uma informação necessária não estiver nos autos, diga isso explicitamente em vez de supor."*
- **Exceção controlada — jurisprudência da busca:** os prompts de redação só podem citar precedentes que constem na seção "Jurisprudência encontrada (fontes da web)" do material fornecido, sempre com fonte/URL. Se a seção não existir (busca desligada), nenhuma citação de jurisprudência é permitida. Esse texto congelado funciona nos dois estados do toggle.
- **Foco no pendente:** análise e redação só propõem fundamentação/decisão para as questões **pendentes** da triagem — o já resolvido é apenas registrado no histórico.
- O prompt da **Revisão** manda conferir: (a) afirmações de fato têm respaldo nos autos; (b) coerência entre fatos e conclusão; (c) incertezas apontadas, não mascaradas; (d) toda citação de jurisprudência tem correspondência exata na seção da busca, com fonte; (e) o documento se limita ao pendente da triagem.

## Modos de saída

- `redacao_analise.md` — documento de apoio (único, serve a todas as fases).
- `redacao_minuta_<fase>.md` — 4 prompts, um por fase (sentença ≠ interlocutória ≠ recursal ≠ execução). Todos deixam claro no texto gerado que é **minuta para revisão humana**, nunca decisão final.

## Pesquisa RAG local (v2 — não implementar agora)

`pesquisa.py` contém apenas a interface `RetrievalBase.buscar(consulta) -> list[Trecho]` para a futura base local de decisões do juiz. Não confundir com `jurisprudencia.py` (busca web, já implementada). Não remover o stub.

## Progresso e erros

- O runner reporta progresso por callback `on_progress(etapa: str, fracao_global: float, rotulo: str)` — `rotulo` identifica o arquivo do lote (ex.: `"2/3 · caso.pdf"`); a GUI depende disso.
- Se uma etapa falha, o caso para com erro descritivo (qual etapa, qual causa) — o pipeline **não** tenta "se virar" pulando etapas; auditabilidade > resiliência silenciosa. Entre casos do lote, a falha de um PDF não impede os demais.
