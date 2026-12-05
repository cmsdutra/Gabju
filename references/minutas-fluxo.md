# Fluxo comum das minutas judiciais

Tronco das skills `$minutar-sentenca`, `$minutar-tutela`, `$minutar-interlocutoria` e `$minutar-saneamento`. A `$minutar-embargos` usa as mesmas regras de orientação, checkpoint e registro, com um relatório próprio antes da análise. Cada skill traz só o que é próprio do ato: escopo, o que identificar, a estrutura lógica do plano, o template e os casos particulares.

Regra de manutenção: mudar o fluxo **aqui**. Regra que só vale para um ato fica na skill desse ato.

## Fase 0 — Preparação

1. **Contexto e anexos**: identifique o processo e os arquivos anexados à conversa. Se houver documentos de mais de um processo, pergunte ao usuário qual deve ser trabalhado.
2. **Orientações do usuário**: leia integralmente as orientações fornecidas na conversa ou em arquivo anexo antes de examinar as peças. Elas prevalecem sobre as regras gerais das skills, salvo incompatibilidade com limite legal, factual ou de segurança.
3. **Personalização**: leia [personalização do gabinete](personalizacao.md) para preencher dados institucionais e o fechamento; dados ausentes recebem placeholders padrão (`[LOCALIDADE/UF]`, `[UNIDADE JUDICIÁRIA]`), sem bloco de assinatura.
4. **Leitura dos anexos**: tente primeiro a leitura direta. Se houver dificuldade concreta que impeça acessar o conteúdo necessário (texto inacessível, truncado, ilegível ou falha de OCR), acione `$indexar-pdf` somente para os PDFs afetados, informando a dificuldade observada. Tamanho e quantidade de páginas isolados não justificam indexação. Quando houver `index.json` e pasta `textos/`, selecione as peças pelo índice. Dado marcado como ilegível é limite da leitura, não ausência nos autos.
5. **Apoio por matéria**:
   - matéria coberta por skill especialista (`$esp-direito-sanitario`, `$esp-improbidade`, `$esp-contadoria-judicial`, `$esp-previdenciario`) → carregue-a antes da Etapa 1;
   - necessidade de calcular ou conferir prazo processual → use `$prazo-processual`.
6. **Análises já feitas**: se a conversa ou os anexos já trouxerem análise de controvérsias ou análise de provas (`$analisar-controversias` / `$analisar-provas`), use-as como ponto de partida da Etapa 1, conferindo nas peças o que for decisivo, em vez de refazer o mapeamento.

## Orientação prévia suficiente

Só conta como orientação a indicação **expressa** de resultado, tese, argumento central ou encaminhamento decisório para a questão, fornecida pelo usuário nesta conversa ou em documento de orientação anexado. Tipo de ato, assunto, tema, prioridade, rito e outros metadados **não** bastam.

- **Orientação para todas as questões** → a Etapa 1 é dispensada (não a apresente nem peça confirmação). Registre brevemente as deliberações adotadas e vá direto à Etapa 2.
- **Orientação para parte das questões** → faça a Etapa 1 só das questões não cobertas e trate as demais como já deliberadas.
- **Sem orientação** → fluxo integral.

## Etapa 1 — Análise (checkpoint único obrigatório)

**Objetivo**: compreender o caso, mapear as questões e propor encaminhamentos **antes de qualquer redação**.

1. Leia as peças principais indicadas pela skill do ato.
2. Separe as questões pendentes. Agrupe as que compartilham a mesma premissa fático-jurídica e coloque as prefaciais e processuais antes das demais.
3. Mapeie normas e institutos aplicáveis, sem aprofundar.
4. Para cada questão, dê até três direcionamentos **genuinamente distintos**, com diferença real de resultado ou de fundamento, não de tom. Cada um leva título sintético, encaminhamento e justificativa em até três linhas. Indique o sugerido e por quê. Se a solução for técnica e única, apresente-a direto.
5. Se o encaminhamento exigir providência prática, aponte prazo, destinatário, forma de cumprimento e intimações.
6. Não redija minuta nem dispositivo nesta etapa.

Formato padrão (a skill do ato pode trocar "Questão" pelo termo próprio, como "Controvérsia" ou "Vício", ou definir blocos próprios):

