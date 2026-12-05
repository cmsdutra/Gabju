"""Conector da tabela aberta de preços da CMED/Anvisa (`TA_PRECO_MEDICAMENTO.csv`) e cálculo do PMVG."""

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


def _parsear_preco_br(valor: str | None) -> float | None:
    """Converte string numérica PT-BR ('2817,45' ou '1.234,56') em float."""
    if not valor:
        return None
    limpo = valor.strip().replace(".", "").replace(",", ".")
    if not limpo or limpo == "-":
        return None
    try:
        num = float(limpo)
        return num if num > 0 else None
    except ValueError:
        return None


def _parsear_csv_cmed(conteudo: bytes, encoding: str = "utf-8-sig", delimitador: str = ";") -> list[tuple[Any, ...]]:
    """Extrai linhas válidas de `TA_PRECO_MEDICAMENTO.csv` para indexação no SQLite."""
    texto = conteudo.decode(encoding, errors="replace")
    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)
    registros: list[tuple[Any, ...]] = []

    for linha in leitor:
        subst = (linha.get("SUBSTÂNCIA") or "").strip()
        prod = (linha.get("PRODUTO") or "").strip()
        if not subst and not prod:
            continue
        registros.append(
            (
                subst,
                normalizar_medicamento(subst),
                prod,
                normalizar_texto(prod),
                (linha.get("LABORATÓRIO") or "").strip(),
                (linha.get("REGISTRO") or "").strip(),
                (linha.get("APRESENTAÇÃO") or "").strip(),
                (linha.get("TIPO DE PRODUTO (STATUS DO PRODUTO)") or "").strip(),
                _parsear_preco_br(linha.get("PF 0%")),
                _parsear_preco_br(linha.get("PF 18 %") or linha.get("PF 18%")),
                _parsear_preco_br(linha.get("PF 20 %") or linha.get("PF 20%")),
                (linha.get("CAP") or "").strip(),
                (linha.get("CONFAZ 87") or "").strip(),
                (linha.get("ICMS 0%") or "").strip(),
                (linha.get("RESTRIÇÃO HOSPITALAR") or "").strip(),
                (linha.get("TARJA") or "").strip(),
            )
        )
    return registros


def _calcular_pmvg(pf: float | None, cap_percentual: float) -> float | None:
    """Calcula PMVG = PF × (1 - CAP/100) com arredondamento em 2 casas decimais."""
    if pf is None:
        return None
    return round(pf * (1.0 - cap_percentual / 100.0), 2)


