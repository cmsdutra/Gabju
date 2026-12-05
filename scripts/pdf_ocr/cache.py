"""Cache do resultado de extração em diretório temporário (`gabju_ocr_cache`).

OCR é caro (o CNIS real leva ~30 s); repetir a extração do mesmo PDF com os
mesmos parâmetros não deve refazê-lo. A chave usa o conteúdo do arquivo
(SHA-256), não nome nem data, e inclui os parâmetros e `VERSAO`: mudou o
algoritmo → aumente `VERSAO`, e o cache antigo deixa de valer sozinho.

O cache fica fora das pastas de conteúdo (antes o CNIS gravava `.cnis_cache/`
ao lado do PDF) e fora do git (diretório temporário do sistema).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import tempfile

#: Versão do algoritmo de extração. Aumente ao mudar critérios de OCR/qualidade/orientação.
VERSAO = "1"

PASTA_CACHE = Path(tempfile.gettempdir()) / "gabju_ocr_cache"


def chave(caminho: str | Path, parametros: dict) -> str:
    """Identificador do resultado: conteúdo do PDF + parâmetros + versão."""
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    p = hashlib.sha256(json.dumps({"versao": VERSAO, **parametros}, sort_keys=True, default=str).encode()).hexdigest()
    return f"{h.hexdigest()[:32]}-{p[:12]}"


def _arquivo(chave_: str, raiz: Path | None) -> Path:
    return (raiz / ".gabju_ocr_cache" if raiz else PASTA_CACHE) / f"{chave_}.json"


def ler(chave_: str, raiz: Path | None = None) -> list[dict] | None:
    """Resultado guardado, ou None se não houver (ou se o arquivo estiver corrompido)."""
    arquivo = _arquivo(chave_, raiz)
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def gravar(chave_: str, dados: list[dict], raiz: Path | None = None) -> None:
    """Guarda o resultado (cria a pasta se preciso)."""
    arquivo = _arquivo(chave_, raiz)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
