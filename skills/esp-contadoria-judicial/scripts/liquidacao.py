"""Motor de liquidação (cálculo resumido) conforme o Manual de Cálculos da Justiça Federal (CJF, 2026).

Tipos suportados:
  4.2-fazenda  ações condenatórias em geral, devedor Fazenda Pública (itens 4.2.1.1 e 4.2.2)
  4.2-privado  ações condenatórias em geral, devedor não enquadrado como Fazenda Pública
  4.3          benefícios previdenciários (itens 4.3.1.1 e 4.3.2)

Convenções (calibradas e conferidas contra os exemplos numéricos do manual — ver selftest.py):
  - Percorre as competências k da parcela até o mês anterior à data da conta (`base`); o índice/taxa
    da competência k é computado no mês seguinte (Nota 4 do item 4.2.1.1).
  - Coeficiente = produto das variações (10 casas); percentuais de juros somados (capitalização simples).
  - Termo inicial dos juros = citação, ou a competência quando posterior à citação.
  - Fazenda / INSS: correção + juros até nov./2021; Selic dez./2021–ago./2025 (correção + juros);
    a partir de set./2025 correção (IPCA-15 | INPC) + taxa legal.
      Total = C + G + H + I, com C = A × coef; G = C × juros até 11/2021; H = (C + G) × Selic;
      I = C × taxa legal (Nota 5 do item 4.2.1.1 e exemplos de cálculo resumido).
  - Privado: IPCA-E até o termo inicial dos juros; Selic do mês seguinte ao termo inicial até ago./2024
    (sem correção — Nota 2); a partir de ago./2024 IPCA-15 + taxa legal (transição conforme o
    2º exemplo do item 4.2.1.1). Juros = C × soma dos percentuais. Data da conta até jul./2024 → +1%
    no mês do pagamento (Nota 4, "b").
"""
from decimal import Decimal

from nucleo import q, meses, soma_mes, comp_str

TIPOS = ("4.2-fazenda", "4.2-privado", "4.3")
NOV21, DEZ21, AGO25, SET25 = (2021, 11), (2021, 12), (2025, 8), (2025, 9)
JUL24, AGO24 = (2024, 7), (2024, 8)


class ErroRegra(Exception):
    pass


def _idx_ate_nov21(tipo, k):
    if tipo == "4.3":
        if k >= (2006, 9):
            return "inpc"
        if k >= (1996, 5):
            return "igpdi"
        raise ErroRegra(f"{comp_str(k)}: indexador anterior a maio/1996 fora do SGS (item 4.3.1.1) — informe coeficiente manualmente")
    if k >= (2001, 1):
        return "ipcae"
    raise ErroRegra(f"{comp_str(k)}: indexador anterior a jan./2001 fora do SGS (item 4.2.1.1) — informe coeficiente manualmente")


def _juros_ate_nov21(tipo, k, P):
    """(taxa % do mês, rótulo, suspende_correção) para devedor Fazenda/INSS até nov./2021."""
    if k >= (2012, 5):
        return P.juros_poupanca(k), "poupança", False
    if k >= (2009, 7):
        return Decimal("0.5"), "0,5%", False
    if tipo == "4.3":
        return Decimal("1"), "1%", False
    if k >= (2003, 1):
        return P.mensal("selic", k), "Selic (art. 406 CC)", True   # Selic não cumula c/ correção
    return Decimal("0.5"), "0,5%", False


