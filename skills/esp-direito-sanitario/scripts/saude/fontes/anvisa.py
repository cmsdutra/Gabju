"""Conector de dados abertos de medicamentos registrados da Anvisa."""

from __future__ import annotations

import csv
import io
from typing import Any, Callable

from saude.cache import CacheTriagem, requisitar_bytes
from saude.normalizacao import (
    corresponde_medicamento,
    normalizar_medicamento,
    normalizar_texto,
)

Fetcher = Callable[[str], bytes]


def _parsear_csv_anvisa(conteudo: bytes, encoding: str = "latin-1", delimitador: str = ";") -> list[tuple[Any, ...]]:
    """Extrai linhas válidas de `DADOS_ABERTOS_MEDICAMENTOS.csv` para inserção no SQLite."""
    texto = conteudo.decode(encoding, errors="replace")
    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)
    registros: list[tuple[Any, ...]] = []

    for linha in leitor:
        nome_prod = (linha.get("NOME_PRODUTO") or "").strip()
        principio = (linha.get("PRINCIPIO_ATIVO") or "").strip()
        if not nome_prod and not principio:
            continue
        registros.append(
            (
                nome_prod,
                normalizar_texto(nome_prod),
                principio,
                normalizar_medicamento(principio),
                (linha.get("NUMERO_REGISTRO_PRODUTO") or "").strip(),
                (linha.get("NUMERO_PROCESSO") or "").strip(),
                (linha.get("SITUACAO_REGISTRO") or "").strip(),
                (linha.get("CATEGORIA_REGULATORIA") or "").strip(),
                (linha.get("CLASSE_TERAPEUTICA") or "").strip(),
                (linha.get("EMPRESA_DETENTORA_REGISTRO") or "").strip(),
                (linha.get("DATA_VENCIMENTO_REGISTRO") or "").strip(),
                (linha.get("DATA_FINALIZACAO_PROCESSO") or "").strip(),
            )
        )
    return registros


def _classificar_situacao(situacao: str) -> str:
    """Normaliza a situação do registro Anvisa para 'Válido', 'Caduco/Inativo' ou original."""
    s = normalizar_texto(situacao)
    if s in ("valido", "ativo"):
        return "Válido"
    if s in ("inativo", "caduco", "cancelado", "caduco cancelado"):
        return "Caduco/Inativo"
    return situacao or "Não informado"


