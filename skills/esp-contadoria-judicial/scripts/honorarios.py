"""Honorários contra a Fazenda Pública por faixas (art. 85, §§ 3º e 5º, do CPC).

Faixas em salários mínimos: I até 200; II 200–2.000; III 2.000–20.000; IV 20.000–100.000; V acima.
Escalonamento (§ 5º): percentual da faixa inicial e, no que exceder, o da faixa subsequente.
"""
from decimal import Decimal

from nucleo import q

FAIXAS_SM = (Decimal(200), Decimal(2000), Decimal(20000), Decimal(100000), None)
LIMITES_PCT = ((10, 20), (8, 10), (5, 8), (3, 5), (1, 3))


def escalonar(base, salario_minimo, percentuais):
    """percentuais: 5 valores (faixas I–V). Retorna linhas por faixa e total."""
    if len(percentuais) != 5:
        raise ValueError("informe 5 percentuais, um por faixa (I a V)")
    for (mn, mx), p in zip(LIMITES_PCT, percentuais):
        if not mn <= p <= mx:
            raise ValueError(f"percentual {p}% fora dos limites da faixa ({mn}%–{mx}%)")
    linhas, piso, total = [], Decimal(0), Decimal(0)
    for i, (teto_sm, p) in enumerate(zip(FAIXAS_SM, percentuais)):
        teto = teto_sm * salario_minimo if teto_sm is not None else None
        if base <= piso:
            break
        parcela = (min(base, teto) if teto is not None else base) - piso
        h = q(parcela * p / 100)
        total += h
        linhas.append({"Faixa": "I II III IV V".split()[i], "Base na faixa": parcela, "%": p, "Honorários": h})
        piso = teto if teto is not None else base
    return linhas, total
