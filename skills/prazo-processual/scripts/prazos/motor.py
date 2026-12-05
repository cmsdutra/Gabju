"""Cálculo completo de um prazo processual: termo inicial + contagem."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from prazos.calendario import Calendario, para_data
from prazos.contagem import contar_prazo
from prazos.termo_inicial import resolver_termo_inicial

AVISO = (
    "Cálculo de apoio determinístico baseado em feriados nacionais e forenses federais previstos em lei; "
    "confira feriados estaduais, municipais, portarias locais do tribunal e atos supervenientes antes de tratar como prazo fatal."
)


def calcular_prazo(
    marco_tipo: str,
    data_marco: date | str,
    dias: int,
    contagem: str,
    data_consulta: date | str | None = None,
    base_legal: str = "lei-11419",
    pasta_feriados: Path | None = None,
    feriados_locais: Path | None = None,
    feriados_extras: list[tuple[date, str]] | None = None,
) -> dict:
    cal = Calendario(
        pasta_feriados=pasta_feriados,
        feriados_locais=feriados_locais,
        feriados_extras=feriados_extras,
    )
    consulta = para_data(data_consulta) if data_consulta else None
    termo = resolver_termo_inicial(cal, marco_tipo, para_data(data_marco), consulta, base_legal)
    resultado = contar_prazo(cal, date.fromisoformat(termo["termo_inicio_contagem"]), dias, contagem)
    return {**termo, "contagem": contagem, "dias_solicitados": dias, **resultado, "aviso": AVISO}
