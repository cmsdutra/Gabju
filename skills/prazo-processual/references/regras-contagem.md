# Regras de contagem de prazo processual

Base para resolver os parâmetros do script `scripts/calcular_prazo.py` (marco, contagem, dobro). Ler antes de decidir qualquer ponto ambíguo — o script não julga isso.

## 1. Termo inicial por tipo de comunicação (CPC art. 231)

| `--marco-tipo` | Data a pedir ao usuário | Fundamento |
|---|---|---|
| `correio` | data de juntada aos autos do AR | art. 231, I |
| `oficial-justica` | data de juntada do mandado cumprido | art. 231, II |
| `ato-direto` | data do ato praticado por escrivão/chefe de secretaria | art. 231, III |
| `eletronica` | data de **envio** da comunicação (PJe/Domicílio Judicial Eletrônico) | Lei 11.419/2006 art. 5º; Res. CNJ 455/2022 |
| `edital` | data de fim do prazo do edital | art. 231, IV |
| `carta` | data de juntada da carta (precatória/rogatória/de ordem) cumprida | art. 231, VI |
| `djen` | data de **disponibilização** no Diário de Justiça Eletrônico Nacional | Res. CNJ 455/2022 c/c art. 224, §3º |

Dado ausente (usuário não informou) → **pergunte**, nunca presuma a partir da data do protocolo ou de convenção informal.

## 2. Intimação/citação eletrônica — PJe e Domicílio Judicial Eletrônico

- Prazo de consulta: **10 dias corridos** contados do envio, correndo independentemente de feriado/fim de semana (STJ, 10/10/2025: natureza do prazo é de dias corridos por disposição legal expressa, sem prorrogação de termo inicial ou final).
- Consultado dentro do prazo → marco efetivo = data da consulta real (`--data-consulta`). Não consultado → marco efetivo = 10º dia corrido após o envio (intimação automática).
- Termo inicial da contagem do prazo processual em si = primeiro dia útil seguinte ao marco efetivo (CPC art. 224 c/c art. 231, V).
- `--base-legal cnj-455` só troca o texto do fundamento exibido (Domicílio Judicial Eletrônico/entes públicos e grandes litigantes cadastrados) — a aritmética é idêntica à da Lei 11.419/2006.
- Domicílio Judicial Eletrônico (Res. CNJ 455/2022, alterada pela Res. CNJ 569/2024) é a plataforma nacional obrigatória para citação/intimação pessoal de entes públicos, empresas e demais sujeitos cadastrados; substitui a citação por correio/oficial nesses casos, mas a mecânica de prazo de consulta é a mesma da Lei 11.419/2006.

## 3. DJEN — Diário de Justiça Eletrônico Nacional

Usado para intimações **não pessoais** (advogados/procuradores), desde 16/05/2025 em todo o Judiciário (Res. CNJ 455/2022).

- Disponibilização (dia em que a comunicação entra no sistema) ≠ publicação.
- Publicação = **primeiro dia útil seguinte** à disponibilização (CPC art. 224, §3º, replicado pela Res. CNJ 455/2022).
- Início da contagem do prazo = primeiro dia útil seguinte à publicação.
- Exemplo: disponibilizado terça-feira útil → publicado quarta-feira → prazo começa a correr quinta-feira.
- O script (`--marco-tipo djen`) já aplica as duas etapas a partir da data de disponibilização informada.

## 4. Dias úteis x dias corridos — exceções ao art. 219 CPC

Regra geral: prazos processuais previstos em lei ou fixados pelo juiz contam-se **em dias úteis** (CPC art. 219). Exceções a confirmar com o usuário quando o processo se enquadrar:

- **Juizados Especiais (Lei 9.099/1995)**: contagem em **dias corridos** — Enunciado 165 do FONAJE; posição consolidada nos juizados cíveis/fazendários/criminais.
- **Prazos de natureza administrativa** (Lei 9.784/1999, prazos internos de gestão do gabinete): dias corridos, salvo disposição em contrário.
- **Prazo de consulta eletrônica (10 dias, Lei 11.419/2006 art. 5º, §3º)**: sempre corridos (não é "prazo processual" para efeito do art. 219 — é prazo técnico de ficção legal), tratado à parte no script.
- Demais prazos do processo civil comum (inclusive Fazenda Pública, Ministério Público) e do processo do trabalho (aplicação subsidiária do CPC) → dias úteis.

Dúvida sobre o rito aplicável → pergunte ao usuário antes de fixar `--contagem`.

## 5. Prazo em dobro

Resolva o número final de dias **antes** de chamar o script (some o dobro ao `--dias`); o script não aplica multiplicadores.

- **Fazenda Pública** (art. 183 CPC) e **Defensoria Pública** (art. 186 CPC): prazo em dobro para todas as manifestações, **inclusive em autos eletrônicos** (STJ pacificado; a ressalva de meio eletrônico do art. 229 não se aplica a esses dispositivos específicos).
- **Litisconsortes com procuradores de escritórios distintos** (art. 229 CPC): prazo em dobro **apenas em autos físicos** — não se aplica a processo eletrônico (art. 229, §2º). Confirmar se os autos são físicos antes de dobrar.
- Prazo em dobro não se aplica quando há um único procurador para todos os litisconsortes, nem a prazos próprios do juiz.

## 6. Prorrogação do termo final (CPC art. 224, §único)

Se o dia do vencimento cair em dia não útil (feriado, fim de semana, suspensão de expediente/recesso, indisponibilidade do sistema), prorroga-se para o primeiro dia útil seguinte. Já aplicado automaticamente pelo script tanto na contagem em dias úteis (o Nº dia útil contado já é, por definição, útil) quanto na contagem em dias corridos (prorrogação explícita do dia provisório).

## 7. Suspensão de prazo

Recesso forense, feriados nacionais/forenses federais e suspensões avulsas suspendem o prazo. As tabelas empacotadas em `references/feriados/` cobrem feriados nacionais e forenses federais previstos em lei; feriados estaduais, municipais ou suspensões locais do tribunal podem ser informados via `--feriados-locais` ou `--feriado-extra`. Afastamento pessoal do magistrado **não** suspende prazo das partes.

## Fontes consultadas

- [Art. 219 do CPC – Contagem de prazo em dias úteis (Migalhas)](https://www.migalhas.com.br/coluna/jurisprudencia-do-cpc/424415/art-219-do-cpc--contagem-de-prazo-em-dias-uteis)
- [STJ: Prazo de dez dias corridos para consulta eletrônica é contado da data do envio (10/10/2025)](https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2025/10102025-Prazo-de-dez-dias-corridos-para-consulta-eletronica-de-intimacao-e-contado-da-data-do-seu-envio-.aspx)
- [Art. 231 do CPC — termo inicial por tipo de comunicação (Aurum)](https://www.aurum.com.br/blog/art-231-novo-cpc/)
- [Resolução CNJ 455/2022 (atos.cnj.jus.br)](https://atos.cnj.jus.br/atos/detalhar/4509)
- [Contagem de prazos com Domicílio Judicial Eletrônico e DJEN (TRT-12)](https://portal.trt12.jus.br/noticias/contagem-de-prazos-tem-novas-regras-com-o-domicilio-judicial-eletronico-dje-e-o-diario-de)
- [Citação e intimação no DJEN e DJE — tabela (Legalcloud)](https://legalcloud.com.br/citacao-intimacao-djen-dje-contar-prazo-tabela/)
