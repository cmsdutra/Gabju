# Especificação da Tabela de Atualização Monetária do MPS (Art. 33 Decreto 3.048/99)

## 1. Origem e Finalidade
- **Fonte Oficial**: Ministério da Previdência Social (MPS).
- **Página de Publicação**: [Índice de atualização das contribuições para cálculo do salário-de-benefício](https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/legislacao/indice-de-atualizacao-das-contribuicoes-para-calculo-do-salario-de-beneficio)
- **Finalidade**: Atualizar monetariamente os salários de contribuição a partir de julho de 1994 para a apuração da Renda Mensal Inicial (RMI) e do Salário de Benefício do Regime Geral de Previdência Social (RGPS).

## 2. Estrutura dos Arquivos (.xlsx)
O portal disponibiliza planilhas mensais denominadas `fatores_de_atualizacao_MM_AAAA_art_33.xlsx`.
- **Formato**: Pasta de trabalho Excel contendo:
  - Cabeçalho institucional com indicação da Portaria ministerial e mês de referência.
  - Coluna 1: Competência (armazenada como data serial do Excel, originada em 1899-12-30).
  - Coluna 2: Fator simplificado de multiplicação (precisão de 6 casas decimais).
- **Início da Série**: Julho de 1994 (Plano Real).
- **Término da Série**: Mês imediatamente anterior à competência de publicação da portaria.

## 3. Mecanismo de Cache e Extração Determinística
O módulo `skills/esp-previdenciario/scripts/mps.py`:
1. Procura a tabela primeiro no cache de downloads (`cache temporário do sistema (`gabju_cnis_cache/mps`)`) e nas tabelas versionadas do cofre (`references/.cache/fatores_mps_MM_AAAA.json`, já conferidas, só leitura).
2. Faltando, consulta a URL oficial, identifica a portaria e baixa o `.xlsx` só quando necessário.
3. Descompacta o arquivo via `zipfile` e analisa `sheet1.xml` e `sharedStrings.xml` de forma nativa e determinística (sem `openpyxl` ou `pandas`). Planilha sem fatores reconhecíveis = formato mudou → falha, sem gravar cache vazio.
4. Grava o espelho estruturado em `cache temporário do sistema (`gabju_cnis_cache/mps`)fatores_mps_MM_AAAA.json` (`CNIS_CALCULATOR_CACHE_DIR` troca a pasta-base). Para versionar uma tabela nova, copie o `.json` e o `.xlsx` para `references/.cache/`.
5. Falhas — sempre explícitas:
   - `--competencia-mps` pedida e não encontrada (local nem portal) → erro; nunca troca por outra competência.
   - Sem `--competencia-mps` e portal fora do ar → usa a tabela local mais recente (por ano/mês) e o terminal mostra `AVISO:` com a competência usada.
   - Nenhuma tabela local e portal fora do ar → erro.
