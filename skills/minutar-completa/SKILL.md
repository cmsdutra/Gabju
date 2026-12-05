---
name: minutar-completa
description: Encadeia relatório, fundamentação, dispositivo e revisão de acurácia numa minuta completa de sentença, saneamento, tutela provisória ou decisão interlocutória. Use por padrão quando o usuário pedir para minutar, redigir, elaborar ou preparar esses atos, mesmo sem pedir expressamente minuta completa. Partes isoladas somente mediante delimitação expressa do usuário.
---

# /minutar-completa

Esta skill coordena a execução, a montagem, a validação de conformidade e a revisão de acurácia. Cada parte segue integralmente a skill própria e o [fluxo comum das minutas](../../references/minutas-fluxo.md), com **uma só parada** obrigatória (a deliberação da Etapa 1). Consultar uma skill não equivale a executar suas instruções: confira o texto produzido contra os arquivos aplicáveis.

## Escopo padrão e exceções

"Minute uma sentença", "redija uma decisão de tutela", "elabore o saneamento" e pedidos equivalentes significam minuta completa. Não pergunte se o usuário também quer relatório ou dispositivo. A invocação pelo nome de uma skill do ato segue a mesma regra.

Se o usuário pedir expressamente uma ou mais partes, entregue somente essas partes, usando as skills correspondentes e sem completar as demais seções. Exemplos: "redija a fundamentação da sentença", "somente o dispositivo", "relatório e fundamentação, sem dispositivo". A invocação direta de `$minutar-relatorio-geral` ou `$minutar-dispositivo` já delimita a seção desejada. Pedidos exclusivos de análise não acionam a montagem de minuta.

Preserve o checkpoint obrigatório da Etapa 1 das skills próprias. As chamadas internas devem devolver somente a etapa atribuída e não reiniciar esta coordenação. Use seções adequadas ao ato: a minuta completa de despacho segue sua estrutura própria.

## Roteiro

| Ato | Relatório | Fundamentação | Dispositivo |
|---|---|---|---|
| Sentença | `$minutar-relatorio-geral` | `$minutar-sentenca` | `$minutar-dispositivo` (incluído na fundamentação) |
| Saneamento | `$minutar-relatorio-geral` (se houver capítulo `RELATÓRIO` separado; senão, relatório breve da própria skill) | `$minutar-saneamento` | `$minutar-dispositivo` (incluído na fundamentação) |
| Tutela provisória | `$minutar-relatorio-geral` | `$minutar-tutela` | `$minutar-dispositivo` |
| Interlocutória geral | `$minutar-relatorio-geral` | `$minutar-interlocutoria` | `$minutar-dispositivo` |

Embargos de declaração e despacho já são completos: delegue a `$minutar-embargos` ou `$minutar-despacho`. Ato não identificado → pergunte.

Para embargos, respeite o controle de passagem da skill própria: o fluxo abreviado exige orientação decisória expressa e completa do usuário nesta conversa. Memória interchats e anexos não dispensam análise/deliberação. Antes de receber a redação final, confira a origem das deliberações, o checkpoint exigível e a apresentação do registro e do plano; a delegação não autoriza suprimi-los.

## Execução

1. **Preparação (Fase 0 de `minutas-fluxo.md`)**: leia as orientações do usuário, identifique o ato na tabela, carregue a skill material e, quando a matéria exigir, a skill especialista (`$esp-direito-sanitario`, `$esp-improbidade`, `$esp-contadoria-judicial`, `$esp-previdenciario`) ou `$prazo-processual`. Leia as peças uma vez e mantenha o mapeamento (Ids., atos principais) para a análise e o relatório.
2. **Análise (Etapa 1 da skill material)**: apresente os direcionamentos e **aguarde a deliberação do usuário** (único checkpoint obrigatório). Se o usuário já forneceu orientação suficiente para todas as questões, registre brevemente as deliberações e prossiga sem parada.
3. **Relatório**: informe o tipo de minuta a `$minutar-relatorio-geral` (quando o roteiro pedir). Mantenha o texto internamente para a montagem final e prossiga sem exibi-lo nem aguardar confirmação.
4. **Plano, fundamentação e dispositivo**: apresente o registro auditável e o plano de argumentação (Etapa 2) no chat e siga direto para a redação (Etapa 3) e para `$minutar-dispositivo`, mantendo os textos internamente até a montagem final.
5. **Montagem**: relatório, fundamentação, deliberação judicial, providências de impulso e linha de local e data, nesta ordem e sem duplicar seções.
6. **Validação obrigatória de conformidade**: após montar, execute [a conferência por seção](references/validacao-conformidade.md) sobre a versão final. Para embargos e despacho, confira os templates próprios, sem impor a estrutura de sentença.
7. **Revisão de acurácia (obrigatória)**: antes de entregar, execute o protocolo de [revisão de acurácia](references/revisao-acuracia.md), relendo as peças-fonte para conferir fatos, aritmética (via Python quando disponível), extenso, Ids., atribuição, dispositivos legais, jurisprudência e coerência interna. Aplique as correções **objetivas** na minuta e sinalize as pendências de **julgamento** ou itens **não verificados** em nota breve após a entrega.

É vedada a entrega enquanto houver divergência com requisito obrigatório aplicável. Corrija a seção afetada, repita sua conferência e verifique os efeitos da alteração nas demais seções. Orientação expressa do usuário prevalece sobre a convenção da skill e deve ser registrada internamente como exceção, sem aparecer na minuta.

Entregue a minuta integral uma única vez, em um único documento. Não crie artefatos separados para relatório, fundamentação ou dispositivo. Se o usuário pedir expressamente uma prévia de seção, apresente-a e preserve a montagem única ao final.
