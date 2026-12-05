#!/usr/bin/env python3
"""CLI autocontido para triagem determinística de medicamentos (Anvisa, CMED, Conitec, e-NatJus)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from saude.config import carregar_config
from saude.relatorio import nome_arquivo_padrao, renderizar_markdown, salvar_relatorio
from saude.triagem import executar_triagem


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Triagem determinística de medicamento em fontes oficiais (Anvisa, CMED/PMVG, Conitec/RENAME/PCDT, e-NatJus)."
    )
    parser.add_argument("medicamento", help="Nome comercial ou princípio ativo (DCB).")
    parser.add_argument("--cid", default="", help="Código CID-10 (opcional).")
    parser.add_argument("--dosagem", default="", help="Dosagem/apresentação de interesse (opcional).")
    parser.add_argument("--out", default="", help="Arquivo Markdown de saída (se omitido, imprime no stdout).")
    parser.add_argument("--json", action="store_true", dest="em_json", help="Emite o resultado bruto em JSON.")
    parser.add_argument("--forcar", action="store_true", help="Ignora o cache SQLite e reconsulta as fontes.")
    args = parser.parse_args(argv)

    config = carregar_config()
    try:
        resultado = executar_triagem(
            medicamento=args.medicamento,
            cid=args.cid or None,
            dosagem=args.dosagem or None,
            forcar=args.forcar,
            config=config,
        )
    except Exception as exc:
        print(f"ERRO na triagem (possível restrição de rede/ambiente offline): {exc}", file=sys.stderr)
        return 2

    if args.em_json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2, default=str))
        return 0

    md = renderizar_markdown(resultado, config=config)
    if args.out:
        destino = Path(args.out)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(md, encoding="utf-8")
        print(f"Relatório gravado em: {destino}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
