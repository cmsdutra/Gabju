"""Testes de regressão: reproduz os exemplos numéricos do Manual de Cálculos CJF 2026 (offline, via fixture).

Rodar: .venv/Scripts/python.exe scripts/ selftest
Qualquer alteração nas rotinas deve manter todos os casos em OK.
"""
import sys
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import Config, q, num, br, comp  # noqa: E402
import sgs as S  # noqa: E402
import liquidacao as L  # noqa: E402
import amortizacao as A  # noqa: E402
import honorarios as H  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "manual_cjf_2026.json"
falhas = []


def eq(nome, obtido, esperado):
    ok = str(obtido) == str(esperado)
    print(f"{'OK  ' if ok else 'FALHA'} {nome}: {obtido}" + ("" if ok else f" (esperado {esperado})"))
    if not ok:
        falhas.append(nome)


def liq(nome, tipo, parcelas, cit, base, esperado_linhas, esperado_total):
    P = S.Fixo(FIX)
    linhas, tot, _, _ = L.calcular(tipo, [(comp(c), num(v)) for c, v in parcelas], comp(cit), comp(base), P)
    for l, e in zip(linhas, esperado_linhas):
        for campo, valor in e.items():
            obt = l.get(campo)
            eq(f"{nome} {l['Competência']} {campo}", br(obt) if isinstance(obt, D) else (obt or "-"), valor)
    eq(f"{nome} total", br(tot["total"]), esperado_total)


def main():
    Config.modo = "truncar"
    print("== Item 4.2.1.1, 1º exemplo (Fazenda; conta jun./2022; cálculo resumido)")
    liq("4.2.1.1-ex1", "4.2-fazenda", [("01/2020", "1000"), ("02/2020", "1000"), ("02/2022", "1000")], "01/2021", "06/2022",
        [{"Coeficiente (B)": "1,1420100005", "Principal corrigido (C)": "1.142,01", "% juros até 11/2021 (D)": "2,45",
          "% Selic (E)": "5,05", "Juros até 11/2021 (G)": "27,97", "Juros Selic (H)": "59,08", "Total": "1.229,06"},
         {"Coeficiente (B)": "1,1339588923", "Principal corrigido (C)": "1.133,95", "Juros até 11/2021 (G)": "27,78",
          "Juros Selic (H)": "58,66", "Total": "1.220,39"},
         {"Coeficiente (B)": "1,0000000000", "% Selic (E)": "3,55", "Juros Selic (H)": "35,50", "Total": "1.035,50"}],
        "3.484,95")
    print("== Item 4.2.1.1, 1º exemplo (Fazenda; conta jun./2026; cálculo resumido)")
    liq("4.2.1.1-ex2", "4.2-fazenda", [("01/2020", "1000"), ("02/2020", "1000"), ("02/2022", "1000")], "01/2021", "06/2026",
        [{"Coeficiente (B)": "1,1896586348", "Principal corrigido (C)": "1.189,65", "% Selic (E)": "43,89", "% taxa legal (F)": "7,03",
          "Juros até 11/2021 (G)": "29,14", "Juros Selic (H)": "534,92", "Juros taxa legal (I)": "83,63", "Juros total (J)": "647,69", "Total": "1.837,34"},
         {"Coeficiente (B)": "1,1812716064", "Principal corrigido (C)": "1.181,27", "Juros Selic (H)": "531,16", "Juros taxa legal (I)": "83,04", "Total": "1.824,41"},
         {"Coeficiente (B)": "1,0417234826", "% Selic (E)": "42,39", "Juros Selic (H)": "441,58", "Juros taxa legal (I)": "73,23", "Total": "1.556,53"}],
        "5.218,28")
    print("== Item 4.2.1.1, 2º exemplo (devedor não Fazenda; conta jun./2026)")
    liq("4.2.1.1-privado", "4.2-privado", [("01/2002", "1000"), ("08/2024", "1000")], "01/2005", "06/2026",
        [{"Coeficiente (B)": "1,4590697197", "Principal corrigido (C)": "1.459,06", "% juros (Selic + taxa legal)": "209,65",
          "Juros (J)": "3.058,91", "Total": "4.517,97"},
         {"Coeficiente (B)": "1,0953927279", "Principal corrigido (C)": "1.095,39", "% juros (Selic + taxa legal)": "14,57",
          "Juros (J)": "159,59", "Total": "1.254,98"}],
        "5.772,95")

    print("== Item 4.3.2, tabela da taxa legal (benefícios previdenciários)")
    P = S.Fixo(FIX)
    esperado = ["1.377047", "0.696308", "1.245359", "1.022396", "1.007812", "0.771148", "0.434588", "0.299330", "0.277807"]
    fatores = ["1.01164156", "1.01219929", "1.01275733", "1.01052703", "1.01219929", "1.01164156", "1.00997022", "1.01212054", "1.01090058"]
    ks = [(2025, 9), (2025, 10), (2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3), (2026, 4), (2026, 5)]
    for k, e, f in zip(ks, esperado, fatores):
        d = (k[0], k[1] - 1) if k[1] > 1 else (k[0] - 1, 12)
        eq(f"fator Selic {d[1]:02d}/{d[0]}", P.fator_selic(d), f)
        eq(f"taxa legal {k[1]:02d}/{k[0]}", P.taxa_legal(k, "inpc"), e)

    print("== Item 5.2.1 (precatório complementar) — atualizações")
    eq("5.2.1.1 principal corrigido", br(q(num("20.000,00") * num("1,1883716656"))), "23.767,43")
    eq("5.2.1.1 juros 14,15%", br(q(num("23.767,43") * num("14,15") / 100)), "3.363,09")
    eq("5.2.1.2 1º passo", br(q(num("20.000,00") * num("1,0777734324"))), "21.555,46")
    eq("5.2.1.2 1º passo juros 9%", br(q(num("21.555,46") * num("9") / 100)), "1.939,99")
    eq("5.2.1.2 2º passo", br(q(num("21.555,46") * num("1,0520636054"))), "22.677,71")

    print("== Núcleo e demais rotinas")
    eq("num BR", num("1.234.567,89"), "1234567.89")
    eq("num ponto", num("1234.5"), "1234.5")
    eq("num negativo", num("(21.000,00)"), "-21000.00")
    eq("br", br(D("-21174.57")), "(21.174,57)")
    Config.modo = "arredondar"
    for nome, f in (("Price", A.price), ("SAC", A.sac)):
        _, linhas = f(D("100000"), D("0.01"), 12)
        eq(f"{nome} consistência interna", A.verificar_interna(linhas, D("0.05"), D("100000"), D("0.01")), [])
    Config.modo = "truncar"
    linhas, total = H.escalonar(D("1000000"), D("1518"), [D(10), D(8), D(5), D(3), D(1)])
    eq("honorários faixa I (200 SM)", br(linhas[0]["Honorários"]), "30.360,00")
    eq("honorários total escalonado", br(total), "86.072,00")

    print(f"\n{'TODOS OS CASOS OK' if not falhas else f'{len(falhas)} FALHA(S)'}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
