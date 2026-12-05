---
name: minutar-sentenca
description: Redige minutas de sentença judicial (fundamentação e dispositivo via minutar-dispositivo; minuta completa por padrão via minutar-completa). Use sempre que o usuário pedir para redigir, desenvolver, elaborar ou minutar sentença judicial ou sua fundamentação.
---

# /minutar-sentenca

Conduz a fundamentação (e, em minuta completa via `$minutar-completa`, a composição integral) de sentenças judiciais. Embargos de declaração contra sentença → `$minutar-embargos`.

## Escopo da entrega

Por padrão, pedidos para minutar uma sentença produzem minuta completa via `$minutar-completa`. Redija somente a fundamentação quando o usuário o solicitar expressamente ou quando chamada internamente por `$minutar-completa`.

## Personalização e leitura dos anexos

Siga [personalização do gabinete](../../references/personalizacao.md) e a Fase 0 de [fluxo comum das minutas](../../references/minutas-fluxo.md) (incluindo `$indexar-pdf` somente diante de dificuldade concreta de leitura).

## Fluxo

Siga [fluxo comum das minutas](../../references/minutas-fluxo.md): Fase 0 → Etapa 1 (checkpoint único obrigatório) → registro auditável → Etapa 2 (plano, sem checkpoint) → Etapa 3 (redação). Abaixo, apenas o que é próprio da sentença.

### Etapa 1 — o que mapear

- Peças: inicial, contestação, réplica, decisões anteriores, laudos, atas de audiência e provas produzidas.
- Unidade de análise: **controvérsia** (use "Controvérsia N" no formato da Etapa 1). Direcionamentos típicos: acolhimento total, parcial ou rejeição, ou fundamentos alternativos para o mesmo resultado.
- Tutela provisória concedida antes no processo → ver Casos particulares.

### Etapa 2 — estrutura lógica

```text
→ {Apresentação das controvérsias}
→ [para cada controvérsia]:
    → {Normas, precedentes e institutos aplicáveis}
    → {Aplicação no caso concreto}
    → {Refutação de argumentos contrários}
    → {Conclusão parcial}
→ {Conclusão geral}
```

### Etapa 3 — redação

- Template: [template de sentença](assets/template-sentenca.md). Estilo: [estilo das minutas](../../references/minutas-estilo.md).
- **Abertura do mérito**: parágrafo sucinto que começa por "Conforme relatado", indica a pretensão principal do autor, sintetiza o argumento central do pedido e, em seguida, o contraponto da ré, sem antecipar a conclusão.
- **DELIBERAÇÃO JUDICIAL e PROVIDÊNCIAS** → `$minutar-dispositivo` (`catalogo-especies.md` § Sentença A/B/C; `circunstancias.md` para honorários, custas, AJG, remessa necessária, correção/juros).
- **Preliminar ou prejudicial rejeitada** fica só na fundamentação. Nada de "REJEITO a preliminar..." no dispositivo. Entra no dispositivo só a questão prefacial **acolhida** que decota a cognição, extingue parte do processo ou gera providência própria (`minutar-dispositivo/references/estrutura.md` § Preliminares e prejudiciais). Confira isso na revisão final.

## Casos particulares

### JEF com exclusão do ente federal

Fundamente a extinção no art. 1º da Lei 10.259/2001 c/c art. 51, inc. III, da Lei 9.099/1995 e no Enunciado 24 do FONAJEF, e não no art. 330 ou no art. 485 do CPC como base principal. Sucumbência sintética: "Sem custas ou honorários", com referência ao art. 55 da Lei 9.099/1995, quando aplicável.

### Tutela provisória concedida antes

Quando houver decisão anterior que concedeu tutela provisória, cautelar, antecipatória, liminar ou provimento urgente equivalente:

