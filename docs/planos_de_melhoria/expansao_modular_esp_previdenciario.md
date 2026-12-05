# Plano de expansão modular da especialidade previdenciária

Data: 13/10/2026 (revisado em 05/12/2026 para a base `0.7.0`). Status: proposta revisada para implementação.

> **Fonte primária:** este repositório (`gabju`) é a fonte de verdade desta expansão; as evoluções consolidadas aqui poderão ser migradas posteriormente para outros ambientes.

## 1. Objetivo e abrangência

Transformar `skills/esp-previdenciario` em uma especialidade com entrada única e módulos acionáveis conforme o objeto da demanda. Cada módulo deve permitir análise jurídica independente, recorrer a cálculos apenas quando necessários e encaminhar a redação judicial às skills de minuta existentes.

O escopo principal é o RGPS e, em módulo próprio, o BPC/LOAS. Abrange aposentadorias comuns, especiais, rurais/híbridas, da pessoa com deficiência e de professor; benefícios por incapacidade; auxílio-acidente; pensão por morte; auxílio-reclusão; salário-maternidade; revisões e restabelecimentos. RPPS, previdência complementar e regimes militares ficam fora desta expansão e devem ser identificados na triagem, sem aplicação automática de regras do RGPS.

Este documento define arquitetura e tarefas de desenvolvimento. Não constitui catálogo de requisitos legais vigentes: cada módulo deverá validar legislação e jurisprudência em fontes oficiais antes de incorporar regras ou fórmulas.

## 2. Diagnóstico do repositório (base `0.7.0`)

A versão atual (`0.7.0`) de `skills/esp-previdenciario` já reúne dois fluxos consolidados — motor de CNIS/RMI e análise jurídica de tempo especial (`references/tempo-especial.md`, PPP/LTCAT, conversão e ADI 6309) — com melhorias recentes de extração e cálculo. A expansão deve preservar esse trabalho, em vez de reconstruir a especialidade a partir apenas do calculador.

Recursos reutilizáveis:

- `scripts/extrair_cnis.py` e `scripts/leitura.py` (sobre `scripts/pdf_ocr/`): extração de PDF nativo ou escaneado com OCR seletivo, TXT rotulado/posicional e JSON canônico.
- `scripts/analisar_cnis.py` e `scripts/_cnis_engine.py`: cálculo stdlib de tempo, concomitâncias, remunerações, RMI e regras de transição (saída JSON/Markdown).
- `scripts/gerar_planilha_cnis.py` e `scripts/pdf_judicial.py`: planilha previdenciária `.xlsx` com fórmulas vivas, 15 linhas manuais e projeção de aposentadoria especial (ADI 6309), mais conversão opcional para PDF judicial via LibreOffice.
- `references/tempo-especial.md`: análise jurídica de especialidade.
- Referências de cálculo (`regras-calculo.md`), índices MPS (`mps-indices-spec.md` + tabelas em `references/.cache/`) e parâmetros RGPS (`parametros-rgps-spec.md`).
- Estrutura de relatório (`assets/relatorio-tecnico.md`) e testes existentes.

Limitações a enfrentar:

- O fluxo obrigatório de cálculo de CNIS não pode ser pré-requisito universal para análise previdenciária (ex.: BPC/LOAS, incapacidade, prova rural, dependência na pensão).
- O calculador de aposentadoria comum não deve fornecer automaticamente valores de outras espécies.
- Tempo de contribuição, carência e qualidade de segurado precisam de tratamentos distintos.
- A documentação das fórmulas existentes precisa de conferência contra o código antes de servir como núcleo compartilhado.
- Embora `gerar_planilha_cnis.py` já projete datas da aposentadoria especial (ADI 6309) a partir de fatores informados, o motor não decide a especialidade nem automatiza os requisitos ou a RMI das demais espécies previdenciárias/assistenciais.

## 3. Arquitetura proposta

Manter uma skill pública, `esp-previdenciario`, com `SKILL.md` curto: escopo, triagem, tabela de acionamento, regras comuns e encaminhamentos. Os módulos internos terão instruções próprias, referências e critérios de saída. Ler apenas os módulos pertinentes ao pedido.

Estrutura sugerida, com nomes sujeitos a ajuste durante a implementação:

