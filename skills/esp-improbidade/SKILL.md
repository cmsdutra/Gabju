---
name: esp-improbidade
description: "Expertise para analisar e minutar decisões, sentenças, tutelas e despachos em ações de improbidade administrativa (Lei 8.429/1992, com redação da Lei 14.230/2021): tipicidade (arts. 9º, 10 e 11), dolo, sanções, indisponibilidade de bens, ANPC, prescrição e ADI 7.236."
---

# Improbidade Administrativa

## Leitura dos anexos

Quando precisar consultar anexos, tente primeiro a leitura direta. Se houver dificuldade concreta que impeça acessar o conteúdo necessário, acione `$indexar-pdf` somente para os PDFs afetados, informando a dificuldade observada. Tamanho e quantidade de páginas isolados não justificam indexação. Reutilize os textos recuperados e os diagnósticos ao retomar esta skill, preservando seu escopo e checkpoints.

## Uso Obrigatório

Use esta skill sempre que a tarefa envolver análise, decisão, sentença, tutela provisória ou despacho em ação por ato de improbidade administrativa (Lei nº 8.429/1992), inclusive cumprimento de sentença, cautelar de indisponibilidade de bens, acordo de não persecução cível (ANPC) e embargos/recursos correlatos.

Esta skill **não redige** a minuta sozinha — orienta o exame jurídico e o que verificar antes de acionar `$minutar-tutela`, `$minutar-sentenca`, `$minutar-interlocutoria`, `$minutar-despacho` ou `$minutar-relatorio-geral`. Para tutela de indisponibilidade de bens, `$minutar-tutela` usa o template próprio `minutar-tutela/assets/indisponibilidade-improbidade.md`, em conjunto com esta skill.

Antes de minutar, leia as referências aplicáveis em `references/`:

- [LIA — Direito material](references/lia-direito-material.md): sempre, para identificar o tipo legal (arts. 9º, 10 ou 11), o elemento subjetivo exigido e as sanções cabíveis.
- [LIA — Jurisprudência](references/lia-jurisprudencia.md): sempre que houver dúvida sobre retroatividade da Lei 14.230/2021 (Tema 1.199/STF), taxatividade do rol do art. 11 ou pontos decididos pelo STF/STJ — em especial a ADI 7.236.
- [LIA — Procedimento](references/lia-procedimento.md): sempre que houver questão de rito, indisponibilidade de bens (art. 16), ônus da prova, ANPC ou legitimidade.
- [LIA — Questões recorrentes](references/lia-questoes-recorrentes.md): para problemas recorrentes com solução já mapeada (retroatividade, benefício direto de terceiros, prescrição intercorrente etc.).

## Fluxo de Análise

1. **Lei aplicável no tempo**: identifique a lei vigente ao tempo do fato e ao tempo do julgamento — a reforma da Lei 14.230/2021 tem aplicação imediata aos processos em curso (ver `references/lia-jurisprudencia.md` § Tema 1.199/STF), com retroatividade das normas mais benéficas quanto a **dolo** e **tipicidade**.
2. **Tipificação única**: classifique a conduta nos arts. 9º (enriquecimento ilícito), 10 (dano ao erário) ou 11 (violação a princípios, rol **taxativo** desde 2021). Não presuma enquadramento cumulativo no mesmo ato (art. 17, § 10-D).
3. **Elemento subjetivo**: **dolo específico é exigido em todas as hipóteses** desde a Lei 14.230/2021, inclusive no art. 10. Afaste responsabilização por mera ilegalidade ou culpa.
4. **Excludente de divergência interpretativa (art. 1º, § 8º)**: só afasta a improbidade na ausência de dolo ou erro grosseiro (ver ADI 7.236).
5. **Indisponibilidade de bens**: trate como regime próprio do art. 16 da Lei 8.429/1992 (não art. 300/311 do CPC puro) — ver `references/lia-procedimento.md`.
6. **Corréus ligados a pessoa jurídica**: não exija "benefício direto" (dispositivo declarado inconstitucional na ADI 7.236); exija participação dolosa.
7. **Prescrição**: confira o prazo de 8 anos do fato (ou cessação da permanência), causas interruptivas do art. 23, § 4º, e limite máximo de 20 anos — após interrupção, o prazo recomeça **integralmente**, não pela metade (ADI 7.236).

## Pontos de Prova

- **Ato de improbidade**: prova do fato administrativo (procedimento, contrato, licitação, prestação de contas) + prova do dolo específico do agente.
- **Dano ao erário**: efetiva lesão patrimonial (ressalvado art. 9º, que dispensa dano); mensuração do valor a recompor.
- **Enriquecimento ilícito**: acréscimo patrimonial indevido do agente, com nexo causal com a função pública.
- **Indisponibilidade de bens**: perigo de dano ou risco ao resultado útil demonstrado no caso concreto (dissipação, ocultação, transferência simulada), observadas as balizas da ADI 7.236.
- **ANPC**: cumprimento cumulativo dos resultados mínimos do art. 17-B, § 1º, sem exigência de manifestação prévia do Tribunal de Contas (declarada inconstitucional).

## Atualidade das fontes

As referências em `references/` são material técnico de apoio. Quando o usuário anexar precedente mais recente ou houver dúvida sobre vigência/modulação de julgado, confira a fonte oficial quando disponível ou sinalize a pendência antes de consolidar a fundamentação.