1. Identifique a decisão concessiva pelo Id. ou evento.
2. **Etapa 1**: inclua a tutela entre os pontos relevantes e avalie se elementos posteriores infirmam, confirmam ou alteram seus fundamentos.
3. **Etapa 2**: preveja bloco próprio para: mencionar a decisão; transcrever em citação toda a fundamentação de mérito dela; examinar se contestação, provas ou manifestações posteriores afastam suas conclusões; complementar com os argumentos e as provas posteriores.
4. **Etapa 3**: transcreva literalmente, *ipsis litteris*, toda a fundamentação de mérito da decisão concessiva em bloco de citação (`>`), sem seleção, resumo, reescrita, condensação, saneamento de notas ou adaptação de estilo. Preserve inclusive erros materiais, referências, destaques, pontuação, grafia, notas de rodapé e inconsistências. Exclua só o que não é fundamentação de mérito (relatório, dispositivo, providências).
   - Com a decisão em `.txt` ou `.md` e Python disponível, extraia com [extract_fundamentacao.py](scripts/extract_fundamentacao.py): `python3 skills/minutar-sentenca/scripts/extract_fundamentacao.py <arquivo-da-decisao>`. Ele recorta o bloco entre `FUNDAMENTAÇÃO` e `DELIBERAÇÃO JUDICIAL`/`DISPOSITIVO`/`PROVIDÊNCIAS DE IMPULSO PROCESSUAL` já como citação Markdown (`--plain` para texto puro). Saída 1 = marcador não localizado.
   - **Revisão pós-extração obrigatória**: confira o bloco contra o original. Corrija só artefatos de transcrição ou OCR que deturpem o texto, sobretudo símbolos jurídicos (`§` × `$`/`S`/`8`), artigos, incisos, datas e Ids.
   - Recomponha quebras artificiais de linha dentro do mesmo parágrafo e preserve as estruturais (parágrafos, itens, títulos). Busque ruídos comuns antes de entregar: `Este documento foi gerado`, ementa quebrada palavra a palavra, `Id.` isolado em linha.
   - Se o script não achar marcadores claros, não recorte por intuição. Leia a decisão, identifique os limites por títulos e linhas, informe a incerteza e só transcreva com o intervalo completo determinado.
5. Depois da citação, desenvolva o mérito a partir da estabilidade, confirmação, superação ou complementação daqueles fundamentos.

```markdown
A decisão que concedeu a tutela provisória (Id. ...) o fez sob os seguintes fundamentos:

> Nos termos do art. ..., o uso reiterado ...
>
> Há, portanto, elementos que indicam a probabilidade do direito vindicado pela parte autora.

De fato, após proferida a decisão, não foram apresentados elementos capazes de infirmar suas conclusões.

Em contestação, a parte ré sustentou que [...]. O argumento, contudo, não procede, pois [...].
```

## Notas de conteúdo

- **Conselho profissional não é isento de custas** na Justiça Federal: o art. 4º, parágrafo único, da Lei 9.289/1996 exclui as entidades fiscalizadoras do exercício profissional da isenção do art. 4º, inc. I. Vencido, condena-se em custas e despesas.
- **Honorários pela base de cálculo** (condenação, proveito econômico ou valor atualizado da causa):
  - causa de valor irrisório ou inestimável (ex.: base inferior ao parâmetro de apreciação equitativa adotado pelo gabinete) → apreciação equitativa (art. 85, §§ 8º e 8º-A, do CPC), observando a tabela da seccional da OAB informada pelo usuário ou pela personalização do gabinete (sem inventar valor ou resolução local);
  - demais causas → percentuais do art. 85, §§ 2º e 3º, do CPC (contra a Fazenda Pública, faixas escalonadas do § 3º; ver `$esp-contadoria-judicial` quando precisar calcular faixas).

## Validação obrigatória antes da entrega

Execute a conferência final de [estilo das minutas](../../references/minutas-estilo.md) e a [validação de conformidade](../minutar-completa/references/validacao-conformidade.md). Em entrega isolada, confira também os requisitos de `minutar-dispositivo/references/estrutura.md` quando houver dispositivo.
