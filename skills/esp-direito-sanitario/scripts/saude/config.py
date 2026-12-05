"""Carregamento da configuração da triagem de saúde (`triagem_config.json`)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

CAMINHO_CONFIG = Path(__file__).resolve().parents[1] / "triagem_config.json"


def carregar_config(raiz: Path | None = None) -> dict[str, Any]:
    """Lê e valida a configuração JSON de triagem de saúde."""
    caminho = Path(raiz) / "triagem_config.json" if raiz is not None and (Path(raiz) / "triagem_config.json").is_file() else CAMINHO_CONFIG
    if not caminho.is_file():
        raise FileNotFoundError(f"Arquivo de configuração não encontrado: {caminho}")
    with caminho.open("r", encoding="utf-8") as arq:
        dados = json.load(arq)
    for secao in ("cache", "http", "fontes", "saida"):
        if secao not in dados:
            raise ValueError(f"Configuração inválida em {caminho}: falta a seção '{secao}'.")
    return dados


def caminho_cache(config: dict[str, Any], raiz: Path | None = None) -> Path:
    """Resolve o caminho absoluto do banco SQLite de cache."""
    if raiz is not None:
        return Path(raiz) / config["cache"]["caminho_relativo"]
    return Path(tempfile.gettempdir()) / "gabju_saude_cache" / config["cache"]["caminho_relativo"]


def pasta_pesquisa(config: dict[str, Any], raiz: Path | None = None) -> Path:
    """Resolve a pasta padrão de salvamento quando não informada via --out."""
    return Path(raiz) if raiz is not None else Path.cwd()
