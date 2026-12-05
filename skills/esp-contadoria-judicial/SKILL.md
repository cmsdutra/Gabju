---
name: esp-contadoria-judicial
description: Consultas de contadoria judicial federal (correção monetária, juros, custas, honorários, precatórios/RPV); calcula/confere liquidações (Manual CJF 2026), taxa legal, juros compostos e tabelas de amortização (Price, SAC); consulta índices (Selic, IPCA-E, IPCA-15, INPC, TR).
---

# /esp-contadoria-judicial

## Leitura dos anexos

Quando precisar consultar anexos, tente primeiro a leitura direta. Se houver dificuldade concreta que impeça acessar o conteúdo necessário, acione `$indexar-pdf` somente para os PDFs afetados, informando a dificuldade observada. Tamanho e quantidade de páginas isolados não justificam indexação. Reutilize os textos recuperados e os diagnósticos ao retomar esta skill, preservando seu escopo e checkpoints.

Esta skill responde a consultas técnicas de contadoria judicial na Justiça Federal, combinando três fontes: o **Manual de Cálculos da Justiça Federal (CJF 2026 — Res. CJF n. 990/2026)** empacotado em `references/manual-de-calculos-2026/`, a consulta a bases oficiais de índices econômicos (Bacen/SGS ou dados fornecidos) e o motor determinístico em `scripts/contadoria.py`. Quando a consulta é direta do usuário, o produto é um **parecer estruturado**; quando a skill é acionada por outra skill/fluxo como etapa de verificação de cálculo, o produto é apenas o resultado técnico necessário, sem o formato de parecer (ver Passo 1).

## Fluxo de Execução

### Passo 1 — Classificar a consulta e o modo de resposta

Identifique **quem está consultando e para quê**:

- **Consulta direta** — o usuário pergunta diretamente à contadoria (ex.: "qual índice incide nessa liquidação?", "elabore o cálculo desses juros", "quanto fica esse valor atualizado?"). A entrega é o **parecer estruturado** (Passo 5).
- **Uso interno por outra skill/fluxo** — esta skill foi acionada como etapa de uma tarefa maior (ex.: conferir um cálculo dentro de uma minuta). Nesse caso **não produza um parecer formal** — entregue apenas o resultado técnico necessário (índice/valor usado, memória de cálculo, conclusão objetiva).

Em seguida, identifique qual(is) elemento(s) a consulta exige:

1. **Orientação normativa** — qual índice, taxa de juros, honorário ou procedimento incide em determinado tipo de ação/liquidação. Resolve-se consultando o Manual de Cálculos 2026 (Passo 2).
2. **Dado de índice atualizado** — o valor numérico de um índice (Selic, IPCA-E, IPCA-15, INPC, TR, poupança etc.) para um período específico, ainda não fornecido pelo usuário nem constante dos autos (Passo 3).
3. **Cálculo aritmético ou verificação de regularidade** — aplicar coeficientes, juros, taxa legal ou honorários, ou conferir tabela de amortização (Passo 4).

### Passo 2 — Consultar o Manual de Cálculos (CJF 2026)

**Fonte normativa única**: Manual de Orientação de Procedimentos para os Cálculos na Justiça Federal, ed. 2026 (Res. CJF n. 990/2026), em `references/manual-de-calculos-2026/MCJF 2026 - <nota>.md`:

| Matéria | `<nota>` |
|---|---|
| Apresentação e Resolução CJF 990/2026 | `0 Apresentação e Resolução CJF 990-2026` |
| Custas processuais | `1 Custas processuais` |
| Dívida ativa da Fazenda Nacional (correção, juros, multas, encargos) | `2.1-2.3 Dívida fiscal da Fazenda Nacional` |
| Contribuição previdenciária, Funrural, FGTS (dívida), Incra, II | `2.4 Dívidas fiscais específicas` |
| Tributos extintos, conselhos profissionais, foro/laudêmio, multas administrativas, falência | `2.5-2.9 Demais dívidas fiscais e não tributárias` |
| Títulos extrajudiciais e contratos (CEF, ECT, Conab) | `3 Dívidas diversas` |
| Liquidação — regras comuns (principal, expurgos, deflação, honorários, custas, multas, imputação) | `4.1 Liquidação de sentença - Diretrizes gerais` |
| Ações condenatórias em geral (servidores, dano moral, ato ilícito) | `4.2 Ações condenatórias em geral` |
| Benefícios previdenciários/assistenciais | `4.3 Benefícios previdenciários` |
| Repetição de indébito tributário | `4.4 Repetição de indébito tributário` |
| Desapropriação direta | `4.5 Desapropriações diretas` |
| Desapropriação indireta | `4.6 Desapropriações indiretas` |
| Ações trabalhistas | `4.7 Ações trabalhistas` |
| FGTS (liquidação) | `4.8 FGTS` |
| Cadernetas de poupança | `4.9 Cadernetas de poupança` |
| Precatório/RPV — requisição complementar/suplementar | `5 Requisições de pagamento` |