```text
skills/esp-previdenciario/
  SKILL.md
  references/
    roteamento.md
    comuns/
      regime-temporal.md
      qualidade-segurado-carencia.md
      prova-e-rastreabilidade.md
      fontes-oficiais.md
      questoes-processuais.md
    modulos/
      aposentadorias-comuns.md
      aposentadoria-especial.md     # evolução modular de tempo-especial.md
      incapacidade.md               # 1ª onda (prioritário)
      bpc-loas.md                   # 1ª onda (prioritário)
      pensao-morte.md               # 1ª onda (prioritário)
      # 2ª onda (sob demanda real, após avaliar consulta ativa vs. notas estáticas):
      # rural-hibrida.md, aposentadoria-pcd.md, aposentadoria-professor.md,
      # auxilio-acidente.md, auxilio-reclusao.md, salario-maternidade.md,
      # revisao-restabelecimento.md
  scripts/
    [scripts atuais preservados: extrair_cnis, analisar_cnis, gerar_planilha_cnis, pdf_judicial...]
    # scripts adicionais apenas onde houver aritmética determinística real
    # (ex.: período de graça/qualidade, renda per capita BPC/reclusão, cotas de pensão)
  assets/
    matriz-requisitos-provas.md
    sintese-modulo.md
    relatorio-tecnico.md
  tests/
    fixtures/
    ...
```

> **Decisão em aberto sobre manutenção normativa:** antes de expandir para além da 1ª onda (núcleo + `aposentadoria-especial` + `incapacidade`, `bpc-loas` e `pensao-morte`), avaliar se os demais módulos devem carregar notas jurídicas estáticas ou apoiar-se em um mecanismo de pesquisa/consulta estruturada a fontes oficiais, reduzindo o custo de atualização frente a mudanças frequentes de STF, STJ e TNU.

Os arquivos de módulos são instruções internas, não skills públicas novas. A necessidade de skills separadas deverá ser reavaliada somente se algum módulo passar a ter manutenção, ferramentas ou fluxo suficientemente autônomos. A entrada única evita duplicação de regras e permite combinar módulos na mesma demanda.

## 4. Roteamento e acionamento

1. Identificar regime, benefício, operação solicitada e datas relevantes.
2. Distinguir análise de requisitos, exame de provas, cálculo, revisão e minuta.
3. Selecionar o módulo principal e dependências estritamente necessárias.
4. Ler referências comuns apenas conforme as questões presentes.
5. Produzir matriz de requisitos, provas, controvérsias e pendências.
6. Executar cálculo somente com dados suficientes e fórmula validada para a espécie e o marco temporal.
7. Consolidar resultados sem confundir hipótese aritmética, fato documentado e conclusão jurídica.
8. Encaminhar à skill de minuta apropriada quando houver pedido de redação judicial.

| Pedido ou indício | Módulo principal | Complementos possíveis |
| --- | --- | --- |
| Tempo, idade, pontos, pedágios, aposentadoria comum | Aposentadorias comuns | CNIS, carência, cálculo |
| PPP, LTCAT, exposição, conversão, aposentadoria especial | Aposentadoria especial | CNIS, aposentadorias comuns |
| Trabalho rural, segurado especial, períodos urbanos e rurais | Rural/híbrida | Benefício solicitado, prova, carência |
| Aposentadoria por deficiência | Aposentadoria PCD | CNIS, prova funcional, cálculo próprio |
| Magistério e aposentadoria de professor | Aposentadoria de professor | CNIS, prova das funções, cálculo próprio |
| Incapacidade temporária ou permanente | Incapacidade | Qualidade, carência, perícia, cálculo próprio |
| Sequela com redução da capacidade laboral | Auxílio-acidente | Prova médica, enquadramento, cálculo próprio |
| Óbito e dependentes | Pensão por morte | Qualidade, dependência, cotas e duração |
| Reclusão e dependentes | Auxílio-reclusão | Qualidade, renda, dependência, marcos temporais |
| Parto, adoção ou evento equivalente relevante | Salário-maternidade | Categoria, qualidade, requisitos temporais |
| Benefício assistencial por idade ou deficiência | BPC/LOAS | Avaliação social, renda e deficiência |
| Revisão, cessação, suspensão, restabelecimento | Revisão/restabelecimento | Módulo do benefício de origem |

Regras de composição:

