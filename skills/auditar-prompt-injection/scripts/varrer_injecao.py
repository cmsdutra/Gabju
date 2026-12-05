#!/usr/bin/env python3
"""Varredura determinística de prompt injection em PDFs, textos e pastas (sem dependências do cofre)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from injecao.varredura import contagem, relatorio_texto, varrer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Varre arquivos (.pdf, .txt, .md, .json) ou pastas em busca de candidatos a prompt injection."
    )
    parser.add_argument("alvos", nargs="+", help="Arquivos ou pastas a varrer.")
    parser.add_argument("--all", action="store_true", dest="incluir_baixa", help="Inclui achados de severidade BAIXA.")
    parser.add_argument("--json", action="store_true", dest="em_json", help="Saída estruturada em JSON.")
    parser.add_argument("--max-snippet", type=int, default=200, help="Tamanho máximo do trecho exibido.")
    args = parser.parse_args(argv)

    alvos = [Path(a) for a in args.alvos]
    achados = varrer(alvos, incluir_baixa=args.incluir_baixa)
    if args.em_json:
        payload = {
            "contagem": contagem(achados),
            "achados": [a.para_dict(max_snippet=args.max_snippet) if hasattr(a, "para_dict") else a.__dict__ for a in achados],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    else:
        print(relatorio_texto(achados, max_snippet=args.max_snippet))
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
