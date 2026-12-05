---
name: minutar-tutela
description: Redige fundamentação de tutela provisória (urgência, evidência, liminares em procedimentos especiais, indisponibilidade de bens em improbidade e questões processuais ligadas ao pedido urgente). Use para analisar, decidir ou minutar tutela provisória, liminar, antecipação, cautelar, urgência ou evidência.
---

# /minutar-tutela

Conduz a fundamentação de decisões sobre tutela provisória. Por padrão, pedidos de minuta completa são coordenados por `$minutar-completa`; redija somente a fundamentação quando o usuário o solicitar expressamente ou quando chamada internamente por `$minutar-completa`.

## Personalização e leitura dos anexos

Siga [personalização do gabinete](../../references/personalizacao.md) e a Fase 0 de [fluxo comum das minutas](../../references/minutas-fluxo.md) (incluindo `$indexar-pdf` somente diante de dificuldade concreta de leitura).

## Fluxo

Siga [fluxo comum das minutas](../../references/minutas-fluxo.md): Fase 0 → Etapa 1 (checkpoint único obrigatório) → registro auditável → Etapa 2 (plano, sem checkpoint) → Etapa 3 (redação). Abaixo, apenas o que é próprio da tutela provisória.

### Fase 0 — espécie de tutela

Identifique a espécie requerida:

- tutela de urgência antecipada;
- tutela de urgência cautelar;
- tutela de evidência;
- liminar ou medida equivalente em procedimento especial. Antes de aplicar o art. 300 ou o art. 311 do CPC, verifique se há regra legal específica para a liminar;
- indisponibilidade de bens em improbidade administrativa: regime próprio do art. 16 da Lei 8.429/1992, não a tutela do CPC puro. Carregue também `$esp-improbidade`;
- questão processual que condiciona o exame da tutela.

### Etapa 1 — o que mapear

- Peças: inicial, documentos ligados à urgência, manifestações sobre a tutela, decisões anteriores e atos relevantes.
- Classifique a tutela e mapeie os requisitos incidentes.
- **Urgência**: examine primeiro o perigo de dano ou o risco ao resultado útil. Só passe à probabilidade do direito se houver urgência, salvo orientação diversa ou necessidade lógica do caso.
- **Evidência**: não exija perigo de dano. Examine a hipótese do art. 311 do CPC ou o fundamento legal específico.
- Proposta de **concessão** → delimite a obrigação, os limites, o prazo de cumprimento, a multa, a caução, a reversibilidade e as comunicações.
- Proposta de **indeferimento** → explicite o requisito não demonstrado e o que fica prejudicado.

### Etapa 2 — estrutura lógica

Urgência:

```text
→ {Questão pendente} → {Norma aplicável}
→ {Perigo de dano ou risco ao resultado útil}
→ {Probabilidade do direito, se não prejudicada}
→ {Reversibilidade e proporcionalidade, se pertinente}
→ {Efeitos práticos da decisão} → {Conclusão parcial}
```

Evidência:

```text
→ {Questão pendente} → {Hipótese legal aplicável}
→ {Suficiência documental ou fundamento específico}
→ {Refutação de argumentos contrários, se houver}
→ {Efeitos práticos da decisão} → {Conclusão parcial}
```

Procedimento especial → adapte aos requisitos legais do procedimento. No plano, inclua um tópico para limites, prazo, multa, caução ou providência prática, quando houver.

### Etapa 3 — redação

- Estilo: [estilo das minutas](../../references/minutas-estilo.md). Estrutura comum: [estrutura comum](assets/estrutura-comum.md) (sempre).
- Modalidade, lendo só as presentes no caso: [urgência](assets/urgencia.md), [evidência](assets/evidencia.md), [indisponibilidade em improbidade](assets/indisponibilidade-improbidade.md), [procedimento especial](assets/procedimento-especial.md). Exemplos de urgência, se ajudarem: [exemplos](assets/exemplos.md).
- Sem urgência → conclua que fica prejudicado o exame da probabilidade do direito, salvo orientação diversa.
- **Indeferimento por requisitos cumulativos**: se o usuário pedir ausência de urgência **e** de probabilidade, analise ambos. Depois de afastar a urgência, use fórmula condicional ("ainda que fosse demonstrada a urgência...") antes da probabilidade.
- **Dispositivo**: quando o usuário pedir minuta completa ou incluir dispositivo → `$minutar-dispositivo` (`catalogo-especies.md` § Decisão de Tutela Provisória; `circunstancias.md` para AJG, remessa necessária, execução invertida). Se o pedido for expressamente restrito à fundamentação, redija só a fundamentação e a delimitação argumentativa da medida.

## Notas de conteúdo

- **Competência JEF**: se a tutela vier com ajuste de fluxo para Juizado Especial Federal adjunto, fundamente a competência absoluta no art. 3º, §§ 1º e 3º, da Lei 10.259/2001. A alteração de fluxo fica como providência operacional, salvo necessidade de comando decisório próprio.
- **Dados sensíveis de saúde**: prefira "segredo de justiça" a "sigilo dos autos". Fundamente no art. 189, inc. III, do CPC c/c a lei específica (ex.: Lei 14.289/2022).
- **Remessa ao centro de conciliação (CEJUSC/CEJUC)** simples e não controvertida → só na deliberação e nas providências, sem tópico de fundamentação. Comando operacional: citar a ré e remeter ao centro de conciliação, deixando a intimação para a audiência à rotina do setor.
- **Providências de impulso**: comandos diretos com o verbo operacional em destaque.

## Validação obrigatória antes da entrega

Execute a conferência final de [estilo das minutas](../../references/minutas-estilo.md) e a [validação de conformidade](../minutar-completa/references/validacao-conformidade.md).
