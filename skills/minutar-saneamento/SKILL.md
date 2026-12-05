---
name: minutar-saneamento
description: Redige decisão de saneamento e organização do processo (art. 357 do CPC) — questões pendentes, controvérsias de fato e de direito, ônus da prova, provas e perícia (com ou sem AJG), deliberação e providências. Use para minutar ou analisar saneamento.
---

# /minutar-saneamento

Conduz a minuta de decisão de saneamento e organização do processo (art. 357 do CPC). Por padrão, pedidos de minuta completa são coordenados por `$minutar-completa`; redija partes isoladas apenas mediante pedido expresso do usuário.

Não use para: interlocutória geral sem finalidade de saneamento, tutela provisória, embargos, relatório isolado ou sentença.

## Personalização e leitura dos anexos

Siga [personalização do gabinete](../../references/personalizacao.md) e a Fase 0 de [fluxo comum das minutas](../../references/minutas-fluxo.md) (incluindo `$indexar-pdf` somente diante de dificuldade concreta de leitura).

## Fluxo

Siga [fluxo comum das minutas](../../references/minutas-fluxo.md): Fase 0 → Etapa 1 (checkpoint único obrigatório) → registro auditável → Etapa 2 (plano, sem checkpoint) → Etapa 3 (redação). Abaixo, apenas o que é próprio do saneamento.

### Fase 0 — o que identificar

- se a fase postulatória terminou e se houve réplica ou decurso de prazo;
- questões processuais pendentes;
- pedidos de prova das partes e a necessidade de perícia, prova oral, prova documental suplementar, ofícios ou outra diligência;
- **perícia**: se quem a pleiteia tem gratuidade da justiça. Isso define o fluxo: com AJG, remessa ao núcleo/sistema de perícias sob AJG e sem nomeação direta; sem AJG, nomeação direta e adiantamento pela parte;
- controvérsias de fato que dependem de prova e controvérsias de direito relevantes para a sentença.

Processo maduro para julgamento antecipado → alerte o usuário de que o caso pode pedir sentença, salvo orientação expressa para sanear.

### Etapa 1 — análise por blocos

A unidade é o **bloco** do art. 357. "Orientação prévia suficiente" vale bloco a bloco. Peças: inicial, contestação, réplica, manifestações sobre provas, decisões, atas e documentos que afetem a instrução.

- Questões processuais: preliminares, representação, impugnações, competência, ilegitimidade, prescrição, decadência, conexão, chamamento, intervenção de terceiros, incidentes.
- Provas: pertinência, necessidade, utilidade e adequação. Diga expressamente deferir, indeferir ou especificar.
- Ônus da prova: em regra, art. 373, incs. I e II, do CPC. Se propuser redistribuição, explicite o fundamento, o fato abrangido e a parte onerada.

No lugar do formato padrão da Etapa 1, use:

```markdown
### ETAPA 1 — ANÁLISE

**Estado Processual** — [síntese da fase e dos atos relevantes, com Ids.]

**Questões Processuais Pendentes** — [Questão N: síntese, fundamento, encaminhamento.]

**Controvérsias de Fato** — 1. [fato que depende de prova] ...

**Controvérsias de Direito** — 1. [questão jurídica relevante para a sentença] ...

**Atividade Probatória**

| Prova requerida | Parte | Encaminhamento | Justificativa |
|---|---|---|---|
| ... | ... | deferir/indeferir/postergar | ... |

**Ônus da Prova** — [distribuição proposta ou redistribuição.]

**RESUMO**

| Bloco | Encaminhamento proposto | Fundamento principal |
|---|---|---|
| Questões processuais / Fato / Direito / Provas / Ônus | ... | ... |

⚠️ Aguardo confirmação dos encaminhamentos ou instruções antes de prosseguir.
```

Use até três direcionamentos só onde houver dúvida real. Se a solução for técnica e única, apresente-a direto.

### Etapa 2 — plano da minuta

```text
→ {Relatório breve da fase processual} → {Considerações sobre o art. 357 do CPC}
→ {Questões processuais pendentes} → {Declaração de saneamento}
→ {Controvérsias de fato} → {Controvérsias de direito}
→ {Ônus da prova} → {Atividade probatória}
→ {Deliberação judicial} → {Providências de impulso}
```

Omita blocos desnecessários sem quebrar a lógica do art. 357. Não antecipe a prosa. Autorreflexão: o plano cobre todos os incisos relevantes do art. 357?

### Etapa 3 — redação

- Template: [template de saneamento](assets/template-saneamento.md). Estilo: [estilo das minutas](../../references/minutas-estilo.md). Exemplos para calibrar a deliberação e o impulso: `assets/exemplos/`.
- Relatório breve, só o necessário para contextualizar (ou relatório separado via `$minutar-relatorio-geral` quando coordenado por `$minutar-completa`).
- Resolva as questões processuais antes de declarar o processo saneado.
- Fixe as controvérsias de modo objetivo, sem resolver o mérito sob esse rótulo. Consolide controvérsias repetidas ou sobrepostas.
- Delimite o ônus por fato ou grupo de fatos, quando necessário. Delibere sobre provas de forma motivada (pertinência, utilidade, necessidade).
- **Perícia deferida**: fundamentação breve na seção de dilação probatória. O detalhamento vai em subitens da deliberação e nas providências, conforme o fluxo:
  - **(i) sem AJG**: nomeação direta do perito, honorários adiantados pela parte, prazo do laudo e quesitos na deliberação; providências de intimação das partes, aceite do perito, proposta de honorários, manifestação e conclusão para arbitramento;
  - **(ii) com AJG**: sem nomeação direta, honorários no teto da Resolução CJF 305/2014 (ou norma aplicável), remessa ao setor/sistema de designação de perícias (ex.: núcleo de conciliação/perícias ou AJG) e quesitos do Juízo já na deliberação; providências de intimação para quesitos e assistentes técnicos, encaminhamento ao setor, vista após o laudo e conclusão para julgamento. Calibre por [exemplo de perícia com AJG](assets/exemplos/ex-contrato-bancario-anatocismo-pericia-ajg.md).
- **Deliberação e providências**: quando o usuário pedir minuta completa ou o template as exigir. Abertura própria do saneamento e demais fórmulas → `$minutar-dispositivo` (`catalogo-especies.md` § Saneamento, `circunstancias.md`, `estrutura.md`).

## Validação obrigatória antes da entrega

Execute a conferência final de [estilo das minutas](../../references/minutas-estilo.md) e a [validação de conformidade](../minutar-completa/references/validacao-conformidade.md).
