---
name: minutar-interlocutoria
description: Redige decisão interlocutória geral (questões incidentais, processuais, probatórias, executivas e de cumprimento de sentença). Não usar para embargos, saneamento, tutela provisória, relatório ou sentença, que têm skills próprias. Use mediante pedido expresso de decisão interlocutória.
---

# /minutar-interlocutoria

Conduz a fundamentação de decisões interlocutórias gerais. Por padrão, pedidos de minuta completa são coordenados por `$minutar-completa`; redija somente a fundamentação quando o usuário o solicitar expressamente ou quando chamada internamente por `$minutar-completa`.

Não use para: embargos de declaração (`$minutar-embargos`), saneamento (`$minutar-saneamento`), tutela provisória, liminar ou cautelar (`$minutar-tutela`), relatório (`$minutar-relatorio-geral`) ou sentença (`$minutar-sentenca`). Se surgir matéria urgente, passe para `$minutar-tutela`, salvo orientação expressa em contrário.

## Personalização e leitura dos anexos

Siga [personalização do gabinete](../../references/personalizacao.md) e a Fase 0 de [fluxo comum das minutas](../../references/minutas-fluxo.md) (incluindo `$indexar-pdf` somente diante de dificuldade concreta de leitura).

## Fluxo

Siga [fluxo comum das minutas](../../references/minutas-fluxo.md): Fase 0 → Etapa 1 (checkpoint único obrigatório) → registro auditável → Etapa 2 (plano, sem checkpoint) → Etapa 3 (redação). Abaixo, apenas o que é próprio da interlocutória geral.

### Fase 0 — o que identificar

- as questões pendentes e quem formulou cada requerimento;
- os Ids. indispensáveis;
- decisão anterior sobre o mesmo tema;
- se a questão é mesmo interlocutória geral ou cabe a outra skill.

### Etapa 1 — o que mapear

- Peças: petições do incidente, manifestação contrária, decisões anteriores, certidões, atos ordinatórios, atas e documentos diretamente relevantes.
- Classifique cada questão: processual, probatória, executiva, de cumprimento, organização procedimental, intimação, regularização, intervenção de terceiros, perícia, penhora, desbloqueio, ofícios ou outra deliberação incidental.

### Etapa 2 — estrutura lógica

```text
→ {Questão pendente} → {Síntese do requerimento ou situação processual}
→ {Norma, ônus processual, regra procedimental ou instituto aplicável}
→ {Aplicação ao caso, com os Ids. relevantes}
→ {Refutação de argumentos contrários, quando houver}
→ {Providência prática necessária} → {Conclusão parcial}
```

### Etapa 3 — redação

- Template: [template de decisão interlocutória](assets/template-decisao-interlocutoria.md). Estilo: [estilo das minutas](../../references/minutas-estilo.md).
- Abra com o resumo das questões pendentes, conforme o template. Com uma única questão e encaminhamento evidente, dispense o resumo e comece pela premissa decisória.
- Inclua na fundamentação a razão concreta da providência prática, sem fórmula justificativa abstrata. Corte o parágrafo conclusivo que só antecipa o dispositivo.
- **Dispositivo** → `$minutar-dispositivo` (`catalogo-especies.md` § Decisão Interlocutória Geral; `estrutura.md`, inclusive a exceção de preliminares para decisão que julga um conjunto de teses, como a impugnação ao cumprimento de sentença). Prefira:
  - comandos operacionais com o verbo em destaque, no infinitivo, e detalhes executivos no próprio comando;
  - comandos dependentes da mesma razão jurídica num único item;
  - não enumerar indeferimentos acessórios já abrangidos pela rejeição do pedido principal;
  - nas providências, referenciar o item deliberativo em vez de repeti-lo e reservá-las a atos concretos de secretaria.

## Notas de conteúdo

- **Limites dados pelo usuário em atos executivos**: se o usuário delimitar quantidade, valor, alcance ou objeto da constrição, preserve o limite no dispositivo, sem convertê-lo em medida mais ampla. Se preciso, ressalve redimensionamento posterior.
- **CNIB/imóveis**: ordem pessoal por CPF não prova incidência sobre matrícula específica. Para liberar ou cancelar matrícula, exija certidão atualizada, nota devolutiva ou prenotação, comunicação da serventia ou relatório positivo que vincule a restrição ao imóvel e ao processo. Sem isso, decida por falta de lastro documental, não por substituição da garantia.
- **Honorários incidentais acessórios**: se a solução for só deixar de condenar, resolva em parágrafo próprio e conciso, sem item deliberativo autônomo.
- **Impugnação acolhida em execução de honorários advocatícios próprios**: os honorários incidentais são devidos pelo advogado titular autônomo do crédito, não pela parte representada. Fundamento: arts. 23 e 24 do EOAB + art. 85, caput e §§ 1º e 14, do CPC + causalidade. Use o § 8º para fixação equitativa, quando cabível.
- **Verba do título omitida pelo credor no demonstrativo** (ex.: honorários) → não obrigue a cobrança nem mande incluí-la. Intime para requerer o que entender de direito.
- **Cumprimento de sentença**: a decisão que resolve incidente não ordena arquivamento direto. Cumpridas as providências e decorrido o prazo recursal, determine conclusão para sentença ou extinção, quando cabível.

## Validação obrigatória antes da entrega

Execute a conferência final de [estilo das minutas](../../references/minutas-estilo.md) e a [validação de conformidade](../minutar-completa/references/validacao-conformidade.md).
