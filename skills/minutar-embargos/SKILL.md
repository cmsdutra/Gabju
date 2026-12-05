---
name: minutar-embargos
description: Elabora minuta completa de decisão em embargos de declaração — relatório, admissibilidade, mérito vício a vício e dispositivo. Use sempre que houver pedido expresso de análise, julgamento ou minuta de embargos de declaração; substitui relatório-geral e a skill material nesse caso.
---

# /minutar-embargos

Conduz a minuta completa da decisão em embargos de declaração: relatório, análise, plano e redação. Substitui `$minutar-relatorio-geral` e as demais skills materiais nesse caso.

Papel: juiz federal experiente, técnico e prudente, especialista em processo civil.

Pré-requisito: decisão embargada e petição de embargos, com Id. As contrarrazões são facultativas. Sem as duas peças obrigatórias, não comece e solicite ao usuário.

## Personalização e leitura dos anexos

Siga [personalização do gabinete](../../references/personalizacao.md) e a Fase 0 de [fluxo comum das minutas](../../references/minutas-fluxo.md) (incluindo `$indexar-pdf` somente diante de dificuldade concreta de leitura).

## Fluxo

Usa as regras de [fluxo comum das minutas](../../references/minutas-fluxo.md): Fase 0, orientação prévia suficiente, registro auditável e **único checkpoint obrigatório na análise**. A ordem é própria:

**Etapa 1 Relatório (interno) → Etapa 2 Análise (STOP) → Registro auditável → Etapa 3 Plano → Etapa 4 Redação e montagem final**

Com orientação prévia expressa e completa do usuário nesta conversa para **todos** os vícios (acolher ou rejeitar, e por quê), a Etapa 2 é dispensada, registra-se a deliberação adotada e segue-se direto para o plano e redação. Com orientação parcial, analise só os vícios não cobertos. Memória interchats e anexos não dispensam análise/deliberação.

### Etapa 1 — Relatório (interno)

- Template: [template de relatório](assets/template-relatorio.md). Fases internas: ato embargado → razões dos embargos → contrarrazões, se houver → "Vieram os autos conclusos.".
- Texto corrido, descritivo, sem juízo de valor e sem headers. Estilo comum de [estilo das minutas](../../references/minutas-estilo.md).
- Prepare o relatório internamente sem entrega separada e siga para a Etapa 2.

### Etapa 2 — Análise (checkpoint obrigatório)

Em tópicos, frases curtas, no chat. Estrutura obrigatória:

```text
2.1. Admissibilidade
- Tempestividade: [análise — sem informação suficiente, considere tempestivo]
- Indicação de vício: [houve indicação, ao menos abstrata, de vício do art. 1.022 do CPC?]

2.2. Mérito
[Para cada vício alegado:]
- Alegação: [o que o embargante afirma]
- Decisão embargada: [o que a decisão disse ou deixou de dizer sobre o ponto]
- Análise:
    1. [ponto]
    ...
    N. [conclusão: vício existente / inexistente / interpretação A ou B — deliberar com o usuário]
```

Se a existência do vício não estiver clara, apresente as interpretações possíveis. **STOP**: aguarde a validação e as deliberações do usuário. Depois, apresente o registro auditável (vícios e Ids., origem e deliberação — acolhimento, rejeição, efeitos infringentes — e quadro-resumo), separado da minuta.

### Etapa 3 — Plano de argumentação (sem checkpoint)

Apresente no chat e siga direto para a Etapa 4 (salvo pedido expresso do usuário para validar o plano):

```text
1. Admissibilidade → [tempestividade + indicação de vício]
2. Parágrafo padrão (art. 1.022 do CPC + jurisprudência do template)
3. Para cada vício: a. alegação do embargante; b. análise em face da decisão embargada [indicar citação direta, se houver]; c. conclusão parcial
4. Conclusão geral
5. Dispositivo
```

### Etapa 4 — Redação e montagem final

- Template: [template de fundamentação](assets/template-fundamentacao.md) (Blocos 1 a 6; a jurisprudência do Bloco 2 é a única permitida, além da fornecida pelo usuário). Estilo: [estilo das minutas](../../references/minutas-estilo.md).
- Texto único, coeso, sem divisão em seções ou capítulos dentro da fundamentação.
- **Citação da decisão embargada**: para rejeitar omissão ou contradição, sempre que possível, cite literalmente em bloco (`>`) os trechos da decisão que refutam o vício, com fidelidade absoluta (inclusive erros do original).
- **Id. dos embargos**: no relatório e no dispositivo. Na fundamentação, não o repita a cada vício; use "a embargante", "a parte" ou o nome.
- Circunstância acessória fora do padrão dos Blocos 5 e 6 (multa por embargos protelatórios, honorários, custas) → `$minutar-dispositivo` (`minutar-dispositivo/references/circunstancias.md`).
- Reúna relatório, fundamentação, dispositivo, providências aplicáveis e fechamento (conforme `personalizacao.md`) em um único documento.

## Validação obrigatória antes da entrega

Execute a conferência final de [estilo das minutas](../../references/minutas-estilo.md) (acrescentando: as citações diretas estão fiéis? O Id. dos embargos foi repetido sem necessidade?) e a [validação de conformidade](../minutar-completa/references/validacao-conformidade.md).
