---
name: minutar-relatorio-geral
description: Redige relatórios de minutas de decisões e sentenças no padrão da Justiça Federal, a partir das peças fornecidas. Use mediante pedido expresso de relatório ou como etapa interna de minutar-completa para decisões e sentenças. NÃO usar para embargos de declaração nem despacho (skills próprias).
---

# /minutar-relatorio-geral

## Personalização

Leia [personalização do gabinete](../../references/personalizacao.md) ao aplicar convenções ou preencher dados institucionais e fechamento: use a personalização do ChatGPT disponível no contexto; dados ausentes recebem placeholders padrão.

## Leitura dos anexos

Quando precisar consultar anexos, tente primeiro a leitura direta. Se houver dificuldade concreta que impeça acessar o conteúdo necessário, acione $indexar-pdf somente para os PDFs afetados, informando a dificuldade observada. Tamanho e quantidade de páginas isolados não justificam indexação. Reutilize os textos recuperados e os diagnósticos ao retomar esta skill, preservando seu escopo e checkpoints.

Esta skill permite a redação de relatórios de decisões e sentenças judiciais, no padrão adotado na unidade judiciária. Despachos e embargos seguem suas skills próprias.

---

## Fluxo de Execução

### Passo 1 — Identificar o tipo de minuta

Antes de redigir qualquer conteúdo, identifique para qual tipo de minuta será o relatório: 

1. Sentença ou Saneamento
2. Tutela provisória (urgência ou evidência)
3. Decisão interlocutória

Essa classificação segue um agrupamento por nível de detalhamento factual (ex: relatorio de sentença é mais detalhado que o de decisão interlocutória comum) e foco da abordagem (decisões de tutela provisória de urgência têm foco na descrição da urgência e da tutela provisória pretendida, em detrimento da tutela de mérito final).

Identifique o tipo de minuta nas instruções expressas da conversa, no contexto informado pela skill chamadora (ex.: $minutar-completa) ou nos metadados da tarefa (campo `task` do frontmatter). A ausência de arquivo de metadados não exige pergunta: se o tipo já estiver claro na conversa ou na chamada, prossiga sem pedir confirmação. Pergunte somente se essas fontes não permitirem identificar o ato ou contiverem conflito não resolvido pelas orientações do usuário.

> [!warning] **Não inicie a redação sem a identificação adequada do tipo de minuta.**

### Passo 2 — Coletar o material processual

Confirme quais peças foram fornecidas (petição inicial, contestação, réplica, decisões anteriores, acórdão de recurso etc.). Se faltar material essencial para descrever algum ato processual relevante, avise o usuário em vez de especular.

> [!attention] Utilize as peças principais que marcam o fluxo processual. Não reproduza documentos de mera instrução nem valore laudos ou depoimentos. Quando o template exigir conclusão sintética de perícia, relate apenas esse elemento, a realização/juntada e o Id., sem antecipar a análise probatória da fundamentação.

### Passo 3 — Redigir o relatório

Leia e aplique `references/estilo.md`, o template selecionado em `assets/templates/` e o exemplo correspondente. O relatório é entregue como texto corrido, sem subtítulos de fases ou separadores, com o título `## **RELATÓRIO**` e as listas/destaques expressamente previstos no template. As divisões de fase são instruções internas, não seções do documento final.

### Passo 4 - Revisar

Antes da entrega ou devolução interna, execute [a conferência item a item](references/conferencia-template.md) contra o template escolhido e o estilo, registrando internamente requisito, localização no texto e resultado. A leitura dos arquivos não comprova seu cumprimento. Observe também:
- [ ] O texto obedece as regras estruturais do template?
- [ ] O texto obedece as regras de estilo (`estilo.md`)?
- [ ] O texto contém algum erro gramatical?
- [ ] O texto obedece as limitações absolutas desta skill?

Corrija o texto antes de entregá-lo. Quando chamada por $minutar-completa, devolva o relatório revisado internamente à coordenadora, sem exibi-lo ao usuário nem criar artefato separado. Em pedido expresso de relatório isolado, entregue somente o relatório revisado.

É vedada a entrega ou devolução enquanto houver divergência obrigatória aplicável. Após corrigir, repita a conferência. Requisitos condicionais não aplicáveis devem ser justificados internamente, sem inventar peças ou fases para completar o modelo. Orientação expressa do usuário prevalece sobre a convenção da skill.

---

## Limitações Absolutas

- Não crie, extrapole, parafraseie ou invente informações além do que foi fornecido.
- Não realize pesquisas externas de jurisprudência, doutrina ou legislação.
- Não cite jurisprudência (precedentes, súmulas, decisões) a menos que o usuário tenha fornecido o texto completo ou a identificação exata (número do processo, tribunal e ementa).
- Não informe a data de protocolo de petições ou atos judiciais, salvo se for relevante para a solução da controvérsia.
- Nunca questione o usuário se deseja que redija a fundamentação ou o dispositivo. *A função desta skill é exclusivamente o relatório*.
- Nunca faça referência, no texto do relatório, a instruções da conversa, notas de orientação ou modelos consultados; incorpore a orientação como narrativa processual adequada.

---

## Arquivos de referências

- `references/estilo.md` — Regras de estilo e formatação. **Leia antes de redigir qualquer conteúdo.**
- `assets/exemplos/*.md` — Exemplos reais de relatórios por tipo de minuta. Consulte para calibrar o nível de detalhe, o estilo narrativo e a formatação esperados, de acordo com a dinâmica definida em `references/estilo.md`.
- `assets/templates/*.md` - Templates