def consultar_anvisa(
    medicamento: str,
    config: dict[str, Any],
    cache: CacheTriagem,
    *,
    ignorar_cache: bool = False,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Consulta registros na base aberta da Anvisa (com cache SQLite de 24 h).

    Aceita princípio ativo (DCB) ou nome comercial. Se o termo informado for nome
    comercial, também identifica o princípio ativo padronizado correspondente.
    """
    cfg_anvisa = config["fontes"]["anvisa"]
    cfg_http = config["http"]
    ttl_horas = float(config["cache"]["ttl_horas"]["anvisa"])
    url_csv = cfg_anvisa["url_csv"]
    alertas: list[str] = []

    valido, ts_cache = cache.anvisa_valida(ttl_horas)
    do_cache = False

    if not ignorar_cache and valido:
        do_cache = True
    else:
        try:
            if fetcher is not None:
                bruto = fetcher(url_csv)
            else:
                bruto = requisitar_bytes(
                    url_csv,
                    cabecalhos={"User-Agent": cfg_http["user_agent"]},
                    timeout=float(cfg_http.get("timeout_download_segundos", 90)),
                    max_tentativas=int(cfg_http["max_tentativas"]),
                    backoff_base=float(cfg_http["backoff_base_segundos"]),
                )
            registros_csv = _parsear_csv_anvisa(
                bruto,
                encoding=cfg_anvisa.get("encoding", "latin-1"),
                delimitador=cfg_anvisa.get("delimitador", ";"),
            )
            ts_cache = cache.substituir_anvisa(registros_csv)
        except Exception as exc:
            # Se há cache expirado anterior, aproveita como fallback com aviso
            if ts_cache is not None and cache.status()["anvisa_registros"] > 0:
                do_cache = True
                alertas.append(
                    f"Anvisa indisponível no momento ({exc}); usados dados em cache expirado."
                )
            else:
                return {
                    "ok": False,
                    "fonte": "Anvisa",
                    "do_cache": False,
                    "atualizado_em": None,
                    "erro": f"Falha ao baixar base aberta da Anvisa: {exc}",
                    "alertas": [
                        f"Fonte Anvisa indisponível ({exc}). Conferir manualmente em {cfg_anvisa['portal_consulta']}."
                    ],
                    "registros": [],
                    "ativos": 0,
                    "inativos": 0,
                    "principio_ativo_padronizado": None,
                    "correspondencia": "nenhuma",
                }

    termo_norm = normalizar_medicamento(medicamento)
    if not termo_norm:
        termo_norm = normalizar_texto(medicamento)
    candidatos = cache.consultar_anvisa_sql(termo_norm)

    casados: list[dict[str, Any]] = []
    melhor_tipo = "nenhuma"
    prioridade_tipo = {"exata": 3, "contem": 2, "aproximada": 1, "nenhuma": 0}

    for item in candidatos:
        ok_p, score_p, tipo_p = corresponde_medicamento(medicamento, item.get("principio_ativo") or "")
        ok_n, score_n, tipo_n = corresponde_medicamento(medicamento, item.get("nome_produto") or "")
        if not (ok_p or ok_n):
            continue
        if score_p >= score_n:
            score, tipo = score_p, tipo_p
        else:
            score, tipo = score_n, tipo_n

        if prioridade_tipo[tipo] > prioridade_tipo[melhor_tipo]:
            melhor_tipo = tipo

        situacao_norm = _classificar_situacao(item.get("situacao_registro") or "")
        casados.append(
            {
                "numero_registro": item.get("numero_registro") or "",
                "numero_processo": item.get("numero_processo") or "",
                "nome_produto": item.get("nome_produto") or "",
                "principio_ativo": item.get("principio_ativo") or "",
                "situacao": situacao_norm,
                "situacao_original": item.get("situacao_registro") or "",
                "categoria_regulatoria": item.get("categoria_regulatoria") or "",
                "classe_terapeutica": item.get("classe_terapeutica") or "",
                "empresa_detentora": item.get("empresa_detentora") or "",
                "data_vencimento": item.get("data_vencimento") or "",
                "data_finalizacao": item.get("data_finalizacao") or "",
                "score": score,
                "correspondencia": tipo,
            }
        )

    # Ordena: Válidos primeiro, depois maior score, depois nome do produto
    casados.sort(key=lambda r: (0 if r["situacao"] == "Válido" else 1, -r["score"], r["nome_produto"]))

    ativos = sum(1 for r in casados if r["situacao"] == "Válido")
    inativos = len(casados) - ativos

    # Extrai princípio ativo padronizado mais frequente entre os válidos (ou todos)
    principio_padrao: str | None = None
    base_principio = [r for r in casados if r["situacao"] == "Válido"] or casados
    if base_principio:
        contagem: dict[str, int] = {}
        for r in base_principio:
            pa = (r["principio_ativo"] or "").strip()
            if pa:
                contagem[pa] = contagem.get(pa, 0) + 1
        if contagem:
            principio_padrao = max(contagem.items(), key=lambda kv: kv[1])[0]

    if not casados:
        alertas.append(
            f"Nenhum registro encontrado na base aberta da Anvisa para '{medicamento}'. "
            f"Conferir grafia/DCB em {cfg_anvisa['portal_consulta']}."
        )
    elif melhor_tipo == "aproximada":
        alertas.append(
            f"Anvisa: correspondência apenas aproximada para '{medicamento}' — conferir princípio ativo."
        )

    return {
        "ok": True,
        "fonte": "Anvisa",
        "do_cache": do_cache,
        "atualizado_em": ts_cache,
        "erro": None,
        "alertas": alertas,
        "registros": casados,
        "ativos": ativos,
        "inativos": inativos,
        "principio_ativo_padronizado": principio_padrao,
        "correspondencia": melhor_tipo,
        "portal": cfg_anvisa["portal_consulta"],
    }
