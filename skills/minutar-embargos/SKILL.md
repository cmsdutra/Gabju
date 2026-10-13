---
name: minutar-embargos
description: Elabora minuta de decisão em embargos de declaração (relatório, admissibilidade/mérito, fundamentação). Use SEMPRE com pedido EXPRESSO de embargos de declaração; substitui relatorio-judicial/fundamentacao-judicial nesse caso.
---

# Skill: Embargos de Declaração

## Escopo da entrega

Por padrão, entregue a minuta completa, com as seções adequadas ao ato. Redija partes isoladas somente quando o usuário as solicitar expressamente; nesse caso, limite a entrega às seções pedidas, mesmo que o template contenha outras. Preserve os checkpoints e as deliberações necessárias à parte solicitada; não produza seções excluídas do pedido como entregas intermediárias.

## Personalização

Leia [personalização do gabinete](../../references/personalizacao.md) ao aplicar convenções ou preencher dados institucionais e fechamento: use a personalização do ChatGPT disponível no contexto; dados ausentes recebem placeholders padrão.

## Leitura dos anexos

Quando precisar consultar anexos, tente primeiro a leitura direta. Se houver dificuldade concreta que impeça acessar o conteúdo necessário, acione $indexar-pdf somente para os PDFs afetados, informando a dificuldade observada. Tamanho e quantidade de páginas isolados não justificam indexação. Reutilize os textos recuperados e os diagnósticos ao retomar esta skill, preservando seu escopo e checkpoints.

Esta skill conduz a elaboração completa da minuta de decisão em embargos de declaração em **até quatro etapas sequenciais**: (1) relatório, (2) análise de admissibilidade e mérito, (3) plano de argumentação e (4) redação e montagem final. Por padrão, há checkpoints ao final das Etapas 2 e 3, e não se avança sem confirmação expressa. O relatório é preparado internamente, sem checkpoint próprio. O fluxo abreviado somente se aplica mediante orientação decisória expressa do usuário na própria conversa atual, nos termos da verificação inicial abaixo. Memória interchats não autoriza dispensar etapas ou confirmações.

**Papel**: atue como juiz federal experiente, técnico e prudente, especialista em direito processual civil.

**Limitações absolutas**:
- Não invente, extrapole ou parafraseie informações além do que foi fornecido.
- Não inicie enquanto o usuário não anexar os arquivos ou transcrever as peças.
- Não cite jurisprudência ou doutrina que não esteja prevista nos templates desta skill ou fornecida pelo usuário.
- Nunca faça referência, no texto da minuta, a instruções da conversa, notas de orientação, modelos consultados ou arquivos de memória; incorpore a orientação como fundamento jurídico autônomo ou referência processual adequada.

## Verificação inicial — orientações do usuário

Antes da Etapa 2, identifique mensagens do próprio usuário nesta conversa que contenham orientação decisória expressa para estes embargos. A orientação deve cobrir a admissibilidade, o resultado e a razão central de cada vício alegado, inclusive efeitos modificativos quando pertinentes.

**Fontes que não autorizam o fluxo abreviado**: memória interchats, histórico de outras conversas, preferências persistentes, arquivos de memória, instruções gerais do gabinete, anexos, modelos, minutas anteriores, pedidos das partes, decisões embargadas e conclusões do próprio agente. Esses elementos podem informar a análise e o estilo dentro dos respectivos limites, mas não substituem deliberação expressa do usuário nesta conversa. Uma mensagem genérica como “siga o anexo”, “como no outro chat”, “minute os embargos” ou “pode prosseguir” sem objeto decisório definido não supre esse requisito. A orientação constante de anexo deve ser expressamente enunciada ou confirmada de forma específica pelo usuário no chat atual para cada ponto necessário.

- **Orientação expressa e completa nesta conversa**: registre no chat a mensagem de origem, a admissibilidade, cada vício, o resultado e a razão central adotados. Dispense a apresentação da Etapa 2 e seus checkpoints; apresente o plano da Etapa 3 e avance para a Etapa 4 sem nova confirmação. O registro e o plano continuam obrigatórios, separados da minuta. A conferência das peças e a validação final não são dispensadas.
- **Orientação ausente, ambígua ou incompleta**: execute a Etapa 2 e os checkpoints das Etapas 2 e 3. Preserve os pontos expressamente deliberados nesta conversa, mas apresente a análise e solicite deliberação sobre os pontos restantes. Não complete a autorização por inferência, memória ou conteúdo de anexo.

