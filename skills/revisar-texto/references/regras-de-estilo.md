---
created: 2026-10-08
updated: 2026-10-08
ai-agent: "Codex CLI"
---

# Regras de estilo

Convenções para atos judiciais do gabju. Em peças das partes, preserve a voz do autor e aplique apenas as regras compatíveis com o gênero. Dados ausentes exigem alerta; extenso e padronização conservam o valor original.

- **Tom e registro**:
  - formal, autoritativo, impessoal, em voz ativa compatível com a impessoalidade do ato jurisdicional;
  - vedação ao uso de primeira pessoa ("julgo", "entendo", "analiso"), preferindo construções impessoais ("passa-se ao exame", "conclui-se que");
  - ressalva admitida: a fórmula tradicional de transição entre relatório e fundamentação: `"É o relatório. Passo a decidir."`;
  - vedada a referência ao juízo prolator ou singular como "juízo a quo" (usar "a sentença considerou que...", "adotou-se na origem o entendimento...").
- **Grafia de partes e funções**:
  - nomes das partes sempre em CAIXA ALTA, sem negrito: `FULANO DE TAL`, `MARIA DE SOUSA`;
  - funções processuais sempre em caixa baixa: `o autor`, `a ré`, `o embargante`, `a embargada`, `o exequente`, `a executada`, `o impetrante`;
  - preferência pelo papel processual sobre o nome próprio ("A autora alegou..." em vez de "MARIA DE SOUSA alegou..."), reservando o nome apenas quando indispensável para desambiguar litisconsortes no mesmo polo.
- **Padronização de entes públicos**:
  - preferir `UNIÃO` a `UNIÃO FEDERAL`.
- **Valores monetários, percentuais e prazos**:
  - representação por numeral arábico acompanhado do extenso entre parênteses em texto corrido (ex.: `R$ 1.500,00 (mil e quinhentos reais)`, `15 (quinze) dias`, `10% (dez por cento)`);
  - **exceção absoluta**: datas nunca são grafadas por extenso entre parênteses (adotar `10 de outubro de 2026` ou `10/10/2026`, jamais `10 (dez) de outubro...`);
  - valores e percentuais em tabelas ou demonstrativos de cálculo dispensam o extenso para não comprometer a diagramação.
- **Referência a atos e Ids processuais**:
  - indicar o Id. entre parênteses ao mencionar documento ou ato processual: `"(Id. 1234567)"`;
  - omitir o Id. a partir da segunda citação do mesmo documento na peça;
  - **exceção de peças inaugurais**: petição inicial, contestação e réplica não recebem Id., indicando-se apenas a natureza da peça ("em contestação, o réu arguiu...", "na petição inicial, sustentou a autora...").
- **Listas e tópicos estruturados**:
  - ordenação ordinária em algarismos romanos minúsculos entre parênteses: `(i) ...; (ii) ...; (iii) ...`;
  - **exceção no dispositivo**: a seção DELIBERAÇÃO JUDICIAL adota alfabético minúsculo entre parênteses: `(a) ...; (b) ...`.
- **Verbos de comando no dispositivo**:
  - DELIBERAÇÃO JUDICIAL: verbo em negrito e CAIXA ALTA (ex.: `"**(a)** **ACOLHER** o pedido..."`, `"**(b)** **HOMOLOGAR** o acordo..."`);
  - PROVIDÊNCIAS DE IMPULSO PROCESSUAL: verbo em negrito e caixa baixa (ex.: `"**(i)** **intimar** as partes..."`, `"**(ii)** **expedir** requisição..."`);
  - nunca misturar os padrões nem incluir comando do tipo "REJEITO a preliminar" no dispositivo (preliminar rejeitada permanece exclusivamente na fundamentação).
- **Formatação de citações textuais**:
  - preferência por citação indireta (paráfrase argumentativa contextualizada);
  - citação direta longa em bloco (`>`): reproduzir o trecho sem aspas envolvendo o bloco; aspas reservadas à citação direta curta *inline*;
  - no **Relatório**: apenas citação indireta, vedada citação direta em bloco ou *inline*; texto corrido sem subtítulos `##`/`###` e sem negrito interno (itálico restrito a estrangeirismos).
- **Vedações institucionais e construções proibidas** (alinhadas a [estilo das minutas](../../../references/minutas-estilo.md)):
  - nunca citar nem inventar dispositivos de leis ou artigos não verificados;
  - jurisprudência e doutrina apenas quando fornecidas no acervo, template, modelo homologado ou expressamente indicadas pelo usuário;
  - jamais referenciar nos textos judiciais instruções internas, prompts, metadados de sistema ou arquivos do ambiente de trabalho;
  - **petições não são prova**: não apresentar alegação de parte em petição como fato provado;
  - **resultado antes da análise**: não abrir parágrafo ou bloco adiantando a conclusão ("A preliminar não merece acolhimento.", "O vício não se configura."); primeiro a fundamentação, depois a conclusão;
  - **frase-tópico metadiscursiva ou de descarte prévio**: evitar "Esse ponto é decisivo.", "Isso é relevante.", "X não altera essa conclusão, pois...", "O documento não infirma, portanto, as premissas expostas.";
  - **períodos curtos justapostos (encadeamento seco)**: evitar três ou mais frases breves seguidas sem conectivos quando há relação lógica entre elas (unir por coordenação/subordinação explícita);
  - **dois-pontos introduzindo a ideia** ("Sua razão é clara: evitar...") e **contradição interna** ("absolutamente [X]" seguido de exceção);
  - **sem bloco de assinatura**: apontar para supressão qualquer bloco de assinatura, nome/cargo de magistrado(a) ou "(assinado digitalmente)" após a linha de local e data.
