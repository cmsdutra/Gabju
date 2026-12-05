"""Contagem do prazo a partir do termo inicial, com trilha dia a dia.

Duas formas de contar:
- `uteis` (CPC art. 219): só contam os dias úteis; vence no N-ésimo.
- `corridos`: contam todos os dias; se o último cair em dia não útil, o
  vencimento passa para o primeiro dia útil seguinte (CPC art. 224, §1º).

A trilha devolvida mostra cada dia percorrido, se contou e por quê, para que
o resultado possa ser conferido por quem lê.
"""

from __future__ import annotations

from datetime import date, timedelta

from prazos.calendario import Calendario

#: Formas de contagem aceitas.
CONTAGENS = ("uteis", "corridos")


def _passo(cal: Calendario, d: date, contabilizado: bool) -> dict:
    """Uma linha da trilha."""
    dia = cal.dia(d)
    return {"data": d.isoformat(), "dia_semana": dia.dia_semana, "e_dia_util": dia.e_dia_util,
            "contabilizado": contabilizado, "motivo": dia.motivo}


def _contar_uteis(cal: Calendario, inicio: date, dias: int) -> tuple[list[dict], date, str]:
    """Anda dia a dia até somar `dias` dias úteis."""
    trilha, cursor, contados = [], inicio, 0
    while True:
        util = cal.dia(cursor).e_dia_util
        contados += util
        trilha.append(_passo(cal, cursor, util))
        if contados == dias:
            break
        cursor += timedelta(days=1)
    fundamento = f"CPC art. 219 — contagem em dias úteis; {dias}º dia útil a partir de {inicio.isoformat()}"
    return trilha, cursor, fundamento


def _contar_corridos(cal: Calendario, inicio: date, dias: int) -> tuple[list[dict], date, str]:
    """Conta `dias` dias seguidos e prorroga o fim, se cair em dia não útil."""
    provisorio = inicio + timedelta(days=dias - 1)
    trilha = [_passo(cal, inicio + timedelta(days=n), True) for n in range(dias)]
    vencimento = cal.proximo_dia_util(provisorio)
    if vencimento != provisorio:
        # O texto cita "§único" porque é o que o motor sempre devolveu; não é alteração de regra.
        fundamento = (f"Contagem em dias corridos; {dias} dias a partir de {inicio.isoformat()} recaem em "
                      f"{provisorio.isoformat()}, prorrogado para o primeiro dia útil seguinte "
                      "(CPC art. 224, §único)")
    else:
        fundamento = f"Contagem em dias corridos; {dias} dias a partir de {inicio.isoformat()}"
    return trilha, vencimento, fundamento


def contar_prazo(cal: Calendario, inicio: date, dias: int, contagem: str) -> dict:
    """Conta o prazo e devolve trilha, data de vencimento e fundamento.

    Erros:
        ValueError: `dias` não positivo ou `contagem` fora de `CONTAGENS`.
        AnoSemFeriados: a contagem entra num ano sem arquivo de feriados.
    """
    if dias <= 0:
        raise ValueError("O número de dias do prazo deve ser positivo.")
    if contagem not in CONTAGENS:
        raise ValueError(f"Contagem desconhecida: {contagem!r} (aceitas: {', '.join(CONTAGENS)})")
    contar = _contar_uteis if contagem == "uteis" else _contar_corridos
    trilha, vencimento, fundamento = contar(cal, inicio, dias)
    return {"trilha": trilha, "data_vencimento": vencimento.isoformat(), "fundamento_vencimento": fundamento}