Regras de leitura:
1. Leia apenas o item pertinente (inclusive as NOTAS do item) e siga as remissões internas.
2. Comentário `<!-- provável: … -->` indica erro material provável do manual → aplique o conteúdo provável e aponte a divergência na entrega.
3. Cite o capítulo e o item consultado na entrega.

Título judicial (sentença/acórdão) com critério diverso do manual → **prevalece o título**; o manual é orientação subsidiária. Hipótese não coberta ou ambiguidade relevante → informe o usuário.

### Passo 3 — Obter dados de índices oficiais (quando necessário)

Índice não fornecido pelo usuário nem constante dos autos → consulta direta à fonte primária pelo motor (`scripts/contadoria.py`, API pública do Bacen/SGS; a saída traz URL e data/hora da consulta para citar). Os comandos `liquidacao` e `juros` já buscam os índices necessários quando há acesso à rede.

- Apelidos, códigos SGS, índices fora do SGS (indexadores extintos, tabelas do CJF) e defasagem de competência → [índices oficiais](references/indices-oficiais.md).
- **Ambiente sem acesso à rede (offline)**: se a chamada ao SGS falhar por restrição de rede do ambiente, informe a limitação claramente, peça os valores oficiais ao usuário (ou um JSON compatível com `--indices <arquivo>`) e execute o cálculo com os dados fornecidos. Nunca invente, estime ou aproxime um índice.

### Passo 4 — Executar a rotina de cálculo

Toda aritmética passa pelo programa — tanto na **realização** quanto na **conferência** de cálculos. Na conferência de cálculo apresentado nos autos, refaça-o com os parâmetros do título/manual e compare linha a linha, reportando valor esperado × informado e a origem de cada divergência.

Programa único (apenas biblioteca padrão do Python 3.10+): [contadoria.py](scripts/contadoria.py).

```text
python3 skills/esp-contadoria-judicial/scripts/contadoria.py [opções globais] <comando> [opções]
```

Opções globais (antes do comando):
- `--arredondamento truncar|arredondar` — padrão `truncar` (critério do manual: truncamento em cada etapa); `price`/`sac`/`verificar-tabela` usam `arredondar` (contratos). Em divergência de centavos na conferência, teste o outro modo antes de apontar erro.
- `--formato tabela|csv|json` — `tabela` gera Markdown com números BR; `json`/`csv` para uso por outra skill.
- `--salvar-indices <arquivo.json>` grava os índices usados (auditoria); `--indices <arquivo.json>` refaz o cálculo offline com esses mesmos valores.

Entradas: números `1.234,56` | `1234,56` | `1234.56` | `(21.000,00)`; competências `MM/AAAA`. Parâmetros exatos → `<comando> --help`.