def consultar_cmed(
    medicamento: str,
    config: dict[str, Any],
    cache: CacheTriagem,
    *,
    termos_alternativos: list[str] | None = None,
    ignorar_cache: bool = False,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Consulta preços regulados CMED (PF e PMVG) na base aberta da Anvisa."""
    cfg_cmed = config["fontes"].get("cmed")
    if not cfg_cmed:
        return {
            "ok": False,
            "fonte": "CMED/Anvisa",
            "do_cache": False,
            "atualizado_em": None,
            "erro": "Seção 'cmed' ausente na configuração.",
            "alertas": ["CMED não configurada em triagem.json."],
            "apresentacoes": [],
            "cap_percentual": 21.53,
            "menor_pmvg_0": None,
            "menor_pmvg_18": None,
            "menor_pmvg_20": None,
        }

    cfg_http = config["http"]
    ttl_horas = float(config["cache"]["ttl_horas"].get("cmed", 24))
    cap_pct = float(cfg_cmed.get("cap_percentual", 21.53))
    url_csv = cfg_cmed["url_csv"]
    alertas: list[str] = []

    valido, ts_cache = cache.cmed_valida(ttl_horas)
    do_cache = False

    if not ignorar_cache and valido:
        do_cache = True
    else:
        try:
            bruto = (
                fetcher(url_csv)
                if fetcher is not None
                else requisitar_bytes(
                    url_csv,
                    cabecalhos={"User-Agent": cfg_http["user_agent"]},
                    timeout=float(cfg_http.get("timeout_download_segundos", 90)),
                    max_tentativas=int(cfg_http["max_tentativas"]),
                    backoff_base=float(cfg_http["backoff_base_segundos"]),
                )
            )
            regs = _parsear_csv_cmed(
                bruto,
                encoding=cfg_cmed.get("encoding", "utf-8-sig"),
                delimitador=cfg_cmed.get("delimitador", ";"),
            )
            ts_cache = cache.substituir_cmed(regs)
        except Exception as exc:
            if ts_cache is not None and cache.status().get("cmed_registros", 0) > 0:
                do_cache = True
                alertas.append(f"CMED indisponível ({exc}); usados preços em cache expirado.")
            else:
                return {
                    "ok": False,
                    "fonte": "CMED/Anvisa",
                    "do_cache": False,
                    "atualizado_em": None,
                    "erro": f"Falha ao baixar tabela CMED: {exc}",
                    "alertas": [
                        f"Fonte CMED indisponível ({exc}). Conferir PMVG manualmente em {cfg_cmed['portal_cmed']}."
                    ],
                    "apresentacoes": [],
                    "cap_percentual": cap_pct,
                    "menor_pmvg_0": None,
                    "menor_pmvg_18": None,
                    "menor_pmvg_20": None,
                    "portal": cfg_cmed["portal_cmed"],
                }

    termos = [medicamento]
    if termos_alternativos:
        for t in termos_alternativos:
            if t and normalizar_medicamento(t) not in [normalizar_medicamento(x) for x in termos]:
                termos.append(t)

    candidatos_por_chave: dict[tuple[str, str, str], dict[str, Any]] = {}
    for termo in termos:
        termo_norm = normalizar_medicamento(termo) or normalizar_texto(termo)
        for item in cache.consultar_cmed_sql(termo_norm):
            ok_s, sc_s, _tp_s = corresponde_medicamento(termo, item.get("substancia") or "")
            ok_p, sc_p, _tp_p = corresponde_medicamento(termo, item.get("produto") or "")
            if not (ok_s or ok_p):
                continue
            chave = (item.get("registro") or "", item.get("produto") or "", item.get("apresentacao") or "")
            if chave in candidatos_por_chave:
                continue
            pf0 = item.get("pf_0")
            pf18 = item.get("pf_18")
            pf20 = item.get("pf_20")
            candidatos_por_chave[chave] = {
                "substancia": item.get("substancia") or "",
                "produto": item.get("produto") or "",
                "laboratorio": item.get("laboratorio") or "",
                "registro": item.get("registro") or "",
                "apresentacao": item.get("apresentacao") or "",
                "tipo_produto": item.get("tipo_produto") or "",
                "pf_0": pf0,
                "pf_18": pf18,
                "pf_20": pf20,
                "pmvg_0": _calcular_pmvg(pf0, cap_pct),
                "pmvg_18": _calcular_pmvg(pf18, cap_pct),
                "pmvg_20": _calcular_pmvg(pf20, cap_pct),
                "cap": item.get("cap") or "",
                "confaz_87": item.get("confaz_87") or "",
                "icms_0": item.get("icms_0") or "",
                "restricao_hospitalar": item.get("restricao_hospitalar") or "",
                "tarja": item.get("tarja") or "",
                "score": max(sc_s, sc_p),
            }

    apresentacoes = list(candidatos_por_chave.values())
    apresentacoes.sort(
        key=lambda a: (
            a["pmvg_18"] if a["pmvg_18"] is not None else (a["pmvg_0"] if a["pmvg_0"] is not None else 10**12),
            a["produto"],
        )
    )

    pmvgs_0 = [a["pmvg_0"] for a in apresentacoes if a["pmvg_0"] is not None]
    pmvgs_18 = [a["pmvg_18"] for a in apresentacoes if a["pmvg_18"] is not None]
    pmvgs_20 = [a["pmvg_20"] for a in apresentacoes if a["pmvg_20"] is not None]

    if not apresentacoes:
        alertas.append(
            f"CMED: nenhuma apresentação encontrada para '{medicamento}' em TA_PRECO_MEDICAMENTO.csv "
            f"(conferir em {cfg_cmed['portal_cmed']})."
        )

    return {
        "ok": True,
        "fonte": "CMED/Anvisa",
        "do_cache": do_cache,
        "atualizado_em": ts_cache,
        "erro": None,
        "alertas": alertas,
        "apresentacoes": apresentacoes,
        "cap_percentual": cap_pct,
        "menor_pmvg_0": min(pmvgs_0) if pmvgs_0 else None,
        "menor_pmvg_18": min(pmvgs_18) if pmvgs_18 else None,
        "menor_pmvg_20": min(pmvgs_20) if pmvgs_20 else None,
        "portal": cfg_cmed["portal_cmed"],
    }
