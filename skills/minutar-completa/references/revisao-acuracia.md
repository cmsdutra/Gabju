# Revisão de Acurácia — protocolo de conferência factual e normativa

Etapa executada sobre a minuta montada, antes da entrega final em `$minutar-completa`. Trate **toda afirmação da minuta como hipótese a confirmar nas fontes originais** — releia as peças anexadas em vez de confiar na memória da redação.

## Escopo

- Verifique **acurácia factual, aritmética, normativa e de coerência interna**, não estilo nem mérito da deliberação. Divergência de mérito só entra se decorrer de fato, Id. ou norma incorretos.
- Corrija automaticamente as divergências **objetivas** antes de entregar a minuta.
- Divergências de **julgamento** não devem ser aplicadas unilateralmente: sinalize-as ao usuário numa nota breve ao entregar a minuta.

## Fontes de confronto

1. **Minuta montada** (ler inteira).
2. **Orientações do usuário** na conversa ou em anexo (prevalecem sobre peças quando indicarem dado expressamente — ex.: Id. ou valor fornecido pelo usuário).
3. **Peças anexadas** (e, se houver indexação prévia, `index.json` + `textos/*.md` ou `texts/*.txt`). Havendo página sinalizada como ilegível ou pendente de visão, confirme a imagem/página antes de concluir sobre dado dela; se inacessível, marque como **não verificado**.
4. **Legislação** (quando citada):
   - Confira a redação **vigente** em fonte oficial (como o portal do Planalto) se houver acesso à rede ou se o diploma tiver sido anexado;
   - Sem acesso à fonte oficial, nunca confirme redação de memória — marque como **não verificado (fonte indisponível)**.

## Checagens obrigatórias

| Item | O que confirmar |
|---|---|
| **Fatos** | Nomes, qualificação (CPF/CNPJ/OAB), datas, períodos, competências, valores, percentuais, data-base e resultados de atos — cada um contra a peça-fonte |
| **Aritmética** | Somas, percentuais, conversões em salários mínimos, limites RPV/precatório → recalcular via Python quando disponível, nunca de cabeça |
| **Extenso** | Valor monetário ou prazo por extenso corresponde exatamente ao numeral |
| **Ids.** | (i) Id. citado existe nas peças (ou é citado dentro de peça/decisão dos autos); (ii) conteúdo atribuído ao Id. é o daquela peça; (iii) ato relevante mencionado sem Id. (exceto inicial/contestação/réplica); (iv) Id. digitado errado nas próprias peças das partes, se a minuta o reproduziu |
| **Atribuição** | Alegação de parte não apresentada como fato provado; ato atribuído ao autor/órgão correto (qual decisão separou, fixou ou determinou o quê) |
| **Dispositivos legais** | Diploma, número, artigo, §, inciso e alínea existem; conteúdo parafraseado corresponde ao texto vigente; termo técnico da norma (ex.: "alimentícia" × "alimentar") |
| **Jurisprudência** | Citada só se fornecida por usuário, template ou modelo homologado; conferir identificação exata com a fonte fornecida; sem fonte → remover ou sinalizar |
| **Coerência interna** | Relatório × fundamentação × dispositivo × providências: mesmos valores, Ids., prazos, beneficiários e remissões internas ("item b") existentes |

## Classificação dos achados

- **objetiva** = erro verificável com correção única (valor, Id., artigo, nome, data, extenso, termo da norma) → **corrigir na minuta** antes de entregar e registrar resumidamente na nota de entrega, se relevante.
- **julgamento** = exige decisão do usuário (enquadramento jurídico, omissão aparente de questão, redação vigente que afeta tese) → **não alterar sozinho**; listar ao usuário em nota breve após a minuta.
- **não verificado** = item cuja fonte não estava acessível (página ilegível ou legislação sem acesso oficial) → informar o motivo na nota de entrega.
