"""Orquestração da triagem técnico-regulatória (Anvisa → Conitec/RENAME/PCDT → e-NatJus)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from saude.cache import CacheTriagem
from saude.config import caminho_cache, carregar_config
from saude.fontes.anvisa import Fetcher, consultar_anvisa
from saude.fontes.cmed import consultar_cmed
from saude.fontes.conitec import consultar_conitec
from saude.fontes.enatjus import ClienteHttp, consultar_enatjus
from saude.normalizacao import normalizar_cid, normalizar_medicamento


def executar_triagem(
    medicamento: str,
    *,
    cid: str | None = None,
    dosagem: str | None = None,
    raiz: Path | None = None,
    config: dict[str, Any] | None = None,
    cache: CacheTriagem | None = None,
    ignorar_cache: bool = False,
    fetcher_anvisa: Fetcher | None = None,
    fetcher_cmed: Fetcher | None = None,
    fetcher_conitec: Fetcher | None = None,
    cliente_enatjus: ClienteHttp | None = None,
    data_referencia: dt.date | None = None,
) -> dict[str, Any]:
    """Executa a triagem completa com fallback independente por fonte.

    Ordem de execução:
    1. Anvisa: identifica registro e princípio ativo padronizado (útil se a entrada for nome comercial).
    2. Conitec / RENAME / PCDT: usa entrada + princípio ativo padronizado da Anvisa.
    3. e-NatJus: usa entrada + princípio ativo padronizado + CID opcional.
    """
    if not medicamento or not medicamento.strip():
        raise ValueError("Informe o princípio ativo (DCB) ou nome comercial do medicamento.")

    cfg = config if config is not None else carregar_config(raiz)
    cache_db = cache if cache is not None else CacheTriagem(caminho_cache(cfg, raiz))
    cid_norm = normalizar_cid(cid)
    hoje = data_referencia or dt.date.today()

    # 1. Anvisa
    res_anvisa = consultar_anvisa(
        medicamento,
        cfg,
        cache_db,
        ignorar_cache=ignorar_cache,
        fetcher=fetcher_anvisa,
    )

    termos_alt: list[str] = []
    pa_anvisa = res_anvisa.get("principio_ativo_padronizado")
    if pa_anvisa and normalizar_medicamento(pa_anvisa) != normalizar_medicamento(medicamento):
        termos_alt.append(pa_anvisa)

    # 2. CMED / PMVG (usa princípio ativo padronizado da Anvisa quando disponível)
    res_cmed = consultar_cmed(
        medicamento,
        cfg,
        cache_db,
        termos_alternativos=termos_alt,
        ignorar_cache=ignorar_cache,
        fetcher=fetcher_cmed,
    )

    # 3. Conitec / RENAME / PCDT
    res_conitec = consultar_conitec(
        medicamento,
        cfg,
        cache_db,
        cid=cid_norm,
        termos_alternativos=termos_alt,
        ignorar_cache=ignorar_cache,
        fetcher=fetcher_conitec,
    )

    # 4. e-NatJus
    res_enatjus = consultar_enatjus(
        medicamento,
        cfg,
        cache_db,
        cid=cid_norm,
        termos_alternativos=termos_alt,
        ignorar_cache=ignorar_cache,
        cliente=cliente_enatjus,
        data_referencia=hoje,
    )

    alertas: list[str] = []
    for bloco in (res_anvisa, res_cmed, res_conitec, res_enatjus):
        alertas.extend(bloco.get("alertas") or [])

    principio_exibicao = pa_anvisa or medicamento.strip()

    return {
        "consulta": {
            "medicamento": medicamento.strip(),
            "principio_ativo_inferido": principio_exibicao,
            "medicamento_normalizado": normalizar_medicamento(medicamento),
            "cid": cid_norm,
            "dosagem": (dosagem or "").strip() or None,
            "data_consulta": hoje.isoformat(),
        },
        "anvisa": res_anvisa,
        "cmed": res_cmed,
        "conitec": res_conitec,
        "enatjus": res_enatjus,
        "alertas": alertas,
    }
