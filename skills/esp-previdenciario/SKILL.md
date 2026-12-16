---
name: esp-previdenciario
description: Analisa CNIS, tempo especial, PPP/LTCAT e requisitos de aposentadoria especial, inclusive os efeitos da ADI 6309; confere tempo, concomitâncias, salários e RMI. Use em demandas previdenciárias que exijam análise jurídica da especialidade ou apuração técnica.
---

# Especialista Previdenciário

## Leitura dos anexos

Quando precisar consultar anexos, tente primeiro a leitura direta. Se houver dificuldade concreta que impeça acessar o conteúdo necessário, acione $indexar-pdf somente para os PDFs afetados, informando a dificuldade observada. Tamanho e quantidade de páginas isolados não justificam indexação. Reutilize os textos recuperados e os diagnósticos ao retomar esta skill, preservando seu escopo e checkpoints.

A recuperação da leitura não substitui a extração canônica de CNIS exigida abaixo para o cálculo.

## Seleção do fluxo

- Para CNIS, totais de contribuição, RMI e transições calculáveis, siga o fluxo de cálculo abaixo.
- Para reconhecimento de tempo especial, exame de PPP/LTCAT, conversão ou aposentadoria especial, leia [references/tempo-especial.md](references/tempo-especial.md) e siga o fluxo jurídico dessa referência. Esse exame pode ser feito sem CNIS; a extração canônica é obrigatória quando houver cálculo baseado nele.
- Quando o pedido reunir os dois objetos, examine primeiro o enquadramento jurídico dos períodos e a admissibilidade da conversão; depois forneça ao calculador apenas os fatores justificados. Períodos controvertidos podem compor cenários separados, identificados como hipóteses.
- Se o usuário mencionar ADI 6039 em matéria de aposentadoria especial, confira a identificação e explique a distinção em relação à ADI 6309. Não atribua efeitos previdenciários à ADI 6039 nem substitua silenciosamente o precedente indicado.

## Fluxo obrigatório de cálculo

1. Confira legibilidade, completude e tipo dos anexos.
2. Execute `scripts/extrair_cnis.py "<extrato.pdf|.txt|.json>" [--out <json>] [--no-cache]` para converter PDF (nativo ou escaneado), TXT (rotulado ou posicional) ou JSON em JSON canônico. Sem Tesseract/OCR disponível, transcreva visualmente para `.txt` ou monte o `.json` canônico e rode o extrator.
3. Os avisos apontam, entre outros, remuneração abaixo do salário mínimo (o OCR pode ter perdido o milhar; a entrada ganha o campo `conferir`) e competências faltando no período do vínculo. Compare `avisos_extracao` e amostras dos vínculos/remunerações com o documento original; corrija o JSON somente com base verificável. Havendo período especial justificado (PPP/LTCAT/orientação), acrescente `"especialidade": [{"inicio": "DD/MM/AAAA", "fim": "DD/MM/AAAA", "fator": 1.4, "atividade_anos": 25, "fundamento": "..."}]` ao vínculo no JSON (após 12/11/2019 o motor aplica fator 1 sem conversão). Recolhimento no plano simplificado (`IREC-MEI`, `IREC-LC123`) já complementado: acrescente `"complementada": true` à remuneração; sem isso, ele conta para idade e carência, mas não para as regras de tempo de contribuição.
4. Obtenha DER, sexo e expectativa de sobrevida quando necessários. Trate parâmetros ausentes como pendências, sem inferência pelo nome.
5. Execute o cálculo determinístico:
   - **Análise em JSON / síntese no chat (sempre disponível, só stdlib):** `scripts/analisar_cnis.py <json> [--der DD/MM/AAAA] [--competencia-mps MM/AAAA] [--sexo M|F] [--expectativa-sobrevida N] [--sem-rmi]`.
   - **Planilha previdenciária completa (`.xlsx`, requer `openpyxl`):** `scripts/gerar_planilha_cnis.py <json> [--der DD/MM/AAAA] [--competencia-mps MM/AAAA] [--out-dir <pasta>] [--ec103-transicao --sexo M|F [--expectativa-sobrevida N]]` — gera abas `Quadro-Resumo` (inclui Aposentadoria Especial / ADI 6309 quando houver `especialidade`), `Tempo de Contribuição` (fórmulas vivas + 15 linhas pré-formatadas para vínculos manuais), `RMI` e `Parâmetros`.
6. Confira totais, sobreposições, indicadores e competências contra o extrato.
7. Apresente no chat uma síntese técnica, distinguindo resultado aritmético de conclusão jurídica.
8. **Entregas opcionais sob pedido expresso:**
   - Relatório técnico em Markdown → `scripts/analisar_cnis.py ... --relatorio --out <arquivo.md>` seguindo `assets/relatorio-tecnico.md`.
   - PDF para juntada a partir da planilha `.xlsx` (requer LibreOffice/`soffice`) → `scripts/pdf_judicial.py "<planilha.xlsx>" [--out <pdf>]`. Nunca gere em sequência automática; informe o bloqueio se `soffice` não estiver disponível.

## Limites

- `.ods` e Google Sheets não estão implementados; informe o bloqueio em vez de tentar gerar.
- O CNIS isolado não comprova atividade especial. Examine os documentos e o regime probatório vigente no período; orientação expressa pode fixar uma premissa de cálculo, mas não substitui prova nem autoriza apresentar hipótese como reconhecimento jurídico.
- O motor calcula fatores informados e projeta datas/transições, mas não decide a especialidade nem substitui o exame jurídico da prova.
- Exponha todas as regras de transição calculáveis, sem eleger automaticamente a mais vantajosa.
- Preserve como pendência qualquer DER, sexo, expectativa de sobrevida, remuneração ou índice ausente/ilegível.
- Destaque indicadores, divergências e fatores desatualizados que dependam de conferência humana.

## Recursos

- `references/tempo-especial.md`: leia para reconhecimento de especialidade, PPP/LTCAT, EPI, conversão, aposentadoria especial ou aplicação da ADI 6309.
- `scripts/extrair_cnis.py`: extração determinística (PDF nativo/escaneado, TXT ou JSON) e normalização; use sempre antes do cálculo, salvo JSON canônico já conferido.
- `scripts/analisar_cnis.py`: cálculo e serialização determinísticos em JSON/Markdown (stdlib); use para síntese rápida ou relatório técnico.
- `scripts/gerar_planilha_cnis.py`: gera a planilha `.xlsx` com fórmulas vivas, regras de transição e projeção de aposentadoria especial (requer `openpyxl`).
- `scripts/pdf_judicial.py`: converte a planilha `.xlsx` em PDF formatado para juntada (opcional, sob pedido expresso; requer LibreOffice).
- `references/regras-calculo.md`: leia ao explicar metodologia, resolver divergência ou avaliar regra de transição.
- `references/mps-indices-spec.md`: leia quando houver RMI, dúvida sobre fatores ou necessidade de atualizar a competência MPS.
- `references/parametros-rgps-spec.md`: leia quando salário mínimo, teto ou avisos de parâmetros afetarem o resultado.
- `assets/relatorio-tecnico.md`: estrutura do relatório solicitado pelo usuário.