| Comando | Uso | Referência (ler só se usar) |
|---|---|---|
| `liquidacao --tipo 4.2-fazenda\|4.2-privado\|4.3 --parcela MM/AAAA=valor … \| --parcelas arq.csv --citacao MM/AAAA --base MM/AAAA [--honorarios-pct N] [--detalhar]` | Planilha completa com regras do Manual 2026 por período: correção, juros, Selic, taxa legal, consolidação, defasagem de competência. CSV: `competencia;valor` | — |
| `juros --tipo … --inicio MM/AAAA --citacao MM/AAAA --base MM/AAAA` | Coeficiente e percentuais de uma competência + memória mês a mês | — |
| `taxa-legal --indice ipca15\|inpc --inicio MM/AAAA --fim MM/AAAA` | Taxa legal mensal (Selic − índice, piso zero), tabela do item 4.3.2 | — |
| `indice serie --indice <apelido\|código> --inicio --fim [--acumular]` · `indice fator-selic --competencia` · `indice apelidos` | Série do SGS; coeficiente acumulado; fator Selic 8 casas | [indices-oficiais.md](references/indices-oficiais.md) |
| `coeficiente <var%> …` | Encadear variações informadas | — |
| `atualizar --principal --coeficiente [--juros-pct] [--honorarios-pct]` | Principal × coeficiente + juros + honorários | — |
| `juros-simples --principal --taxa-mensal-pct --meses` | J = P × i × n | — |
| `juros-compostos calcular\|verificar …` | Montante composto; montante informado × regimes | [juros-compostos.md](references/rotinas/juros-compostos.md) |
| `price gerar\|verificar …` · `sac gerar\|verificar …` | Tabela esperada / conferência de tabela informada | [tabela-price.md](references/rotinas/tabela-price.md) · [tabela-sac.md](references/rotinas/tabela-sac.md) |
| `verificar-tabela --tabela arq.csv [--principal] [--taxa-mensal-pct]` | Consistência interna sem presumir o sistema | [verificacao-de-tabela.md](references/rotinas/verificacao-de-tabela.md) |
| `honorarios --base valor --salario-minimo v\|--data-sm MM/AAAA --percentuais "I;II;III;IV;V"` | Art. 85, §§ 3º e 5º, CPC — faixas escalonadas | — |
| `selftest` | Reproduz os exemplos do Manual CJF 2026 (offline) | — |

- `liquidacao` cobre os itens 4.2 (Fazenda e não Fazenda) e 4.3. Para demais itens (4.4–4.9, Cap. 2), competência anterior às séries do SGS ou critério do título diverso do manual, monte por fase com `indice`/`coeficiente`/`atualizar` (ou Python ad hoc importando `nucleo.py`).
- Tabelas de amortização a conferir → CSV com cabeçalho `periodo,saldo_inicial,juros,amortizacao,prestacao,saldo_final` (separador `;` quando os números usam vírgula decimal).
- Ao concluir que uma tabela ou cálculo apresenta irregularidade, não presuma automaticamente a causa jurídica (ex.: anatocismo) — reporte o achado aritmético e remeta ao manual ou ao usuário a qualificação jurídica.

### Passo 5 — Entregar o resultado

- **Consulta direta:** redija o parecer usando [parecer.md](assets/templates/parecer.md), preenchendo apenas as seções pertinentes. Antes de redigir, leia [memory.md](references/memory.md).
- **Uso interno por outra skill/fluxo:** entregue apenas o resultado técnico pedido (índice/valor usado com fonte, memória de cálculo, conclusão objetiva), mantendo as mesmas Limitações Absolutas.

## Limitações Absolutas

- Não invente, estime ou aproxime valores de índices econômicos. Todo valor numérico deve vir do usuário, dos autos ou de consulta oficial feita no momento.
- Não decida qual índice/taxa é juridicamente aplicável em caso de conflito entre o manual e o título judicial — o título judicial prevalece; em caso de ambiguidade, pergunte.
- Não cite jurisprudência além da já referenciada no manual ou fornecida expressamente pelo usuário.
- Não emita juízo sobre o mérito da causa. O parecer de contadoria é técnico (índices, cálculos e procedimento), não decisório.
- Sempre registre a fonte e a data de consulta de qualquer índice obtido externamente.

## Arquivos de referência

- `references/manual-de-calculos-2026/` — Manual de Cálculos CJF 2026 (Res. CJF 990/2026).
- [indices-oficiais.md](references/indices-oficiais.md) — apelidos, códigos SGS, fontes fora do SGS e defasagem de competência.
- [memory.md](references/memory.md) — regras e preferências de apresentação.
- [parecer.md](assets/templates/parecer.md) — estrutura do parecer técnico (consulta direta).
- [contadoria.py](scripts/contadoria.py) e `references/rotinas/` — motor de cálculo e guias específicos por rotina.
