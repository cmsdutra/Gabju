# Validação de conformidade antes da entrega

## Procedimento

Execute uma etapa distinta da redação, sobre o documento já montado. Não é necessário outro agente: é obrigatório um novo confronto com os requisitos, sem presumir conformidade porque o arquivo foi lido ou porque a seção recebeu revisão anterior.

Mantenha registro interno com seção, arquivo de origem, requisito, localização no texto e estado (`conforme`, `não aplicável` com justificativa ou `divergente`). Desdobre cada instrução obrigatória do template e do estilo em item verificável. As listas abaixo são um mínimo, não substituem a leitura dos arquivos. Não exponha esse registro nem o incorpore à minuta, salvo pedido do usuário.

Condições do template somente são aplicáveis se verificadas no caso. Ausência de documento não autoriza inventar fase ou manifestação; registre a lacuna e siga o tratamento previsto pela skill. Orientação expressa do usuário prevalece e deve ser registrada como exceção justificada.

## Controle do fluxo de embargos

Antes de validar a redação de embargos, conferir a execução das etapas: análise e deliberação confirmadas nesta conversa, ou orientação decisória expressa e completa do usuário nela fornecida; registro da origem e do resultado de cada ponto; plano apresentado e confirmado quando exigido. Memória interchats, anexos ou conclusões do agente não substituem essas mensagens. Falta de comprovação impede a entrega e exige retomar a etapa pendente, mesmo que o texto final esteja formalmente correto. Esse registro de deliberação é apresentado no chat conforme a skill de embargos; não se confunde com a lista interna de revisão de conformidade.

## Relatório

- Identificar o ato e conferir o template escolhido: sentença/saneamento, tutela ou interlocutória, conforme o mapa da skill de relatório.
- Confrontar item a item com [a lista do relatório](../../minutar-relatorio-geral/references/conferencia-template.md), com o template efetivamente escolhido e com seu estilo.
- Conferir a separação entre fatos, argumentos jurídicos e pedidos; contestação, réplica, reconvenção e fases processuais, conforme peças disponíveis e condições do template.
- Conferir ordem narrativa, identificadores, formatação, título e encerramento exatos.
- Para embargos e despacho, usar suas regras e templates próprios; não chamar a skill geral de relatório para substituir esses fluxos.

## Fundamentação

- Conferir todos os requisitos do template/estrutura e do estilo da skill responsável pelo ato, inclusive blocos condicionais e fórmulas obrigatórias.
- Conferir correspondência com as orientações decisórias do usuário e com o plano deliberado, preservando os checkpoints próprios.
- Conferir regras especiais e referências materiais efetivamente aplicáveis, sem acrescentar conclusões não deliberadas.
- Conferir enfrentamento dos pedidos, questões condicionantes e provas; separar alegações das partes de fatos comprovados.
- Conferir títulos, níveis, ordem e ausência de instruções, comentários ou tags do modelo na redação.

## Dispositivo e fechamento

Confrontar a versão montada com [a fonte única de estrutura do dispositivo](../../minutar-dispositivo/references/estrutura.md), os catálogos aplicáveis e o resultado deliberado. Verificar separadamente:

- Títulos e ordem das seções, respeitando a exceção de despacho de mero expediente.
- Marcadores e sequência de itens/subitens: alíneas minúsculas na deliberação e romanos minúsculos no impulso, segundo a fonte única.
- Negrito e caixa dos verbos, inclusive a distinção entre comando principal e subordinado.
- Fórmulas de abertura, destinatários, valores, limites, prazos e circunstâncias modificadoras.
- Tratamento de preliminares/prejudiciais conforme o objeto do ato.
- Fórmula final de local/data fora dos itens, sem assinatura nem conteúdo posterior.

## Verificação automatizada complementar

Quando houver execução Python disponível, use [o validador formal](../../../scripts/validar_minuta.py) sobre um arquivo temporário UTF-8 contendo exatamente o texto final, sem mensagens de apresentação:

```text
python scripts/validar_minuta.py minuta.md --escopo completa --ato sentenca
python scripts/validar_minuta.py relatorio.md --escopo relatorio --ato tutela
python scripts/validar_minuta.py dispositivo.md --escopo dispositivo
```

Atos disponíveis: `sentenca`, `saneamento`, `tutela`, `interlocutoria`. O escopo `completa` cobre esses quatro atos; embargos e despacho exigem conferência própria. O validador não examina mérito, prova, estilo narrativo, caixa dos verbos ou todas as condições dos templates. Resultado sem erros formais não certifica conformidade integral. Sem execução disponível, conferir manualmente os mesmos requisitos e não declarar que o programa foi executado.

## Bloqueio e repetição

Qualquer divergência obrigatória impede a entrega. Corrigir, repetir a verificação dos itens afetados e conferir novamente montagem e coerência. Não bloquear por requisito inaplicável nem criar pedido de aprovação adicional. Dados essenciais ausentes seguem as regras de pendência/pergunta da skill responsável; não preencher com informação inventada para satisfazer o template.