- “Pessoa com deficiência” não basta para distinguir aposentadoria PCD de BPC: identificar o pedido; se permanecer ambíguo, pedir apenas essa informação e avançar na organização das provas disponíveis.
- Prova rural é transversal: pode complementar salário-maternidade, pensão ou incapacidade, sem acionar automaticamente aposentadoria rural.
- Restabelecimento não possui requisitos materiais únicos: combinar com o benefício originário.
- Pedidos alternativos ativam os módulos correspondentes, com conclusões separadas e análise de compatibilidade.
- Ausência de CNIS não impede análise de BPC nem análise documental dos demais benefícios. Somente cálculos que dependam do CNIS exigem sua extração canônica e conferência.
- Invocação de módulo deve ser possível em linguagem natural, por exemplo: “analise apenas a dependência na pensão por morte” ou “confira somente a carência”.

## 5. Núcleo compartilhado

### 5.1. Contexto e regime temporal

Registrar benefício, categoria, regime, natureza previdenciária ou assistencial, pedidos e datas relevantes: DER, DIB, DCB, óbito, reclusão, evento gerador, início da incapacidade e períodos controvertidos, conforme o caso. Construir linha do tempo sem usar a DER como único marco legal para todas as espécies.

Cada regra deverá ter identificador, fonte oficial, intervalo de vigência, marco de incidência, versão e data de conferência. Alterações legislativas e decisões judiciais deverão ser examinadas quanto a alcance, eficácia e eventual modulação.

### 5.2. Filiação, qualidade, carência e tempo

Criar serviços e referências separados para filiação/categoria, qualidade de segurado e período de graça, carência, tempo contributivo, recolhimentos em atraso e competências que exigem tratamento específico. Compartilhar fatos e períodos, preservando as diferentes consequências jurídicas por benefício.

Não equiparar automaticamente meses do CNIS a carência, nem aplicar exceções de uma espécie a outra. Informações não comprovadas devem permanecer como hipóteses ou pendências.

### 5.3. Prova e rastreabilidade

Associar cada fato à peça, identificador e página ou trecho disponível. Classificar como documentado, alegado, controvertido ou não informado. Usar matriz com requisito, prova favorável, prova contrária, lacuna, diligência e conclusão provisória.

Antes de analisar anexos, aplicar `auditar-prompt-injection` conforme seu escopo. Priorizar leitura direta; recorrer a `indexar-pdf` somente diante de dificuldade concreta, mantendo a extração canônica própria para cálculo de CNIS.

### 5.4. Cálculos e fontes

Separar cálculo numérico de seleção jurídica da regra. Cada calculador deve declarar entradas mínimas, fórmula, vigência, arredondamento, parâmetros e limitações. Não preencher índices, rendas ou datas desconhecidas por estimativa silenciosa.

Consultar fontes oficiais adequadas: legislação federal, STF, STJ, TNU/CJF, tribunais competentes, INSS, MPS e IBGE, conforme a matéria. Registrar fonte, data de consulta e situação da tese. Se não for possível confirmar regra decisiva, manter a conclusão correspondente pendente.

### 5.5. Questões processuais

Criar apoio transversal para competência, interesse de agir, requerimento administrativo, prescrição, decadência quando pertinente, prova pericial, tutela e limites do pedido. Não transferir automaticamente regras processuais previdenciárias ao BPC ou entre espécies diferentes.

## 6. Especificação dos módulos

