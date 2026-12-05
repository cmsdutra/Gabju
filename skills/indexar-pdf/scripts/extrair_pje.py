#!/usr/bin/env python3
"""CLI autocontido para extração, consulta e verificação linguística de PDFs do PJe."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT_SCRIPTS = SCRIPTS_DIR.parents[2] / "scripts"
for _p in (str(SCRIPTS_DIR), str(ROOT_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extrai peças de PDF exportado do PJe, consulta índice e verifica qualidade linguística do texto."
    )
    sub = parser.add_subparsers(dest="acao", required=True)

    p_ext = sub.add_parser("extrair", help="Executa o pipeline completo de extração sobre um PDF do PJe.")
    p_ext.add_argument("pdf", help="Caminho do PDF exportado do PJe.")
    p_ext.add_argument("--output", "-o", required=True, help="Diretório de saída da extração.")

    p_cons = sub.add_parser("consultar", add_help=False, help="Lista ou obtém peças a partir de index.json.")
    p_cons.add_argument("resto", nargs=argparse.REMAINDER)

    p_ver = sub.add_parser("verificar", add_help=False, help="Verifica qualidade linguística dos textos e aplica transcrições por visão.")
    p_ver.add_argument("resto", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    if args.acao == "extrair":
        from pje.main import executar_pipeline
        resultado = executar_pipeline(args.pdf, args.output)
        return 0 if resultado else 1
    if args.acao == "consultar":
        from pje.cli import main as cli_main
        return cli_main(args.resto) or 0
    if args.acao == "verificar":
        from pje.verificar_textos import main as ver_main
        return ver_main(args.resto) or 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
