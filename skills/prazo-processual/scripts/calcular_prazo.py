#!/usr/bin/env python3
"""CLI autocontido para cálculo determinístico de prazos processuais."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from prazos.calendario import AnoSemFeriados, para_data
from prazos.motor import calcular_prazo


def _parse_extra(texto: str):
    if "=" in texto:
        dt_s, nome = texto.split("=", 1)
        return para_data(dt_s), nome.strip() or "Feriado local"
    return para_data(texto), "Feriado local informado"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Calcula termo inicial, trilha dia a dia e vencimento de prazo processual."
    )
    parser.add_argument(
        "--marco-tipo",
        required=True,
        choices=["correio", "oficial-justica", "ato-direto", "eletronica", "edital", "carta", "djen"],
        help="Tipo de comunicação processual (CPC art. 231, Lei 11.419/2006, Res. CNJ 455/2022).",
    )
    parser.add_argument("--data-marco", required=True, help="Data do marco (YYYY-MM-DD ou DD/MM/AAAA).")
    parser.add_argument("--data-consulta", default=None, help="Data da consulta efetiva (apenas para --marco-tipo eletronica).")
    parser.add_argument("--base-legal", default="lei-11419", choices=["lei-11419", "cnj-455"], help="Base legal para intimação eletrônica automática.")
    parser.add_argument("--dias", type=int, required=True, help="Número de dias do prazo (já dobrado, se aplicável).")
    parser.add_argument("--contagem", default="uteis", choices=["uteis", "corridos"], help="Regime de contagem.")
    parser.add_argument("--feriados-locais", default=None, help="Arquivo JSON opcional com feriados locais/suspensões do tribunal.")
    parser.add_argument("--feriado-extra", action="append", default=[], help="Data de feriado local avulso: YYYY-MM-DD[=Nome] (repetível).")
    args = parser.parse_args(argv)

    try:
        extras = [_parse_extra(x) for x in args.feriado_extra]
        res = calcular_prazo(
            marco_tipo=args.marco_tipo,
            data_marco=args.data_marco,
            dias=args.dias,
            contagem=args.contagem,
            data_consulta=args.data_consulta,
            base_legal=args.base_legal,
            feriados_locais=Path(args.feriados_locais) if args.feriados_locais else None,
            feriados_extras=extras,
        )
    except (ValueError, AnoSemFeriados, OSError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