| Módulo | Entradas centrais | Análise e entregáveis | Limites e validação |
| --- | --- | --- | --- |
| Aposentadorias comuns | CNIS conferido, nascimento, DER, categoria e períodos | Direito adquirido, regras aplicáveis, carência, tempo, comparação e RMI por cenário | Auditar fórmulas atuais; validar marcos, progressões e projeções |
| Aposentadoria especial | PPP/LTCAT, funções, agentes, períodos e pedido | Matriz de exposição, prova técnica, enquadramento, conversão e requisitos próprios | Reutilizar referência existente; implementar cálculo próprio; conferir precedentes e seus efeitos |
| Rural/híbrida | Histórico rural/urbano, documentos, vínculos familiares e datas | Categoria, economia familiar, prova por período, carência e composição de períodos | Não presumir atividade pela profissão; não converter toda prova rural em tempo contributivo comum |
| Aposentadoria PCD | Histórico contributivo, avaliação funcional, início e variações da deficiência | Modalidade por idade ou tempo, períodos e graus, avaliação biopsicossocial e cenários | Não equiparar diagnóstico, deficiência e incapacidade; cálculo específico com premissas periciais |
| Aposentadoria de professor | Vínculos, funções, estabelecimentos e períodos | Qualificação do magistério, prova das atividades e regras próprias | Separar funções/níveis conforme regra validada; evitar enquadramento pela denominação do cargo |
| Incapacidade | CNIS se necessário, documentos médicos, laudos, profissão, datas e histórico administrativo | Temporária/permanente, capacidade para atividade, reabilitação, qualidade, carência, preexistência/agravamento, termos e RMI | Diagnóstico isolado não determina incapacidade; explicitar lacunas e quesitos periciais |
| Auxílio-acidente | Evento, consolidação, sequela, ocupação, categoria e laudos | Redução da capacidade, nexo, enquadramento, termo inicial, cálculo e acumulação | Não tratar como benefício temporário de incapacidade; conferir espécie e competência |
| Pensão por morte | Óbito, histórico do instituidor, dependentes, relações familiares e benefício anterior | Qualidade/direito relevante do instituidor, dependência, habilitação, cotas, duração, termos e cálculo | Avaliar cada dependente; conferir alterações de composição e regime na data pertinente |
| Auxílio-reclusão | Reclusão, regime, histórico do segurado, renda e dependentes | Requisitos do instituidor/dependentes, critério econômico, duração, suspensão/cessação e cálculo | Não importar integralmente a lógica da pensão; validar critérios por marco temporal |
| Salário-maternidade | Evento e data, categoria, vínculos, requerimento e remuneração | Titularidade, qualidade, requisitos aplicáveis à categoria, duração, responsável e valor | Conferir mudanças normativas/jurisprudenciais; não perpetuar requisitos superados |
| BPC/LOAS | Idade ou deficiência, grupo familiar, renda, CadÚnico quando pertinente, despesas e avaliação social | Requisitos assistenciais, deficiência/impedimentos, vulnerabilidade, renda/exclusões, termos e revisão | Não exigir qualidade de segurado, carência ou RMI contributiva; não reduzir análise social a operação numérica |
| Revisão/restabelecimento | Benefício originário, ato, motivo, datas, memória de cálculo e processo administrativo | Erro alegado, cessação/suspensão, fatos novos, limites temporais, diferenças e prova necessária | Acionar módulo material; distinguir revisão jurídica, aritmética e recuperação da prestação |

Cada referência modular deverá conter: gatilhos; exclusões; entradas obrigatórias e opcionais; perguntas condicionais; roteiro jurídico; matriz probatória; interface de cálculo; fontes; saída; pendências; exemplos de acionamento e casos de regressão.

## 7. Contratos de saída (enxutos)

Em vez de manter schemas JSON formais e envelopes versionados para todas as espécies, a padronização da análise jurídica ocorre via **templates/matrizes Markdown leves** (`assets/matriz-requisitos-provas.md` e `assets/sintese-modulo.md`), preservando o JSON canônico de CNIS apenas para o motor de extração e cálculo.

- **Análise jurídica/probatória (Markdown):** objeto e módulos usados; regime temporal; fatos e provas com Id./página; matriz de requisitos (`demonstrado`, `nao_demonstrado`, `controvertido` ou `pendente`); controvérsias; resultados numéricos e memória (quando houver script validado); conclusão condicionada (`favoravel`, `desfavoravel` ou `inconclusiva`); pendências/diligências e fontes verificadas.
- **Scripts Python determinísticos:** reservados exclusivamente a operações com aritmética relevante — CNIS/tempo/RMI (já existente), período de graça/qualidade de segurado, renda per capita (BPC/auxílio-reclusão) e cotas de pensão —, sem criar calculadores artificiais para módulos eminentemente probatórios.
- **Formatos de entrega preservados:** síntese no chat e JSON/Markdown por padrão; relatório técnico (`assets/relatorio-tecnico.md`), planilha `.xlsx` (`gerar_planilha_cnis.py`) e PDF judicial (`pdf_judicial.py`) continuam sob pedido expresso ou conforme o fluxo da skill. Dados sensíveis devem ser reduzidos ao necessário, usando apenas casos sintéticos nos testes.

