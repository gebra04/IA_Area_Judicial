---
name: etapas-pipeline
description: Convenções para criar ou modificar etapas do pipeline (análise, redação, revisão, pesquisa) e seus prompts. Use ao trabalhar em src/ia_judicial/pipeline/ ou em prompts/*.md.
---

# Etapas do Pipeline

O sistema é um **pipeline sequencial e auditável** — não multiagentes. Cada etapa é uma função/classe explícita; a ordem é fixa no `runner.py`. Essa decisão é de arquitetura (auditabilidade jurídica) — não introduza delegação dinâmica ou "agentes que decidem o fluxo".

## Contrato de uma etapa

Toda etapa segue o mesmo formato:

1. **Recebe** um dado estruturado da etapa anterior (ex.: a Análise recebe o Markdown dos autos; a Redação recebe o resultado da Análise).
2. **Carrega seu prompt congelado** de `prompts/<etapa>.md` — nunca escrever prompt inline no código.
3. **Chama** `provider.generate(system=prompt, conteudo=dado_do_caso)`.
4. **Devolve** o resultado para o runner, que o passa adiante e reporta progresso via callback.

## Regras dos prompts (`prompts/*.md`)

- **Congelados:** nada de f-string com data/hora, nome do juiz, IDs ou qualquer valor que mude entre execuções — isso quebra o prompt caching do Claude e dificulta auditoria. O conteúdo do caso entra como `conteudo`, sempre **depois** do prompt.
- **Em português**, direcionados ao domínio jurídico brasileiro.
- **Anti-alucinação (crítico neste domínio):** todo prompt de etapa que gera texto jurídico deve conter instrução explícita do tipo: *"Baseie-se exclusivamente no conteúdo dos autos fornecidos. Não cite leis, súmulas, jurisprudência ou precedentes que não estejam presentes no material. Se uma informação necessária não estiver nos autos, diga isso explicitamente em vez de supor."*
- O prompt da **Revisão** deve mandar conferir: (a) toda citação feita na Redação existe nos autos; (b) coerência entre fatos e conclusão; (c) apontar incertezas em vez de mascará-las.

## Modos de saída

A etapa de Redação tem dois prompts distintos (o modo vem da GUI):
- `redacao_analise.md` — documento de apoio: resumo dos fatos, partes, pedidos, questões jurídicas, sugestões de fundamentação.
- `redacao_minuta.md` — rascunho de decisão para o juiz revisar. Deve deixar claro no texto gerado que é **minuta para revisão humana**, nunca decisão final.

## Pesquisa (v2 — não implementar agora)

`pesquisa.py` contém apenas a interface:

```python
class RetrievalBase(ABC):
    @abstractmethod
    def buscar(self, consulta: str) -> list[Trecho]: ...
```

O runner tem o ponto de encaixe desligado por padrão. Não implementar RAG na v1; não remover o stub.

## Progresso e erros

- O runner reporta progresso por callback (`on_progress(etapa: str, fracao: float)`) — a GUI depende disso.
- Se uma etapa falha, o runner para e devolve erro descritivo (qual etapa, qual causa) — o pipeline **não** tenta "se virar" pulando etapas; auditabilidade > resiliência silenciosa.
