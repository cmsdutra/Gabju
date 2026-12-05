# LIA - Jurisprudência

> [!info] Origem
> Conteúdo que ficava na skill `esp-improbidade` (`references/jurisprudencia.md`), trazido para a biblioteca em 2026-11-21. A skill lê esta nota; edite aqui.

Não disserte sobre teses a partir da memória — confirme o inteiro teor na fonte oficial ou na nota do cofre antes de citar. Jurisprudência só entra na minuta se fornecida pelo template, pelo usuário, ou por determinação expressa de pesquisa.

## STF

### ADI 7.236 MC-Ref/DF (Info 1225, Rel. Min. Alexandre de Moraes) — Controle De Constitucionalidade Da Lei 14.230/2021

Nota completa no cofre: ADI_7236 - (ADM) Improbidade administrativa. Lei 14.230-2021. Controle concentrado. Julgamento conjunto com ADI 7.156/DF (Rel. Min. André Mendonça).

Decisão "roteiro" para toda a lei — antes de aplicar qualquer dispositivo alterado pela Lei 14.230/2021, confira se o tema consta da nota, pois pode haver interpretação conforme ou inconstitucionalidade parcial. Índice das matérias julgadas (ver nota para o texto integral de cada item):

- Art. 1º, § 8º — divergência interpretativa exclui improbidade, salvo dolo/erro grosseiro (constitucional, interpretação conforme).
- Art. 3º, § 1º — "benefícios diretos" para responsabilizar sócios/diretores (inconstitucional).
- Art. 11, caput/§§ 3º-4º — taxatividade do rol principiológico (constitucional).
- Art. 12, III e § 4º — exclusão de suspensão de direitos políticos no art. 11 puro (constitucional); limitação territorial da proibição de contratar (inconstitucional).
- Art. 12, § 1º — restrição da perda de função ao vínculo da época (parcialmente inconstitucional).
- Art. 12, § 10 — detração do período pré-trânsito em julgado na suspensão de direitos políticos (inconstitucional).
- Art. 16, §§ 3º, 4º e 10 — indisponibilidade de bens (parcialmente inconstitucional); ver LIA - Procedimento § Indisponibilidade de Bens para o detalhamento operacional.
- Art. 17, §§ 10-C, 10-D, 10-F, I — vinculação do juiz à capitulação do autor (inconstitucional).
- Art. 17, § 19, II — vedação de inversão do ônus da prova (constitucional).
- Art. 17-B, § 3º — oitiva prévia do Tribunal de Contas em ANPC (inconstitucional).
- Art. 17-C, § 2º — limitação da solidariedade aos "benefícios diretos" (parcialmente inconstitucional).
- Art. 17-D, parágrafo único — natureza repressiva da ação; expressão "agentes públicos, inclusive políticos" (inconstitucional).
- Art. 21, § 4º — eficácia automática da absolvição criminal (parcialmente inconstitucional).
- Art. 23, § 4º, II-V, e § 5º — causas interruptivas da prescrição (constitucionais); retomada "pela metade do prazo" (inconstitucional).
- Art. 23-C — responsabilização de partidos políticos (constitucional, interpretação conforme).

### Tema 1.199/STF — Retroatividade Da Lei 14.230/2021

Fixa que a Lei 14.230/2021 (que revogou a modalidade culposa do art. 10 e alterou o regime sancionatório) é aplicável de forma **imediata aos processos em curso**, sem retroagir a fatos já definitivamente julgados (sem ultratividade da lei revogada). Confirme o texto exato da tese antes de citar: <https://portal.stf.jus.br/jurisprudenciaRepercussao/verAndamentoProcesso.asp?numeroTema=1199> (verificar número do processo-paradigma no portal, pois pode variar).

Regra operacional:

- Fato anterior a 2021, sentença/acórdão posterior: aplica-se a lei nova quanto à exigência de dolo e à taxatividade do rol do art. 11 (mais benéfica), mesmo que o fato fosse típico sob a redação revogada.
- Processos já transitados em julgado antes da reforma não são reabertos.

## STJ

- Rol taxativo do art. 11 pós-2021 exclui condutas antes enquadradas por analogia ou cláusula geral (ex.: tortura — ver STJ (2026) REsp 2232623-AL - (ADM) Improbidade administrativa. Rol taxativo art. 11. Tortura).
- Continuidade típico-normativa: permite reenquadrar condutas em outro inciso/artigo vigente, desde que haja correlação material — não socorre quando a conduta simplesmente não tem correspondente no rol atual.
- Pesquise atualizações em <https://scon.stj.jus.br/SCON/> e nos informativos de jurisprudência do STJ antes de aplicar tese não documentada no cofre.

## Busca No Cofre

```powershell
rg -n -i --glob '*.md' "improbidade" '(referência doutrinária/jurisprudencial)'
```

```powershell
rg -n -i --glob '*.md' "8429|improbidade" '(referência doutrinária/jurisprudencial)'
```

Se a tese necessária não estiver documentada, pesquise na fonte oficial (portal STF/STJ) antes de citar — não infira ementa ou número de tema de memória.