## 8. Integração com as skills judiciais

- A especialidade entrega análise material, questões probatórias e cálculos à skill de minuta acionada.
- `minutar-sentenca`, `minutar-tutela`, `minutar-saneamento`, `minutar-interlocutoria`, `minutar-despacho` e `minutar-embargos` preservam seus escopos e critérios de uso.
- `minutar-dispositivo` cuida da deliberação e providências quando o fluxo chegar a essa etapa.
- `esp-contadoria-judicial` recebe valores e marcos validados para atrasados, correção e juros; não decide elegibilidade nem substitui o calculador da espécie.
- `validar-citacoes` confere referências quando acionada segundo seu escopo; `revisar-texto` revisa minuta existente.
- Atualizar a descrição da especialidade, a ajuda e os pontos de integração para refletir módulos efetivamente disponíveis.

## 9. Etapas de implementação

| Etapa | Entregas | Dependências | Critério de conclusão |
| --- | --- | --- | --- |
| 0 — Auditoria da base (`0.7.0`) | Inventário dos fluxos atuais (`extrair_cnis`, `analisar_cnis`, `gerar_planilha_cnis`, `pdf_judicial`, `tempo-especial.md`), confronto referência/código e lacunas | Nenhuma | Matriz de capacidade atual fechada; divergências corrigidas antes de expandir |
| 1 — Núcleo e roteamento | Entrada única (`SKILL.md` curto), `roteamento.md`, referências comuns, templates Markdown leves (`matriz-requisitos-provas.md`, `sintese-modulo.md`) e modularização de `tempo-especial.md` | Etapa 0 | Roteamento validado; fim da exigência universal de CNIS; fluxos `0.7.0` preservados |
| 2 — 1ª onda (trio prioritário) | Módulos `incapacidade`, `bpc-loas` e `pensao-morte` (análise jurídica/probatória primeiro; scripts pontuais só onde houver aritmética real) | Etapa 1 | Cada módulo analisável isoladamente; cálculo habilitado apenas onde validado |
| 3 — Ponto de decisão (pesquisa × estático) | Avaliar adoção de pesquisa/consulta estruturada a fontes oficiais antes de abrir a 2ª onda | Etapa 2 | Decisão documentada sobre o modelo de manutenção normativa |
| 4 — 2ª onda (sob demanda) | Demais prestações (`auxilio-acidente`, `auxilio-reclusao`, `salario-maternidade`), aposentadorias específicas (`rural-hibrida`, `aposentadoria-pcd`, `aposentadoria-professor`) e `revisao-restabelecimento` | Etapa 3 | Módulos adicionados um por vez conforme demanda real do gabinete |
| 5 — Consolidação e integração | Regressão integrada, atualização de `ajuda`/`README.md`, versionamento e empacotamento | Etapas anteriores | Critérios de aceite atendidos; limites ainda existentes explicitados |

Prioridade enxuta: núcleo + modularização do existente → trio prioritário (`incapacidade`, `bpc-loas`, `pensao-morte`) → decisão sobre pesquisa dinâmica → 2ª onda sob demanda.

## 10. Estratégia de verificação

Planejar casos sintéticos representativos, com resultado esperado conferido independentemente da implementação. Testes não devem apenas reproduzir as mesmas fórmulas do código.

- Roteamento: cada modalidade isolada, pedidos alternativos, casos ambíguos e regime fora do escopo.
- Independência: BPC sem CNIS; análise de PPP sem cálculo; dependência na pensão sem reconstrução contributiva desnecessária.
- Temporalidade: evento antes/depois de alteração relevante, múltiplos marcos, direito adquirido e parâmetros indisponíveis.
- Prova: documentação ausente, conflitante ou insuficiente; laudo médico sem avaliação laboral; deficiência sem delimitação temporal; prova rural descontínua.
- Cálculo: valores de referência, limites, cotas, arredondamento, diferenças entre espécies e rejeição de entradas incompletas.
- Composição: rural com salário-maternidade; pensão com histórico de incapacidade; revisão com benefício originário; tempo especial com aposentadoria comum.
- Regressão: extração canônica, concomitâncias, relatórios e fluxo de tempo especial existentes.
- Redação: evidência rastreável, nenhuma fonte inventada, hipóteses expressas e diligências relacionadas a lacunas concretas.

