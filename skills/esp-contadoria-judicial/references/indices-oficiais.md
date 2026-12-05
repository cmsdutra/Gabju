# Índices oficiais — onde buscar

Quando uma consulta de contadoria exigir o valor numérico de um índice econômico que não foi fornecido pelo usuário nem consta dos autos, consulte a fonte primária pelo motor (`scripts/contadoria.py indice ...`). Em ambiente sem rede, solicite a série ao usuário ou receba-a em JSON via `--indices`.

## Mapa de índices e séries SGS (Banco Central do Brasil)

| Índice | Onde incide (resumo) | Apelido / código SGS | Observações |
|---|---|---|---|
| Selic mensal | Juros/correção contra a Fazenda (dez./2021 em diante, EC n. 113/2021); dívida ativa da Fazenda Nacional | `selic` (4390) | Acumulada no mês, 2 casas. Capitalização simples (soma das taxas), conforme o manual |
| Selic — fator p/ taxa legal | Taxa legal (Lei n. 14.905/2024 + Res. CMN n. 5.171/2024) | `indice fator-selic` / `taxa-legal` (produto da série 11) | 8 casas; reproduz o "Fator da Taxa Selic" da tabela do item 4.3.2 |
| IPCA-E | Condenações em geral até nov./2021 | `ipcae` (10764) | Mensal = IPCA-15 (manual, 4.2.1.1) |
| IPCA-15 | Correção (devedor não Fazenda, set./2024 em diante; todos, set./2025 em diante); dedução na taxa legal | `ipca15` (7478) | |
| IPCA | Uso residual (o manual usa IPCA-E/IPCA-15) | `ipca` (433) | Índice distinto do IPCA-15 |
| INPC | Benefícios previdenciários; dedução na taxa legal previdenciária | `inpc` (188) | |
| IGP-M / IGP-DI | Contratos e dívidas diversas, se previstos no título; IGP-DI em benefícios (maio/1996–ago./2006) | `igpm` (189) / `igpdi` (190) | |
| TR | Poupança (remuneração básica); FGTS | `tr` (226) | Período por data de aniversário (`data` → `dataFim`); escolha a linha do dia de aniversário da conta |
| Poupança | Juros de mora equivalentes à poupança (maio/2012–nov./2021, devedor Fazenda) | `poupanca` (195) — juros sem TR já calculados por `liquidacao`/`juros` | Por data de aniversário. Regra da Lei n. 12.703/2012: Selic > 8,5% a.a. → 0,5% a.m.; senão 70% da Selic mensalizada (+TR na remuneração) |
| Salário mínimo | Honorários do art. 85, § 3º, CPC (faixas) | `salario-minimo` (1619) | Vigente na sentença líquida ou na decisão de liquidação (item 4.1.4.2) |
| ORTN, OTN, BTN, Ufir, IRSM, URV etc. | Indexadores históricos extintos | — (fora do SGS) | Use as tabelas de coeficientes/indexadores publicadas pelo CJF ou TRFs; registre a fonte |
| Coeficientes de precatório/RPV | Cap. 5 do manual | — (fora do SGS) | CJF — resolução vigente sobre atualização de requisitórios |

## Defasagem de competência

Nas tabelas do manual o índice de um mês pode ser **aplicado** no mês seguinte (ex.: item 4.3.2: competência set./2025 usa Selic e INPC de ago./2025; nota do item 4.2.1.1: Selic de dez./2021 computada em jan./2022). Alinhe as competências pela regra do item do manual antes de acumular.

## Divisão de papéis

- `references/manual-de-calculos-2026/` → **qual** indexador incide (regra normativa).
- Esta página → **onde** buscar o valor numérico (fonte do dado).
- `scripts/contadoria.py` → consulta ao SGS (quando online) e aritmética determinística.