def percentuais(tipo, inicio, citacao, base, P, detalhar=False):
    """Coeficiente e percentuais de juros de uma parcela de competência `inicio`."""
    if tipo not in TIPOS:
        raise ErroRegra(f"tipo inválido: {tipo} (use {', '.join(TIPOS)})")
    fim = soma_mes(base, -1)
    ini_juros = max(citacao, inicio)
    idx_pos = "inpc" if tipo == "4.3" else "ipca15"
    # coeficiente por trecho: antes da Selic ("ant") e após ("pos")
    seg = {"ant": Decimal(1), "pos": Decimal(1)}
    pre, selic, tl = Decimal(0), Decimal(0), Decimal(0)
    memoria, avisos = [], []
    for k in meses(inicio, fim):
        linha = {"competencia": comp_str(k), "correcao": "", "juros": ""}
        if tipo == "4.2-privado":
            if k <= (2002, 12):
                v = P.mensal("ipcae", k); seg["ant"] *= 1 + v / 100; linha["correcao"] = f"IPCA-E {v}"
                if k >= ini_juros:
                    pre += Decimal("0.5"); linha["juros"] = "0,5%"
            elif k <= AGO24:
                if k > ini_juros:
                    v = P.mensal("selic", k); selic += v; linha["juros"] = f"Selic {v}"
                elif k <= JUL24:
                    v = P.mensal("ipcae", k); seg["ant"] *= 1 + v / 100; linha["correcao"] = f"IPCA-E {v}"
            if k >= AGO24:
                v = P.mensal("ipca15", k); seg["pos"] *= 1 + v / 100; linha["correcao"] = f"IPCA-15 {v}"
                if k >= ini_juros:
                    t = P.taxa_legal(k, "ipca15"); tl += t; linha["juros"] += f" taxa legal {t}"
        else:
            if k <= NOV21:
                suspende = False
                if k >= ini_juros:
                    t, rot, suspende = _juros_ate_nov21(tipo, k, P)
                    pre += t; linha["juros"] = f"{rot} {q(t, 4, 'arredondar')}"
                if not suspende:
                    ix = _idx_ate_nov21(tipo, k); v = P.mensal(ix, k)
                    seg["ant"] *= 1 + v / 100; linha["correcao"] = f"{ix.upper()} {v}"
            elif k <= AGO25:
                v = P.mensal("selic", k); selic += v; linha["juros"] = f"Selic {v} (correção + juros)"
            else:
                v = P.mensal(idx_pos, k); seg["pos"] *= 1 + v / 100; linha["correcao"] = f"{idx_pos.upper()} {v}"
                if k >= ini_juros:
                    t = P.taxa_legal(k, idx_pos); tl += t; linha["juros"] = f"taxa legal {t}"
        if detalhar:
            memoria.append(linha)
    if tipo == "4.2-privado" and fim < AGO24 and fim >= ini_juros and fim >= (2003, 1):
        selic += 1
        avisos.append("Selic até o mês anterior ao pagamento + 1% no mês do pagamento (item 4.2.1.1, Nota 4, 'b').")
    if tipo == "4.2-privado":   # sem consolidação intermediária: produto truncado uma vez (2º exemplo do item 4.2.1.1)
        coef = q(seg["ant"] * seg["pos"], 10)
    else:                       # Fazenda/INSS: coeficiente consolidado em dez./2021 (Nota 5) truncado e reaplicado
        coef = q(q(seg["ant"], 10) * q(seg["pos"], 10), 10)
    return {"coef": coef, "pre": q(pre, 2), "selic": q(selic, 2), "tl": q(tl, 2), "memoria": memoria, "avisos": avisos}


def calcular(tipo, parcelas, citacao, base, P, detalhar=False):
    """parcelas: lista de (competência (a, m), valor Decimal). Retorna linhas e totais (cálculo resumido)."""
    linhas, avisos, memorias = [], [], {}
    tot = {k: Decimal(0) for k in ("valor", "C", "G", "H", "I", "J", "total")}
    for k, valor in parcelas:
        r = percentuais(tipo, k, citacao, base, P, detalhar)
        C = q(valor * r["coef"])
        if tipo == "4.2-privado":
            pct = q(r["pre"] + r["selic"] + r["tl"])
            G = H = I = Decimal(0)
            J = q(C * pct / 100)
            l = {"Competência": comp_str(k), "Valor (A)": valor, "Coeficiente (B)": f"{r['coef']}".replace(".", ","),
                 "Principal corrigido (C)": C, "% juros (Selic + taxa legal)": pct if pct else None,
                 "Juros (J)": J, "Total": C + J}
        else:
            G = q(C * r["pre"] / 100)
            H = q((C + G) * r["selic"] / 100)
            I = q(C * r["tl"] / 100)
            J = G + H + I
            l = {"Competência": comp_str(k), "Valor (A)": valor, "Coeficiente (B)": f"{r['coef']}".replace(".", ","),
                 "Principal corrigido (C)": C, "% juros até 11/2021 (D)": r["pre"] or None, "% Selic (E)": r["selic"] or None,
                 "% taxa legal (F)": r["tl"] or None, "Juros até 11/2021 (G)": G or None, "Juros Selic (H)": H or None,
                 "Juros taxa legal (I)": I or None, "Juros total (J)": J, "Total": C + J}
        linhas.append(l)
        for nome, v in (("valor", valor), ("C", C), ("G", G), ("H", H), ("I", I), ("J", J), ("total", C + J)):
            tot[nome] += v
        avisos += [a for a in r["avisos"] if a not in avisos]
        if detalhar:
            memorias[comp_str(k)] = r["memoria"]
    return linhas, tot, avisos, memorias