Cada módulo deve ser liberado primeiro para análise jurídica/probatória se seu calculador ainda não estiver validado. A indisponibilidade de cálculo deve aparecer na saída; jamais ser compensada por fórmula de outra modalidade.

## 11. Critérios gerais de aceite

1. Todas as modalidades deste plano possuem gatilhos, instruções e limites próprios.
2. É possível solicitar apenas uma questão de um módulo sem executar toda a especialidade.
3. Apenas referências pertinentes são carregadas; dependências e combinações são explicáveis.
4. CNIS, carência, qualidade e tempo não são exigidos ou confundidos indiscriminadamente.
5. Cada conclusão relevante tem suporte probatório e fonte jurídica identificável.
6. Regras e cálculos respeitam espécie e marco temporal, com validação independente.
7. Pendências impedem apenas as conclusões que delas dependem, preservando a análise útil restante.
8. A especialidade se integra às minutas existentes sem duplicar seus procedimentos.
9. Os fluxos atuais continuam disponíveis e os formatos permanecem compatíveis.
10. A descrição pública distingue análise jurídica disponível de cálculo automatizado disponível.

## 12. Próximo incremento concreto

Iniciar pela etapa 0 e produzir uma matriz de capacidade atual: objeto, referência, função de cálculo, entradas, regra/fontes, testes e pendências. Em seguida, implementar o roteamento com os dois fluxos já existentes e o contrato de saída. Adicionar novos módulos um por vez, com referências jurídicas verificadas e critérios de aceite próprios.

Este plano não altera a skill nem habilita novas modalidades por si só. A conclusão de cada incremento deve atualizar o inventário de capacidade e declarar quais análises e cálculos já estão operacionais.

## 13. Materiais a fornecer para implementação e validação

O núcleo modular e o roteamento podem ser implementados com os recursos existentes no projeto. Não é necessário preparar arquivos de teste nem reunir exemplos de todas as modalidades antes de iniciar.

Para desenvolver e validar cada módulo, solicitar progressivamente os seguintes materiais:

| Material | Conteúdo desejado | Finalidade |
| --- | --- | --- |
| Casos representativos | Preferencialmente três por modalidade: um favorável, um desfavorável e um com prova insuficiente ou controvérsia | Verificar requisitos, limites e tratamento de pendências |
| Peças essenciais | Pedido inicial, decisão administrativa e documentos relevantes: CNIS, perícia, PPP, documentos familiares ou estudo social, conforme o benefício | Validar leitura, extração, rastreabilidade e análise probatória |
| Resultado esperado | Conclusão sobre o caso, pontos decisivos e questões que devem permanecer pendentes; uma nota curta é suficiente | Estabelecer uma referência independente para avaliar a análise jurídica |
| Modelos do gabinete | Minutas ou análises que representem o padrão desejado, especialmente critérios de prova e diligências usuais | Adequar a análise e os encaminhamentos ao padrão de trabalho |
| Referências preferidas | Teses, precedentes e orientações utilizados pelo gabinete | Direcionar a pesquisa, com conferência das fontes oficiais e da atualidade durante a implementação |
| Cálculos conferidos | Entradas, datas, regra aplicada, memória de cálculo e resultado validado | Validar a automatização de valores para cada espécie e regime temporal |

Os documentos podem ser anonimizados e os casos podem ser fictícios. A transformação dos exemplos em fixtures e testes integra o trabalho de implementação; o usuário não precisa escrever JSON, scripts ou testes automatizados.

O material mais valioso é o resultado esperado acompanhado de sua justificativa. Documentos sem essa indicação ajudam na extração e na análise, mas oferecem menos segurança para verificar a correção jurídica. Uma minuta fornecida deve ser tratada como referência de trabalho, com conferência de suas premissas e fontes.

### Entrega inicial sugerida

Começar por incapacidade, BPC/LOAS e pensão por morte, conforme a prioridade do plano. Para o primeiro módulo, entregar um caso completo e a análise esperada; depois acrescentar as situações de negativa e dúvida. Os cálculos conferidos podem ser entregues quando começar a implementação do calculador correspondente.

Enquanto os exemplos são reunidos, avançar na arquitetura, nos contratos de dados, no roteamento e na preservação dos fluxos atuais. A ausência de material de um módulo não deve impedir o desenvolvimento das partes independentes.
