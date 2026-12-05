"""Consolidação da extração em `<tarefa>/source/` (antes, passo manual da skill `extrair-pje`).

O pipeline grava tudo em `<tarefa>/raw/<processo>_<timestamp>/`. Para a
análise ficam em `source/` só o índice e os textos; em `raw/<execução>/`
ficam os metadados técnicos (`logs/`, `ocr_raw/`, `vision_pending/`,
`ocr_autocheck.json`).

    raw/<execução>/index.json  →  source/index.json   (ocr_autocheck aponta para ../raw/<execução>/)
    raw/<execução>/texts/      →  source/texts/       (caminho_txt continua relativo ao índice)

Conservador: se `source/index.json` ou `source/texts/` já existirem, não
sobrescreve nada e avisa (pode ser extração anterior da mesma tarefa).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path


class ConsolidacaoRecusada(RuntimeError):
    """`source/` já tem índice ou textos; nada foi movido."""


def pasta_tarefa(output_dir: Path) -> Path | None:
    """`<tarefa>` quando a extração está em `<tarefa>/raw/<execução>/`; senão None."""
    return output_dir.parent.parent if output_dir.parent.name == "raw" else None


def consolidar(output_dir: Path) -> Path:
    """Move índice e textos para `<tarefa>/source/` e devolve o novo `index.json`.

    Erros:
        ValueError: extração fora de `<tarefa>/raw/`.
        ConsolidacaoRecusada: `source/` já ocupado.
    """
    output_dir = Path(output_dir)
    tarefa = pasta_tarefa(output_dir)
    if tarefa is None:
        raise ValueError(f"extração fora de <tarefa>/raw/: {output_dir}")
    source = tarefa / "source"
    ocupados = [p.name for p in (source / "index.json", source / "texts") if p.exists()]
    if ocupados:
        raise ConsolidacaoRecusada(
            f"source/ já contém {', '.join(ocupados)}; nada foi movido. Confira se é extração anterior "
            f"e, se for o caso, consolide à mão a partir de {output_dir}"
        )

    indice_origem = output_dir / "index.json"
    dados = json.loads(indice_origem.read_text(encoding="utf-8-sig"))
    if dados.get("ocr_autocheck"):
        dados["ocr_autocheck"] = f"../raw/{output_dir.name}/{dados['ocr_autocheck']}"

    source.mkdir(parents=True, exist_ok=True)
    if (output_dir / "texts").is_dir():
        shutil.move(str(output_dir / "texts"), str(source / "texts"))
    destino = source / "index.json"
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")  # sem BOM, como o pipeline
    indice_origem.unlink()
    return destino
