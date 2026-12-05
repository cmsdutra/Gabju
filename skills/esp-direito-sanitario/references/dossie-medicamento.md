# Dossiê Técnico-Científico de Medicamento (Complementação do Agente)

Guia de estruturação e complementação técnico-científica de medicamento para apoiar análises e minutas em saúde pública — seja sobre a saída do motor determinístico (`scripts/triagem_medicamento.py`), seja quando o levantamento das fontes oficiais ocorrer de forma assistida no chat.

## Princípios

- **Zero alucinação:** toda afirmação clínica, estudo, posologia ou decisão regulatória precisa citar fonte verificável (bula oficial Anvisa, DOI/PubMed/NEJM/Lancet/JAMA/Cochrane, parecer FDA/EMA/PMDA, relatório/portaria Conitec, PCDT). Se uma informação não puder ser confirmada, registre a lacuna explicitamente.
- **Aritmética sempre por ferramenta:** cálculo de custo mensal/anual (PMVG × posologia) sempre via Python quando disponível, nunca mentalmente.
- **LGPD:** nunca incluir nome de parte, CPF ou número de processo judicial em dossiês genéricos reutilizáveis.
- **Preservação em reexecuções:** quando trabalhar sobre arquivo gerado pelo motor, preencha **dentro** dos marcadores `<!-- agente:complemento:inicio -->` e `<!-- agente:complemento:fim -->`, para que reexecuções futuras das tabelas determinísticas não apaguem a revisão científica.

## Roteiro da Complementação

### 1. Caracterização farmacológica, bula e posologia (Anvisa)
Consultar Bulário Eletrônico da Anvisa (`consultas.anvisa.gov.br/#/bulario/`) ou bula profissional vigente do medicamento de referência:
- **Identificação:** princípio ativo (DCB), nome comercial de referência, existência de genéricos/biossimilares, classe terapêutica e código ATC.
- **Mecanismo de ação:** síntese objetiva em 1 parágrafo.
- **Indicações aprovadas em bula (Anvisa):** listar textualmente ou em tópicos fiéis à bula.
- **Enquadramento do caso (on-label × off-label):** declarar expressamente se o CID/indicação da demanda está coberto pela bula aprovada (incluindo faixa etária, linha de tratamento e subtipo clínico) ou se configura uso *off-label*.
- **Posologia e modo de uso:** dose de indução e manutenção, via de administração, intervalo/ciclo, duração prevista, necessidade de ambiente hospitalar/centro de infusão e ajustes relevantes.
- **Perfil de segurança e monitoramento:** eventos adversos graves, contraindicações, alertas em bula (*black box* / precauções) e exames periódicos exigidos (útil para fixação de contracautelas na decisão).

### 2. Estimativa de custo anual do tratamento (PMVG × posologia)
Cruzar a posologia da bula com o **menor PMVG aplicável** da tabela CMED:
- Informar qual apresentação da tabela CMED foi adotada (preferir menor PMVG entre referência/genérico/biossimilar compatível).
- Verificar incidência de **ICMS 0% / CONFAZ 87** (quando `Sim`, usar PMVG 0%; caso contrário, usar a alíquota estadual aplicável — ex.: PMVG 18% ou 20%).
- Apresentar memória de cálculo transparente (unidades por mês × 12 meses × PMVG = custo anual estimado) para fins de **Tema 1.234/STF** (competência federal × estadual, piso de 210 salários mínimos) e **art. 292, § 2º, CPC** (valor da causa).

### 3. Situação regulatória internacional (FDA, EMA, PMDA/NICE)
- Indicar se há aprovação na **FDA** (EUA) e na **EMA** (União Europeia) — e, quando relevante, **PMDA** (Japão) ou avaliação de custo-efetividade no **NICE** (Reino Unido).
- Registrar data de aprovação, indicação aprovada (confrontando se é mais ampla ou restrita que a da Anvisa) e o estudo pivotal que embasou o registro.

### 4. Evidências científicas de eficácia e segurança (Tema 6/STF — MBE)
Priorizar evidências de alto nível exigidas pelo Tema 6 do STF (ensaios clínicos randomizados — ECR —, revisões sistemáticas e metanálises em periódicos revisados por pares):
- **Estudo(s) pivotal(is) (ECR):** referência completa (autor, ano, periódico, DOI), desenho, população (N e critérios), intervenção × comparador, desfecho primário e secundários com medidas de efeito (HR, RR, NNT, medianas, IC 95%) e eventos adversos graves.
- **Revisões sistemáticas / metanálises:** síntese dos resultados e certeza da evidência (GRADE, se disponível).
- **Evidências específicas para uso *off-label* (obrigatório quando a indicação não constar em bula):** destacar explicitamente se existem ECRs ou metanálises para aquela indicação *off-label* específica ou se o pedido se apoia apenas em estudos observacionais, séries de casos ou plausibilidade biológica (ponto decisivo no controle do Tema 6/STF).

### 5. Alternativas terapêuticas no SUS e excepcionalidade (Tema 6/STF)
- **Alternativas padronizadas no SUS/PCDT:** listar os medicamentos/procedimentos disponíveis na RENAME/PCDT para o mesmo CID/condição.
- **Comparativo técnico:** confrontar eficácia, efetividade, segurança e tolerabilidade do fármaco pleiteado frente às opções do SUS; indicar o que a prova clínica dos autos precisará demonstrar (falha terapêutica prévia, contraindicação, intolerância ou inexistência de substituto equivalente).

### 6. Referências verificáveis
- Listar ao final (com URLs ou DOIs) todas as fontes consultadas na complementação (bulas, artigos, agências reguladoras, portarias/relatórios Conitec).
- Sintetizar os achados críticos (on-label/off-label, custo anual estimado, nível de evidência e existência ou não de alternativa equivalente no SUS).