```markdown
### ETAPA 1 — ANÁLISE

---

**[Questão N — Título sintético]**

[Síntese fática, com os Ids. relevantes.]
[Normas e institutos aplicáveis — só mapeamento.]

Direcionamentos possíveis:
  Opção A — [Título]: [encaminhamento + justificativa em até três linhas.]
  Opção B — [Título]: [...]
  Opção C — [Título, se aplicável]: [...]
[Direcionamento sugerido, com justificativa.]

[Pontos de atenção ou riscos, se houver.]

---

**RESUMO**

| Questão | Encaminhamento proposto | Fundamento principal |
|---|---|---|
| ... | ... | ... |

---
⚠️ Aguardo confirmação dos encaminhamentos ou instruções antes de prosseguir.
```

**STOP**: depois de apresentar a Etapa 1, aguarde a deliberação do usuário. É o **único checkpoint obrigatório** do fluxo.

## Registro auditável das deliberações

Depois da deliberação do usuário, ou ao adotar orientação prévia suficiente, e **antes da Etapa 2**, apresente de forma concisa no chat (separado da minuta, sem incorporá-lo ao texto do ato):

- as questões mapeadas, com os Ids. pertinentes;
- a origem e a deliberação adotada para cada questão;
- o quadro-resumo (questão, parte ou requerente, solução, fundamento principal).

## Etapa 2 — Plano de argumentação (sem checkpoint)

**Objetivo**: esqueleto argumentativo (*skeleton-of-thought*), não rascunho.

1. Para cada questão deliberada, use a estrutura lógica definida pela skill do ato, em frases de até duas linhas.
2. Cada tópico vira um bloco argumentativo da redação e pode ter subtópicos.
3. Questões com a mesma solução ou premissa (inclusive pedido principal e acessórios dependentes dela) formam bloco único; questões autônomas, tópico próprio. Uma única questão efetiva dispensa subtópicos.
4. Se o usuário forneceu esqueleto de pensamento, arquivo-modelo ou estrutura própria, incorpore-o ao plano sem citá-lo como fonte.

```markdown
### ETAPA 2 — PLANO DE ARGUMENTAÇÃO

**[Questão N — Título sintético]**

1. [O que o parágrafo fará — ex.: "Apresentar o instituto X e a norma Y."]
2. [Aplicação ao caso — ex.: "Aplicar o requisito Z ao Id. XXXXX."]
    2.1. [Subtópico, se necessário.]
3. [Refutação — ex.: "Refutar a tese da ré de que [...], com base em [...]."]
4. [Providência prática, se houver.]
5. [Conclusão parcial.]

**CONCLUSÃO GERAL**
- [Síntese do que será deliberado.]
```

**Autorreflexão** (até 2 rodadas): o plano respeita as deliberações da Etapa 1 e a estrutura lógica do ato? Se não, ajuste.

Apresente o plano e **siga direto para a Etapa 3**. O plano serve de transparência, não de checkpoint. Só pare se o usuário tiver pedido expressamente para validar o plano antes da redação.

## Etapa 3 — Redação

1. Leia [estilo das minutas judiciais](minutas-estilo.md) e o template da skill do ato.
2. Siga o template e use o plano como guia de cada parágrafo, sem citá-lo.
3. Distinga alegação de prova (`minutas-estilo.md` § Prova e alegação).
4. **DELIBERAÇÃO JUDICIAL** e **PROVIDÊNCIAS DE IMPULSO PROCESSUAL** → `$minutar-dispositivo`, quando o ato ou o usuário as pedir.
5. Nas providências, não repita deliberação de decisão anterior. Se ela ainda não foi cumprida, mencione-a só nas providências de impulso.
6. Entregue em prosa corrida, pronta para a minuta, sem numeração de parágrafos (não transporte os números do plano da Etapa 2 para o texto final) e sem marcações de template, comentários ou instruções.
7. Execute a conferência final de `minutas-estilo.md` e a validação obrigatória de conformidade (`minutar-completa/references/validacao-conformidade.md`).

## Regras comuns de conteúdo

- Não abra tópico autônomo (ex.: gratuidade da justiça) sem pedido ou controvérsia concreta pendente.
- Questão meramente cadastral ou de secretaria, sem controvérsia jurídica, vai direto para o dispositivo ou as providências, sem tópico próprio nem menção no resumo inicial.
- Com tópicos próprios, dispense o parágrafo inicial que só enumera os títulos que vêm a seguir.
- Questões prefaciais ou processuais condicionantes vêm antes das demais.
