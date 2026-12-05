---
name: prazo-processual
description: Calcula termo inicial, trilha dia a dia e vencimento de prazo processual (citação ou intimação por correio, oficial, meio eletrônico, DJEN, edital, carta) com dias úteis/corridos e feriados nacionais/federais. Use para calcular, conferir ou verificar tempestividade de prazo processual.
---

# /prazo-processual

Cálculo de prazo processual é aritmética + regra legal fixa (CPC arts. 219, 224 e 231; Lei 11.419/2006; Res. CNJ 455/2022) cruzada com calendário forense — **sempre via script**, nunca contando dias manualmente ou de memória.

## Fluxo obrigatório

1. **Reúna os dados do marco**: tipo de comunicação (`correio`, `oficial-justica`, `ato-direto`, `eletronica`, `edital`, `carta`, `djen`) + a data específica que ele exige (juntada do AR, juntada do mandado, envio da intimação eletrônica, disponibilização no DJEN etc. — ver tabela em [regras de contagem](references/regras-contagem.md) § 1). Dado ausente → **pergunte ao usuário**; nunca presuma ou estime a partir do protocolo.
2. Para `eletronica`: pergunte também se houve consulta efetiva e em que data (`--data-consulta`); sem consulta, o script aplica a intimação automática no 10º dia corrido.
3. **Resolva `--contagem` (`uteis`|`corridos`) e prazo em dobro**: dobre `--dias` antes de chamar o script quando aplicável (Fazenda Pública, Defensoria etc.). Consulte [regras de contagem](references/regras-contagem.md) §§ 4-5 sempre que o rito ou a parte não forem o caso comum (dias úteis, sem dobro). Dúvida → pergunte ao usuário.
4. **Feriados locais/suspensões do tribunal**: as tabelas empacotadas em `references/feriados/` cobrem apenas **feriados nacionais e forenses federais previstos em lei** (Lei 5.010/1966, Lei 10.607/2002, Lei 6.802/1980, Lei 14.759/2023, recesso do CPC art. 220). Se o usuário informar feriado estadual, municipal ou suspensão local, passe-o via `--feriado-extra YYYY-MM-DD[=Nome]` (repetível) ou `--feriados-locais <arquivo.json>`.
5. **Execute o script determinístico** ([calcular_prazo.py](scripts/calcular_prazo.py), apenas stdlib do Python 3.10+):
   ```text
   python3 skills/prazo-processual/scripts/calcular_prazo.py --marco-tipo <tipo> --data-marco YYYY-MM-DD [--data-consulta YYYY-MM-DD] [--base-legal lei-11419|cnj-455] --dias N --contagem uteis|corridos [--feriado-extra YYYY-MM-DD=Nome] [--feriados-locais <arquivo.json>]
   ```
   Se o prazo atravessar ano sem tabela em `references/feriados/`, o script retorna erro explícito em vez de presumir dias úteis.
6. **Apresente o resultado** citando o termo inicial, o vencimento, os dias não úteis relevantes e os fundamentos legais retornados pelo JSON. Feche sempre com o aviso de que se trata de apoio computacional baseado em feriados nacionais/federais, não dispensando a conferência de feriados estaduais, municipais, portarias locais do tribunal e atos supervenientes.

## Recursos

- [Regras de contagem](references/regras-contagem.md) — base legal por marco, dias úteis × corridos, prazo em dobro, DJEN e Domicílio Judicial Eletrônico.
- [calcular_prazo.py](scripts/calcular_prazo.py) — motor determinístico de cálculo de prazo.
- `references/feriados/` — tabelas JSON de feriados nacionais e forenses federais (2026 e 2027).
