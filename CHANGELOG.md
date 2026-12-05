# Changelog

Todas as mudanças relevantes deste projeto são documentadas neste arquivo.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o versionamento segue [SemVer](https://semver.org/lang/pt-BR/).

## [0.7.0] - 2026-12-05

### Adicionado

- **Novas skills (catálogo expandido de 20 para 22 skills):**
  - `esp-improbidade`: análise jurídica especializada em ações de improbidade administrativa (Lei nº 8.429/1992 com redação da Lei nº 14.230/2021), cobrindo tipicidade (arts. 9º, 10 e 11), dolo específico, sanções, indisponibilidade de bens (art. 16), ANPC, prescrição, Tema 1.199/STF e ADI 7.236, acompanhada de quatro referências técnicas empacotadas.
  - `prazo-processual`: cálculo determinístico de termo inicial, trilha dia a dia e vencimento de prazos processuais (correio, oficial de justiça, ato direto, intimação eletrônica, edital, carta e DJEN) em dias úteis ou corridos, com motor próprio (`calcular_prazo.py`), tabelas de feriados nacionais e forenses federais previstos em lei (2026 e 2027) e suporte a feriados locais via `--feriado-extra` e `--feriados-locais`.
- **Tronco comum das minutas e revisão de acurácia:**
  - `references/minutas-fluxo.md` e `references/minutas-estilo.md` como fontes únicas de fluxo e estilo compartilhadas por todas as skills `minutar-*`.
  - Protocolo `skills/minutar-completa/references/revisao-acuracia.md` para conferência factual, aritmética, normativa, de Ids. e de coerência interna antes da entrega da minuta completa.
- **Novos motores e recursos nas skills existentes:**
  - `scripts/pdf_ocr/`: módulo comum autocontido de extração e OCR de PDFs (endireitamento por OSD, cascata de qualidade e cache em diretório temporário).
  - `esp-contadoria-judicial`: Manual de Cálculos da Justiça Federal **2026** (Resolução CJF nº 990/2026) e motor unificado (`contadoria.py`) com liquidação por período (itens 4.2 e 4.3), taxa legal (Lei nº 14.905/2024), honorários escalonados (art. 85, §§ 3º e 5º, CPC), consulta ao SGS com modo offline (`--salvar-indices`/`--indices`) e `selftest` automatizado.
  - `esp-previdenciario`: geração opcional de planilha previdenciária `.xlsx` com fórmulas vivas, 15 linhas manuais e projeção de aposentadoria especial / ADI 6309 (`gerar_planilha_cnis.py`), conversão opcional para PDF judicial via LibreOffice (`pdf_judicial.py`) e extração aprimorada de PDFs escaneados via `pdf_ocr`.
  - `esp-direito-sanitario`: roteiro de dossiê técnico-científico de medicamentos (`references/dossie-medicamento.md`) e motor determinístico de triagem (`triagem_medicamento.py` — Anvisa, CMED/PMVG, Conitec/RENAME/PCDT e e-NatJus, com degradação explícita em ambiente offline).
  - `auditar-prompt-injection`: guia de vetores e falsos positivos (`references/vetores.md`) e varredor estrutural de PDFs e textos (`varrer_injecao.py` — texto oculto/render mode 3, opacidade zero, fonte <3pt, `/JS`, `/OpenAction`, anexos, anotações e camada OCR).
  - `indexar-pdf`: extrator especializado de PDFs exportados do PJe (`extrair_pje.py`) com detecção de manuscrito como roteador para visão (`references/HANDWRITING_DETECTION.md`), verificador linguístico com reinserção segura por offset (`verificar` / `aplicar`), guia de diagnóstico (`references/troubleshooting.md`) e protocolo de revisão em dois níveis para peças OCRizadas.
- **Testes automatizados:** nova suíte `tests/test_novos_motores.py` cobrindo os motores de contadoria (Manual CJF 2026), prazos processuais, varredura de prompt injection e triagem sanitária offline (76 testes passando).

### Alterado

- **Fluxo das skills `minutar-*`:** consolidado o **checkpoint único obrigatório** na Etapa 1 (análise); o plano da Etapa 2 passa a ser exibido por transparência e segue direto para a redação, salvo pedido expresso de validação prévia.
- **Regras de estilo (`references/minutas-estilo.md` e `revisar-texto`):** incorporadas vedações explícitas a períodos curtos justapostos sem conectivos, resultado antecipado antes da análise, frases-tópico metadiscursivas ou de descarte prévio e contradições internas, além de reforço da separação entre alegação em petição e prova.
- **Notas de conteúdo em minutas:** atualizadas orientações práticas em `minutar-sentenca` (custas de conselhos profissionais e honorários por faixa/apreciação equitativa genérica), `minutar-tutela` (JEF, segredo de justiça em saúde, centro de conciliação e integração com `esp-improbidade`) e `minutar-interlocutoria` (limites em atos executivos, CNIB/imóveis, honorários incidentais e cumprimento de sentença).
- **Documentação e catálogo:** atualizados `plugin.json` (`0.7.0`), `README.md`, `skills/ajuda/SKILL.md` e o pacote distribuível `dist/gabju.zip`.

### Removido

- Wiki antiga do Manual de Cálculos da Justiça Federal **2025** (`references/manual-de-calculos-2025/`) e scripts fragmentados em `skills/esp-contadoria-judicial/scripts/rotinas/`, substituídos pelo Manual 2026 e pelo motor unificado `contadoria.py`.
- Cópias duplicadas de arquivos de estilo em `minutar-despacho`, `minutar-interlocutoria`, `minutar-saneamento`, `minutar-sentenca` e `minutar-tutela`, substituídas pela fonte única `references/minutas-estilo.md`.

### Segurança e validação

- Endurecido `scripts/validate_plugin.py` para detectar e bloquear automaticamente dependências de ambiente local, referências a pipelines externos e dados institucionais específicos.
- Sanitizada referência regional indevida anteriormente presente em `skills/minutar-sentenca/SKILL.md`.

## [0.6.0] - 2026-10-13

- Versão base do plugin `gabju` (Agent Plugins 1.0, extensão `com.openai`) com 20 skills autocontidas para leitura/indexação de PDFs, auditoria de prompt injection, sumarização, análise de controvérsias e provas, elaboração de minutas judiciais, revisão textual, validação de citações e especialistas em contadoria judicial (Manual CJF 2025), direito previdenciário e direito sanitário.
