"""Termo inicial do prazo: de qual data o prazo começa a correr.

Regra geral (CPC art. 224 c/c art. 231): parte-se do marco da comunicação
(juntada do AR, do mandado, publicação etc.), exclui-se o dia do começo e a
contagem inicia no primeiro dia útil seguinte.

Dois marcos têm passo extra antes disso:
- `djen`: a data informada é a disponibilização; considera-se publicado no
  primeiro dia útil seguinte (Res. CNJ 455/2022 c/c CPC art. 224, §3º).
- `eletronica`: vale a consulta efetiva, se feita em até 10 dias corridos do
  envio; senão, a intimação é automática no 10º dia corrido, caia ele em dia
  útil ou não (Lei 11.419/2006, art. 5º).

Este módulo não decide dias úteis x corridos nem prazo em dobro: são
julgamentos de quem chama (ver a skill `prazo-processual`).
"""

from __future__ import annotations

from datetime import date, timedelta

from prazos.calendario import Calendario

#: Tipos de marco aceitos.
MARCOS = ("correio", "oficial-justica", "ato-direto", "eletronica", "edital", "carta", "djen")

#: Bases legais aceitas para o texto da intimação eletrônica automática.
BASES_LEGAIS = ("lei-11419", "cnj-455")

#: Dias corridos para a consulta da intimação eletrônica (Lei 11.419/2006, art. 5º, §3º).
DIAS_CONSULTA_ELETRONICA = 10

FUNDAMENTO_MARCO = {
    "correio": "CPC art. 231, I — data de juntada aos autos do aviso de recebimento (AR)",
    "oficial-justica": "CPC art. 231, II — data de juntada aos autos do mandado cumprido",
    "ato-direto": "CPC art. 231, III — data da citação/intimação praticada diretamente por escrivão/chefe de secretaria",
    "edital": "CPC art. 231, IV — primeiro dia útil seguinte ao fim do prazo do edital",
    "carta": "CPC art. 231, VI — data de juntada da comunicação (art. 232) ou da carta (precatória/rogatória/de ordem) cumprida",
    "djen": "Resolução CNJ 455/2022 c/c CPC art. 224, §3º — publicação no Diário de Justiça Eletrônico Nacional",
}

FUNDAMENTO_TERMO_INICIAL = ("CPC art. 224 c/c art. 231 — exclui-se o dia do começo; "
                            "contagem inicia no primeiro dia útil seguinte ao marco")


def _marco_eletronica(data_marco: date, data_consulta: date | None, base_legal: str) -> tuple[date, str]:
    """Marco efetivo da intimação eletrônica e o texto do fundamento."""
    limite = data_marco + timedelta(days=DIAS_CONSULTA_ELETRONICA)
    if data_consulta and data_consulta <= limite:
        return data_consulta, ("Lei 11.419/2006, art. 5º, §1º — consulta efetiva registrada em "
                               f"{data_consulta.isoformat()} (dentro dos 10 dias corridos do envio)")
    fonte = ("Resolução CNJ 455/2022 (Domicílio Judicial Eletrônico)" if base_legal == "cnj-455"
             else "Lei 11.419/2006, art. 5º, §3º")
    return limite, (f"{fonte} — ausência de consulta em 10 dias corridos contados do envio "
                    f"({data_marco.isoformat()}); intimação automática no 10º dia corrido "
                    f"({limite.isoformat()}), contagem em dias corridos mesmo se cair em dia não útil "
                    "(STJ, decisão de 10/10/2025: prazo de consulta corre independentemente de feriados)")


def resolver_termo_inicial(cal: Calendario, marco_tipo: str, data_marco: date,
                           data_consulta: date | None = None, base_legal: str = "lei-11419") -> dict:
    """Calcula o marco efetivo e o primeiro dia da contagem, com fundamentos.

    Erros:
        ValueError: marco ou base legal fora das listas aceitas.
        AnoSemFeriados: algum dia consultado cai em ano sem arquivo de feriados.
    """
    if marco_tipo not in MARCOS:
        raise ValueError(f"Marco desconhecido: {marco_tipo!r} (aceitos: {', '.join(MARCOS)})")
    if base_legal not in BASES_LEGAIS:
        raise ValueError(f"Base legal desconhecida: {base_legal!r} (aceitas: {', '.join(BASES_LEGAIS)})")

    if marco_tipo == "eletronica":
        marco_efetivo, fundamento = _marco_eletronica(data_marco, data_consulta, base_legal)
    elif marco_tipo == "djen":
        marco_efetivo = cal.proximo_dia_util(data_marco + timedelta(days=1))
        fundamento = (f"{FUNDAMENTO_MARCO['djen']} — disponibilizado em {data_marco.isoformat()}, "
                      f"reputa-se publicado no primeiro dia útil seguinte ({marco_efetivo.isoformat()})")
    else:
        marco_efetivo, fundamento = data_marco, FUNDAMENTO_MARCO[marco_tipo]

    inicio = cal.proximo_dia_util(marco_efetivo + timedelta(days=1))
    return {
        "marco_tipo": marco_tipo,
        "data_marco_informada": data_marco.isoformat(),
        "marco_efetivo": marco_efetivo.isoformat(),
        "fundamento_marco": fundamento,
        "termo_inicio_contagem": inicio.isoformat(),
        "fundamento_termo_inicial": FUNDAMENTO_TERMO_INICIAL,
    }