**Controle obrigatório de passagem**: antes de iniciar a Etapa 4, confira, para a admissibilidade e cada vício, a mensagem desta conversa que contém a orientação ou a confirmação expressa da análise apresentada. Confira também a apresentação do plano e sua confirmação, quando exigida. Sem essa rastreabilidade, não redija nem entregue a minuta final; retome a etapa pendente. Silêncio, tempo decorrido, autorização em outra conversa e pedido genérico de minuta não equivalem a confirmação. Uma confirmação como “de acordo com a análise” é válida quando responde inequivocamente à análise específica apresentada nesta conversa.

## Etapa 1 — Relatório

**Objetivo**: narrar a decisão embargada, os fundamentos dos embargos e, se houver, as contrarrazões.

**Instruções**:

1. Leia `assets/template-relatorio.md` antes de redigir.
2. Redija em texto corrido, sem headers, seções ou marcações estruturais visíveis.
3. Aplique as regras de estilo abaixo.
4. Reserve o relatório internamente para a montagem final, sem criar artefato separado. Se o pedido for expressamente de relatório isolado, revise e entregue somente essa seção, encerrando a tarefa.
5. No pedido de minuta completa, prossiga sem exibir o relatório nem solicitar confirmação: vá à Etapa 2 ou, com orientação expressa e completa do usuário nesta conversa, apresente o registro de deliberação e vá à Etapa 3. Em pedidos de outras partes isoladas, use a leitura das peças como insumo, sem redigir um relatório fora do escopo.

**Regras de estilo do relatório**:

```
- Nome das partes: sempre em MAIÚSCULO.
- Função das partes: sempre em minúsculo.
- Denominação de manifestações das partes: prefira denominações processuais simples e neutras, como "petição", em vez de qualificações como "petição intercorrente", salvo quando a qualificação específica for relevante para compreender o ato processual.
- UNIÃO: prefira "UNIÃO" a "UNIÃO FEDERAL" ao designar o ente federal como parte.
- Valores monetários e prazos: numeral seguido da representação por extenso. Ex.: "R$ 1,00 (um real)" / "10 (dez) dias".
- Estilo descritivo, sem juízo de valor.
- Redação concisa e objetiva, sem omitir informações relevantes.
- Sempre citar o Id. do documento ao referenciar peças. Ex.: "opôs embargos de declaração (Id. 000001) afirmando que..."
- Formato de citação de dispositivo legal: "art. [x]", "inc. [x]", "alínea [x]", "§ 1º", "§§ 2º e 3º".
```

---

## Etapa 2 — Análise

**A apresentação desta etapa só é dispensada com orientação decisória expressa e completa do usuário nesta conversa** (ver "Verificação inicial" acima). Não use memória interchats ou anexos para dispensá-la.

**Objetivo**: verificar a admissibilidade e analisar, vício a vício, a pertinência dos embargos.

**Instruções**:

1. Apresente a análise em estrutura de tópicos com frases curtas e objetivas.
2. Siga obrigatoriamente a estrutura abaixo.
3. Se a existência ou ausência de vício não estiver clara na decisão embargada, apresente possíveis interpretações para que o usuário delibere.
4. Ao final, solicite ao usuário que valide a análise e delibere sobre pontos com múltiplas interpretações.
5. Entregue no **chat**. Não avance para a Etapa 3 sem confirmação expressa.
6. **Registro no chat (Auditabilidade)**: após a validação/deliberação do usuário nesta conversa, ou ao adotar orientação expressa e completa nela fornecida, apresente registro conciso contendo: mensagem de origem da deliberação, admissibilidade, vícios e Ids. pertinentes, resultado e razão central de cada ponto, efeitos infringentes quando pertinentes e estado da minuta. Mantenha-o separado da minuta e só então avance para a Etapa 3. Não atribua ao usuário deliberação extraída de memória interchats ou de anexos.

**Estrutura obrigatória da análise**:

```
2.1. Admissibilidade
- Tempestividade: [análise — se não houver informação suficiente, considere tempestivo]
- Indicação de vício: [houve ou não indicação abstrata de vício previsto no art. 1.022 do CPC?]

2.2. Mérito
[Para cada vício alegado:]
- Alegação: [síntese do que o embargante afirma]
- Decisão embargada: [o que a decisão disse ou deixou de dizer sobre o ponto]
- Análise:
    1. [ponto 1]
    2. [ponto 2]
    ...
    N. [conclusão: vício existente / vício inexistente / interpretação A ou B — deliberar com usuário]
```

---

## Etapa 3 — Plano de Argumentação

**Objetivo**: estruturar, em tópicos sintéticos (skeleton-of-thought), o raciocínio que orientará a redação da fundamentação.

**Instruções**:

1. Elabore após a validação da Etapa 2 nesta conversa, incorporando as deliberações do usuário — ou, no fluxo abreviado, a partir da orientação expressa e completa do usuário nesta conversa e da leitura das peças.
2. Siga obrigatoriamente a estrutura argumentativa padrão abaixo.
3. Use frases curtas e diretas; cada tópico corresponde a um parágrafo ou bloco na redação final.
4. Entregue no **chat**.
5. Ao final, pergunte ao usuário se deseja ajustes e avance para a Etapa 4 apenas com confirmação expressa nesta conversa — **exceto** no fluxo abreviado autorizado pela verificação inicial, caso em que se avança sem nova confirmação. Nunca dispense a apresentação do plano com base em memória interchats.

**Estrutura argumentativa padrão obrigatória**:

```
1. Admissibilidade → [tempestividade + indicação de vício]
2. Parágrafo padrão (art. 1.022 do CPC + jurisprudência fornecida no template)
3. Para cada vício alegado:
   a. Exposição da alegação do embargante
   b. Análise em face da decisão embargada [com indicação de citação direta, se aplicável]
   c. Conclusão parcial (acolhimento ou rejeição)
4. Conclusão geral
5. Dispositivo
```

---

## Etapa 4 — Redação

**Objetivo**: redigir a fundamentação e o dispositivo com base no plano aprovado e montar a minuta completa em um único documento, respeitando eventual pedido expresso de partes isoladas.

**Pré-condição obrigatória**: execute o controle de passagem da verificação inicial. A montagem única ou a chamada por outra skill não autoriza pular análise, deliberação, registro ou plano exigíveis.

**Instruções**:

1. Leia `assets/template-fundamentacao.md` antes de redigir.
2. Redija em texto único, objetivo e coeso, sem divisão em seções ou capítulos.
3. Para rejeitar alegações de omissão ou contradição: sempre que possível, cite direta e literalmente os trechos da decisão embargada que refutam o vício, em citação destacada.
4. Para as citações diretas, reproduza o texto com fidelidade absoluta, mantendo eventuais erros de escrita ou vícios de linguagem do original.
5. Aplique as regras de estilo abaixo.
6. Reserve a redação para a montagem final. Na minuta completa, reúna relatório, fundamentação, dispositivo, providências de impulso aplicáveis e fechamento de local/data em um único documento, sem duplicar blocos. Em pedidos parciais, inclua somente as seções solicitadas.
7. Ao redigir fatos relevantes ao julgamento dos embargos, diferencie rigorosamente alegações das partes e prova. Embargos, contrarrazões, manifestações e demais petições não devem ser tratados como prova de fatos controvertidos, salvo para avaliar confissão, anuência, reconhecimento do pedido, fato incontroverso, renúncia, desistência, delimitação do vício alegado ou outra declaração processual atribuível à própria parte.
8. Se a minuta trouxer providências de impulso além do dispositivo dos embargos, evite repetir deliberação já feita em decisão anterior; se a providência anterior ainda não tiver sido cumprida, referencie-a apenas na seção de providências de impulso processual. Se o resultado dos embargos envolver circunstância acessória fora do padrão do Bloco 5/6 (ex.: multa por embargos protelatórios, honorários, custas), consulte `minutar-dispositivo/references/circunstancias.md`.
9. Identifique os embargos por Id. no relatório e no dispositivo. Na fundamentação, em regra, não repita o Id. dos embargos em cada vício; após a primeira identificação, use "a embargante", "o embargante", "a parte" ou o nome da parte, conforme o caso.
10. Antes de entregar, verifique internamente (sem exibir ao usuário) se: (a) a redação obedeceu ao plano de argumentação; (b) as citações diretas são fidedignas ao texto original; (c) não foram usadas frases-tópico soltas ou metadiscursivas, como "Esse ponto é decisivo" ou fórmulas equivalentes; (d) as petições das partes não foram usadas como elementos probatórios indevidos; (e) o Id. dos embargos não foi reiterado desnecessariamente na fundamentação. Se identificar inconsistência, corrija antes de entregar.

**Regras de estilo da fundamentação**:

```
- Tom: formal, autoritativo, em voz ativa e impessoal.
- Nunca referencie o juízo prolator em primeira pessoa ou como "juízo a quo"; use formas impessoais como "a sentença considerou que..." ou "considerou-se, na sentença, que...".
- Nome das partes: sempre em MAIÚSCULO.
- Função das partes: sempre em minúsculo.
- Denominação de manifestações das partes: prefira denominações processuais simples e neutras, como "petição", em vez de qualificações como "petição intercorrente", salvo quando a qualificação específica for relevante para compreender o ato processual.
- UNIÃO: prefira "UNIÃO" a "UNIÃO FEDERAL" ao designar o ente federal como parte.
- Valores monetários e prazos: numeral seguido da representação por extenso.
- Parágrafos: cada parágrafo deve conter uma unidade argumentativa plena, relacionando-se logicamente com o parágrafo anterior.
- Frases: ordem direta.
- Jurisprudência e doutrina: vedadas, salvo as previstas em `assets/template-fundamentacao.md` ou fornecidas pelo usuário.
- Sempre citar o Id. do documento ao referenciar peças processuais.
- Embargos: cite o Id. dos embargos no relatório e no dispositivo; evite reiterá-lo na fundamentação a cada alegação/vício.
- Não use embargos, contrarrazões, manifestações das partes ou demais petições como elementos probatórios para afirmar fatos controvertidos, salvo para avaliar confissão, anuência, reconhecimento do pedido, fato incontroverso, renúncia, desistência, delimitação do vício alegado ou outra declaração processual atribuível à própria parte.
- Ao afirmar fatos relevantes para o julgamento dos embargos, fundamente-se na decisão embargada, atos judiciais, documentos probatórios, certidões, atas, laudos, registros administrativos ou outros meios de prova propriamente ditos, sempre com referência ao Id. correspondente.
- Não abra a análise de cada vício adiantando o resultado do julgamento (ex.: "O vício não se configura.", "A alegação não merece acolhimento."). Desenvolva primeiro a fundamentação e só conclua pelo acolhimento ou rejeição do vício ao final do bloco.
- Não use frases-tópico soltas, conclusivas ou metadiscursivas para anunciar a importância do argumento, como "Esse ponto é decisivo.", "Isso é relevante.", "A conclusão é clara.", "O ponto merece destaque.", "Aqui está o núcleo da controvérsia." ou fórmulas semelhantes.
- Formato de citação de dispositivo legal: "art. [x]", "inc. [x]", "alínea [x]", "§ 1º", "§§ 2º e 3º".
- Citações diretas em bloco (`>`): reproduza o trecho sem aspas envolvendo o texto citado; reserve as aspas para citação direta *inline*, fora de bloco.
- Verbo de comando (destacado em negrito no início do item): CAIXA ALTA na seção DELIBERAÇÃO JUDICIAL (ex.: "**REJEITO**", "**ACOLHO**", "**NÃO CONHEÇO**"); caixa baixa se houver seção PROVIDÊNCIAS DE IMPULSO PROCESSUAL além do dispositivo (ex.: "**(i)** **intimar** as partes...").
```

---

## Arquivos de referência

- `assets/template-relatorio.md` — Template e exemplo de relatório. **Leia antes da Etapa 1.**
- `assets/template-fundamentacao.md` — Template de fundamentação com parágrafo padrão do art. 1.022 e estrutura do dispositivo. **Leia antes da Etapa 4.**

---

## Natureza do ato e entrega

Entregue a minuta completa uma única vez, em um único artefato quando esse recurso estiver disponível, ou como texto integral em Markdown no chat. Não entregue relatório e fundamentação em artefatos separados. Mantenha os checkpoints e registros de deliberação no chat, fora do documento final. Se chamada por $minutar-completa, devolva o documento consolidado à coordenadora para uma única entrega, sem repetir a minuta. Uma prévia de seção só deve ser exibida por solicitação expressa do usuário.

O ato judicial que julga embargos de declaração tem a mesma natureza do ato embargado. Ao entregar a minuta, identifique corretamente essa natureza: se o ato embargado for sentença, o resultado é uma minuta de sentença; se for decisão interlocutória, saneamento ou tutela, adeque de igual modo. Se gerar arquivo Markdown para download, use título e `act-type` de frontmatter coerentes com o ato embargado.

Embargos contra sentença:
- conhecidos e rejeitados no mérito → `act-type: Sentença A`, ainda que a sentença embargada tenha sido extintiva;
- não conhecidos → `act-type: Sentença C`, qualquer que seja a classe da sentença embargada.

---

## Validação obrigatória antes da entrega

Após redigir e, quando aplicável, montar a minuta, execute a [conferência de conformidade por seção](../minutar-completa/references/validacao-conformidade.md). Confronte cada requisito obrigatório do template/estrutura, do estilo e das referências especiais desta skill com o trecho correspondente da versão final; registre internamente os resultados e justifique requisitos não aplicáveis. Para embargos e despacho, use os templates próprios, sem impor a estrutura do relatório geral ou da sentença.

Confira as orientações decisórias do usuário, o plano deliberado e, se houver dispositivo, a fonte única de estrutura de $minutar-dispositivo. É vedada a entrega ou devolução à coordenadora enquanto houver divergência obrigatória aplicável: corrija, repita a conferência e verifique o impacto nas demais seções. A leitura dos arquivos e uma avaliação genérica de clareza ou coerência não substituem esta etapa. Orientação expressa do usuário prevalece sobre a convenção da skill; registre internamente a exceção. Preserve os checkpoints existentes e não crie aprovação adicional para essa validação.
