"""Tabelas de amortização (Price, SAC) e verificação de tabela informada.

Padrão de ajuste: arredondamento financeiro (contratos bancários), salvo `--arredondamento truncar`.
CSV de entrada: cabeçalho periodo,saldo_inicial,juros,amortizacao,prestacao,saldo_final
(separador ',' ou ';'; números em formato BR ou com ponto decimal).
"""
import csv
from decimal import Decimal

from nucleo import q, num, br

CAMPOS = ("saldo_inicial", "juros", "amortizacao", "prestacao", "saldo_final")


def price(principal, taxa, parcelas):
    if taxa == 0:
        pmt = q(principal / parcelas)
    else:
        f = (1 + taxa) ** parcelas
        pmt = q(principal * taxa * f / (f - 1))
    saldo, linhas = principal, []
    for p in range(1, parcelas + 1):
        juros = q(saldo * taxa)
        amort = saldo if p == parcelas else q(pmt - juros)
        prest = amort + juros if p == parcelas else pmt
        fim = q(saldo - amort)
        linhas.append(dict(periodo=p, saldo_inicial=q(saldo), juros=juros, amortizacao=amort, prestacao=prest, saldo_final=fim))
        saldo = fim
    return pmt, linhas


def sac(principal, taxa, parcelas):
    amort_c = q(principal / parcelas)
    saldo, linhas = principal, []
    for p in range(1, parcelas + 1):
        juros = q(saldo * taxa)
        amort = saldo if p == parcelas else amort_c
        fim = q(saldo - amort)
        linhas.append(dict(periodo=p, saldo_inicial=q(saldo), juros=juros, amortizacao=amort, prestacao=amort + juros, saldo_final=fim))
        saldo = fim
    return amort_c, linhas


def ler_tabela(caminho):
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        amostra = f.read(2048); f.seek(0)
        sep = ";" if amostra.count(";") > amostra.count(",") or ";" in amostra.splitlines()[0] else ","
        out = []
        for l in csv.DictReader(f, delimiter=sep):
            if None in l or any(v is None for v in l.values()):
                raise ValueError(f"linha com nº de campos ≠ cabeçalho ({l.get('periodo')}): números c/ vírgula decimal exigem separador ';'")
            out.append({"periodo": l["periodo"], **{c: num(l[c]) for c in CAMPOS}})
        return out


def comparar(esperado, informado, tol, rotulo):
    """Divergências campo a campo entre tabela esperada e informada."""
    achados = []
    if len(informado) != len(esperado):
        achados.append(f"tabela informada tem {len(informado)} linha(s); esperado {len(esperado)}")
    for e, i in zip(esperado, informado):
        for c in CAMPOS:
            if abs(i[c] - e[c]) > tol:
                achados.append(f"período {e['periodo']}: {c} informado {br(i[c])} × esperado ({rotulo}) {br(e[c])}")
    return achados


def verificar_interna(linhas, tol, principal=None, taxa=None):
    """Consistência interna sem presumir o sistema (encadeamento, parcela, saldo, juros × taxa, soma)."""
    achados, ant, soma = [], None, Decimal(0)
    for l in linhas:
        p = l["periodo"]; soma += l["amortizacao"]
        if ant is not None and abs(l["saldo_inicial"] - ant) > tol:
            achados.append(f"período {p}: saldo_inicial {br(l['saldo_inicial'])} ≠ saldo_final anterior {br(ant)}")
        if abs(l["prestacao"] - (l["juros"] + l["amortizacao"])) > tol:
            achados.append(f"período {p}: prestação {br(l['prestacao'])} ≠ juros + amortização {br(l['juros'] + l['amortizacao'])}")
        if abs(l["saldo_final"] - (l["saldo_inicial"] - l["amortizacao"])) > tol:
            achados.append(f"período {p}: saldo_final {br(l['saldo_final'])} ≠ saldo_inicial − amortização")
        if taxa is not None and abs(l["juros"] - l["saldo_inicial"] * taxa) > tol:
            achados.append(f"período {p}: juros {br(l['juros'])} ≠ saldo_inicial × taxa ({br(q(l['saldo_inicial'] * taxa))}) — possível capitalização/índice divergente")
        ant = l["saldo_final"]
    if principal is not None and abs(soma - principal) > tol:
        achados.append(f"soma das amortizações {br(soma)} ≠ principal {br(principal)}")
    if ant is not None and abs(ant) > tol:
        achados.append(f"saldo final da última parcela não zera: {br(ant)}")
    return achados
