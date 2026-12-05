"""Calendário forense nacional/federal autocontido (com suporte a feriados locais extras)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

DIAS_SEMANA = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
PASTA_FERIADOS_PADRAO = Path(__file__).resolve().parents[2] / "references" / "feriados"


class AnoSemFeriados(RuntimeError):
    """Lançado quando o cálculo atravessa um ano sem tabela de feriados cadastrada."""


def para_data(valor: date | str) -> date:
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if "/" in texto:
        d, m, a = texto.split("/")
        return date(int(a), int(m), int(d))
    return date.fromisoformat(texto)


@dataclass(frozen=True)
class DiaPrazo:
    data: date
    dia_semana: str
    e_dia_util: bool
    motivo: str


class Calendario:
    """Consulta dias úteis usando tabelas nacionais/federais + eventuais feriados locais fornecidos."""

    def __init__(
        self,
        pasta_feriados: Path | None = None,
        feriados_locais: Path | None = None,
        feriados_extras: list[tuple[date, str]] | None = None,
    ) -> None:
        self.pasta_feriados = Path(pasta_feriados) if pasta_feriados else PASTA_FERIADOS_PADRAO
        self._anos_carregados: dict[int, dict[date, str]] = {}
        self._extras: dict[date, str] = {}
        if feriados_locais is not None:
            self._carregar_locais(Path(feriados_locais))
        for dt, nome in (feriados_extras or []):
            self._extras[dt] = nome
        self._cache: dict[date, DiaPrazo] = {}

    def _carregar_locais(self, caminho: Path) -> None:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        itens = dados.get("itens", dados) if isinstance(dados, dict) else dados
        for item in itens:
            if not item.get("suspende_prazo", True):
                continue
            ini = para_data(item["inicio"])
            fim = para_data(item.get("fim", item["inicio"]))
            cur = ini
            while cur <= fim:
                self._extras[cur] = item.get("nome", "Feriado local")
                cur += timedelta(days=1)

    def _carregar_ano(self, ano: int) -> dict[date, str]:
        if ano in self._anos_carregados:
            return self._anos_carregados[ano]
        arq = self.pasta_feriados / f"{ano}.json"
        if not arq.is_file():
            raise AnoSemFeriados(
                f"Tabela de feriados não encontrada para o ano {ano} em {arq}. "
                "Forneça a tabela ou confirme os feriados manualmente."
            )
        dados = json.loads(arq.read_text(encoding="utf-8"))
        mapa: dict[date, str] = {}
        for item in dados.get("itens", []):
            if not item.get("suspende_prazo", True):
                continue
            ini = para_data(item["inicio"])
            fim = para_data(item.get("fim", item["inicio"]))
            cur = ini
            while cur <= fim:
                mapa.setdefault(cur, item["nome"])
                cur += timedelta(days=1)
        self._anos_carregados[ano] = mapa
        return mapa

    def dia(self, d: date) -> DiaPrazo:
        if d not in self._cache:
            mapa = self._carregar_ano(d.year)
            nome_sem = DIAS_SEMANA[d.weekday()]
            if d in self._extras:
                self._cache[d] = DiaPrazo(d, nome_sem, False, self._extras[d])
            elif d in mapa:
                self._cache[d] = DiaPrazo(d, nome_sem, False, mapa[d])
            elif d.weekday() >= 5:
                self._cache[d] = DiaPrazo(d, nome_sem, False, "Fim de semana")
            else:
                self._cache[d] = DiaPrazo(d, nome_sem, True, "Expediente ordinário")
        return self._cache[d]

    def proximo_dia_util(self, d: date) -> date:
        while not self.dia(d).e_dia_util:
            d += timedelta(days=1)
        return d
